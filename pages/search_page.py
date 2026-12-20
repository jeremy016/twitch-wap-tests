"""Twitch mobile search: the search box and its results."""

from __future__ import annotations

import logging
import warnings

from selenium.common.exceptions import TimeoutException
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys

from pages.category_page import CategoryPage
from pages.results_page import NoStreamersError, ResultsPage

log = logging.getLogger(__name__)


class NoSearchResultsError(NoStreamersError):
    pass


class SearchFallbackWarning(UserWarning):
    """The search returned nothing and the flow continued on the category page instead."""


class SearchPage(ResultsPage):
    # data-a-target="tw-input" is on every Twitch text box, so type="search" picks the search box.
    SEARCH_INPUT = (By.CSS_SELECTOR, "input[type='search'][data-a-target='tw-input'], input[type='search']")
    # The empty state is a bare <h2> with no attributes, so its text is the only hook (language is pinned to en-US).
    NO_RESULTS = (By.XPATH, "//*[contains(normalize-space(.), 'Please try a different keyword')]")

    def wait_until_open(self) -> SearchPage:
        self.find_visible(self.SEARCH_INPUT)
        return self

    def search(self, term: str, fallback_category: str | None = None) -> ResultsPage:
        """Search for `term` and return the page that lists the matching streamers.

        Twitch can answer an automated browser with an empty result list: on 20 Dec 2026 its search
        API returned "failed integrity check" (IntegrityCheckFailed) to Selenium-driven Chrome, while
        Chrome on a physical Android phone on the same network got results
        (docs/phone_chrome_search.png). The test does not try to get around that check. When the
        search comes back empty and `fallback_category` is given, it logs a warning, raises a
        SearchFallbackWarning and continues on that game's category page.
        """
        log.info("Searching for %r", term)
        box = self.type_text(self.SEARCH_INPUT, term)
        box.send_keys(Keys.ENTER)
        self.wait.until(lambda d: "/search" in d.current_url)
        self.popups.dismiss_all()
        try:
            self.wait_for_results()
            return self
        except NoSearchResultsError as exc:
            if fallback_category is None:
                raise
            log.warning(
                "Search for %r returned no results (%s). Twitch's integrity check blocks search for "
                "automated browsers; continuing on the category page '%s' instead (see README).",
                term,
                exc,
                fallback_category,
            )
            # A warning also lands in pytest's summary and the HTML report, so a green run still shows the fallback.
            warnings.warn(
                f"Search for {term!r} returned no results; continued on category page '{fallback_category}'",
                SearchFallbackWarning,
                stacklevel=2,
            )
            return CategoryPage(self.driver, self.settings).open(fallback_category)

    def wait_for_results(self) -> None:
        def results_or_empty(_driver):
            # The empty state is checked first, so a stray channel link on that page is not read as a result.
            if self.driver.find_elements(*self.NO_RESULTS):
                return "empty"
            if self.streams.cards():
                return "results"
            return False

        try:
            state = self.wait.until(results_or_empty)
        except TimeoutException as exc:
            raise NoSearchResultsError("search results did not load in time") from exc
        if state == "empty":
            raise NoSearchResultsError("Twitch showed 'Please try a different keyword'")
