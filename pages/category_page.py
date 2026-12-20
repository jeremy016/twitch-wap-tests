"""A game's category directory (/directory/category/<slug>): its live channels."""

from __future__ import annotations

import logging

from selenium.common.exceptions import TimeoutException

from pages.results_page import NoStreamersError, ResultsPage

log = logging.getLogger(__name__)


class CategoryPage(ResultsPage):
    def open(self, slug: str) -> CategoryPage:
        url = f"{self.settings.base_url}/directory/category/{slug}"
        log.info("Opening category page %s", url)
        self.driver.get(url)
        self.wait_for_document_ready()
        self.popups.dismiss_all()
        try:
            self.wait.until(lambda _d: self.streams.cards())
        except TimeoutException as exc:
            raise NoStreamersError(f"No channels listed on {url}") from exc
        return self
