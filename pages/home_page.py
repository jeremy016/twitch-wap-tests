"""Twitch mobile home page (m.twitch.tv)."""

from __future__ import annotations

import logging
from urllib.parse import urlparse

from selenium.webdriver.common.by import By

from pages.base_page import BasePage
from pages.search_page import SearchPage

log = logging.getLogger(__name__)


class HomePage(BasePage):
    # The search (magnifier) icon in the page header, as in the spec's WAP screenshot.
    HEADER_SEARCH_ICON = (
        By.CSS_SELECTOR,
        "header a[href^='/search'], a[aria-label='Search'], button[aria-label='Search'], "
        "[data-a-target*='search'][role='button'], header button[aria-label*='earch']",
    )
    # Fallback: on 20 Dec 2026 m.twitch.tv had no header icon and showed the magnifier as the "Browse"
    # tab of the bottom navigation, which opens a page with the search box.
    BROWSE_SEARCH_ICON = (By.CSS_SELECTOR, "a[href='/directory']")

    def open(self) -> HomePage:
        log.info("Opening %s", self.settings.base_url)
        self.driver.get(self.settings.base_url)
        self.wait_for_document_ready()
        self.popups.dismiss_all()
        return self

    def is_mobile_site(self) -> bool:
        """True when Twitch served the mobile web (WAP) version, not the desktop site."""
        host = urlparse(self.driver.current_url).hostname or ""
        # screen.width is the emulated device width. window.innerWidth is not used: while the page is
        # still rendering, content wider than the screen widens the layout viewport (seen on 20 Dec 2026).
        screen_width = self.driver.execute_script("return window.screen.width")
        log.info("Host %s, screen width %s px (device profile %s px)", host, screen_width, self.settings.device.width)
        return host.startswith("m.") and screen_width <= self.settings.device.width

    def open_search(self) -> SearchPage:
        if self.is_visible(self.HEADER_SEARCH_ICON, timeout=self.settings.short_timeout):
            log.info("Tapping the header search icon")
            self.click(self.HEADER_SEARCH_ICON)
        else:
            log.info("No header search icon; tapping the magnifier in the bottom navigation (Browse)")
            self.click(self.BROWSE_SEARCH_ICON)
        self.popups.dismiss_all()
        return SearchPage(self.driver, self.settings).wait_until_open()
