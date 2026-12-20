"""Twitch mobile search: the search box and its results."""

from __future__ import annotations

import logging
import warnings

from selenium.common.exceptions import TimeoutException
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys

from core.network_log import integrity_check_failed
from pages.category_page import CategoryPage
from pages.results_page import NoStreamersError, ResultsPage

log = logging.getLogger(__name__)


class NoSearchResultsError(NoStreamersError):
    """Twitch showed its empty state ("Please try a different keyword")."""


class SearchTimeoutError(NoStreamersError):
    """Neither results nor the empty state appeared in time."""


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
        (docs/phone_chrome_search.png). The test does not try to get around that check.

        The fallback is narrow: only when the empty state is shown AND a GraphQL response in Chrome's
        performance log reports the failed integrity check, and `fallback_category` is given, does the
        test log a warning, raise a SearchFallbackWarning and continue on that game's category page.
        An empty result for any other reason, or a timeout, fails the test.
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
            if not integrity_check_failed(self.driver):
                raise NoSearchResultsError(
                    f"{exc}; no failed integrity check was found in Twitch's GraphQL responses, "
                    "so this looks like a real search failure"
                ) from exc
            log.warning(
                "Search for %r returned no results and Twitch's GraphQL response reports a failed integrity "
                "check for this automated browser; continuing on the category page '%s' instead (see README).",
                term,
                fallback_category,
            )
            # A warning also lands in pytest's summary, so a green run still shows the fallback.
            warnings.warn(
                f"Search for {term!r} was blocked by Twitch's integrity check; "
                f"continued on category page '{fallback_category}'",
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
            raise SearchTimeoutError("search results did not load in time") from exc
        if state == "empty":
            raise NoSearchResultsError("Twitch showed 'Please try a different keyword'")
