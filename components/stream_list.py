"""A list of stream cards (search results, category directory) and how to pick a streamer from it.

Shared by every page that lists channels, so the card rules live in one place.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from urllib.parse import urlparse

from selenium.common.exceptions import StaleElementReferenceException
from selenium.webdriver.common.by import By
from selenium.webdriver.remote.webdriver import WebDriver
from selenium.webdriver.remote.webelement import WebElement

log = logging.getLogger(__name__)

# A channel URL is a single path segment of 3-25 letters, digits or underscores: /username.
_CHANNEL_PATH = re.compile(r"^/[A-Za-z0-9_]{3,25}/?$")
# Single-segment paths that are site pages, not channels.
_RESERVED_PATHS = {
    "directory",
    "search",
    "activity",
    "home",
    "settings",
    "downloads",
    "login",
    "signup",
    "prime",
    "turbo",
    "store",
    "jobs",
    "p",
    "videos",
    "following",
    "friends",
    "drops",
    "inventory",
    "wallet",
    "subscriptions",
    "privacy",
    "terms",
    "messages",
    "notifications",
    "profile",
}

# A card is live when it shows a viewer count ("108 viewers", "6.6K viewers")
# or a "Live" badge on a line of its own (so "Last live 3 days ago" does not count).
_IS_LIVE_JS = """
const card = arguments[0].closest('article') || arguments[0].parentElement;
if (!card) { return false; }
const text = card.innerText || '';
return /\\d[\\d.,]*\\s*[KM]?\\s+viewers?/i.test(text) || /(^|\\n)\\s*live\\s*(\\n|$)/i.test(text);
"""

_IN_VIEWPORT_JS = """
const r = arguments[0].getBoundingClientRect();
return r.width > 0 && r.top >= 0 && r.bottom <= window.innerHeight;
"""


@dataclass(frozen=True)
class StreamerCard:
    channel: str
    element: WebElement
    is_live: bool


class StreamList:
    # Cards are <article> elements whose title links to /<channel>. Other channel links in <main> are used
    # only when a page has no <article> cards at all.
    CARD_LINKS = (By.CSS_SELECTOR, "main article a[href^='/']")
    OTHER_LINKS = (By.CSS_SELECTOR, "main a[href^='/']")

    def __init__(self, driver: WebDriver):
        self.driver = driver

    def cards(self) -> list[StreamerCard]:
        """Channel links in the list, de-duplicated, in page order."""
        links = self.driver.find_elements(*self.CARD_LINKS) or self.driver.find_elements(*self.OTHER_LINKS)
        cards: dict[str, StreamerCard] = {}
        for link in links:
            try:
                path = urlparse(link.get_attribute("href") or "").path
            except StaleElementReferenceException:
                continue
            if not _CHANNEL_PATH.match(path):
                continue
            channel = path.strip("/")
            if channel.lower() in _RESERVED_PATHS or channel in cards:
                continue
            try:
                is_live = bool(self.driver.execute_script(_IS_LIVE_JS, link))
            except StaleElementReferenceException:
                continue
            cards[channel] = StreamerCard(channel, link, is_live)
        return list(cards.values())

    def choose(self) -> StreamerCard | None:
        """Best card to open: live and in view, then live, then in view, then the first one.

        A channel that is offline would never start a video, so live ones come first.
        """
        cards = self.cards()
        if not cards:
            return None
        in_view = {c.channel for c in cards if self._is_in_viewport(c.element)}
        card = sorted(cards, key=lambda c: (not c.is_live, c.channel not in in_view))[0]
        if not card.is_live:
            log.warning("No live streamer found in the list; opening %s anyway", card.channel)
        return card

    def _is_in_viewport(self, element: WebElement) -> bool:
        try:
            return bool(self.driver.execute_script(_IN_VIEWPORT_JS, element))
        except StaleElementReferenceException:
            return False
