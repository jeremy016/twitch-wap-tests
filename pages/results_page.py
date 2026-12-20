"""Base for pages that list streamers: scroll the list, then open one streamer."""

from __future__ import annotations

import logging

from components.stream_list import StreamList
from pages.base_page import BasePage
from pages.streamer_page import StreamerPage

log = logging.getLogger(__name__)


class NoStreamersError(AssertionError):
    pass


class ResultsPage(BasePage):
    def __init__(self, driver, settings):
        super().__init__(driver, settings)
        self.streams = StreamList(driver)

    def select_streamer(self) -> StreamerPage:
        card = self.streams.choose()
        if card is None:
            raise NoStreamersError(f"No streamer to select on {self.driver.current_url}")
        log.info("Selecting streamer: %s (live=%s)", card.channel, card.is_live)
        self.driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", card.element)
        self.click_element(card.element)
        return StreamerPage(self.driver, self.settings, card.channel)
