"""A streamer's channel page with the live video player."""

from __future__ import annotations

import logging
from urllib.parse import urlparse

from selenium.common.exceptions import TimeoutException
from selenium.webdriver.common.by import By

from pages.base_page import BasePage

log = logging.getLogger(__name__)

# "Fully loaded" is defined as: the document is complete, the player is visible,
# and the <video> element has buffered enough to play and is actually playing.
_VIDEO_STATE_JS = """
const v = document.querySelector('video');
if (!v) { return null; }
return {readyState: v.readyState, paused: v.paused, currentTime: v.currentTime};
"""
HAVE_FUTURE_DATA = 3


class StreamerPage(BasePage):
    # data-a-target is Twitch's own test hook (checked on the live site on 20 Dec 2026); the aria-label is a fallback.
    PLAYER = (By.CSS_SELECTOR, "[data-a-target='video-player'], [aria-label='Twitch video player']")
    VIDEO = (By.CSS_SELECTOR, "video")

    def __init__(self, driver, settings, channel: str):
        super().__init__(driver, settings)
        self.channel = channel

    def wait_until_loaded(self) -> StreamerPage:
        log.info("Waiting for %s's page and stream to load", self.channel)
        self.wait.until(lambda d: urlparse(d.current_url).path.strip("/").lower() == self.channel.lower())
        self.wait_for_document_ready()

        def player_ready(_driver):
            # Pop-ups (mature content, cookies) can appear at any point before playback.
            self.popups.dismiss_all()
            if not self.is_visible(self.PLAYER, timeout=0.5):
                return False
            state = self.driver.execute_script(_VIDEO_STATE_JS)
            return bool(
                state and state["readyState"] >= HAVE_FUTURE_DATA and not state["paused"] and state["currentTime"] > 0
            )

        try:
            self.wait_for(self.settings.video_ready_timeout).until(player_ready)
        except TimeoutException as exc:
            state = self.driver.execute_script(_VIDEO_STATE_JS)
            raise AssertionError(
                f"Stream for {self.channel} did not start playing in "
                f"{self.settings.video_ready_timeout}s (video state: {state})"
            ) from exc
        log.info("Stream for %s is playing", self.channel)
        return self
