"""Shared page behaviour: explicit waits, safe clicks, scrolling, screenshots."""

from __future__ import annotations

import logging
from pathlib import Path

from selenium.common.exceptions import (
    ElementClickInterceptedException,
    ElementNotInteractableException,
    StaleElementReferenceException,
    TimeoutException,
)
from selenium.webdriver.remote.webdriver import WebDriver
from selenium.webdriver.remote.webelement import WebElement
from selenium.webdriver.support.ui import WebDriverWait

from components.popup_handler import PopupHandler
from config.settings import Settings

log = logging.getLogger(__name__)

Locator = tuple[str, str]

# Scrolls the page, or the first scrollable container if the page itself does not scroll.
_SCROLL_JS = """
const distance = arguments[0];
const root = document.scrollingElement || document.documentElement;
const before = root.scrollTop;
root.scrollBy(0, distance);
if (root.scrollTop !== before) { return root.scrollTop - before; }
const containers = Array.from(document.querySelectorAll('main, main *'))
  .filter(el => el.scrollHeight > el.clientHeight + 10 &&
                ['auto', 'scroll'].includes(getComputedStyle(el).overflowY));
for (const el of containers) {
  const start = el.scrollTop;
  el.scrollBy(0, distance);
  if (el.scrollTop !== start) { return el.scrollTop - start; }
}
return 0;
"""


def _first_match(elements: list[WebElement], condition) -> WebElement | bool:
    """Return the first element meeting `condition`, or False so a WebDriverWait keeps polling."""
    for element in elements:
        if condition(element):
            return element
    return False


class BasePage:
    def __init__(self, driver: WebDriver, settings: Settings):
        self.driver = driver
        self.settings = settings
        self.popups = PopupHandler(driver)
        self.wait = self.wait_for(settings.default_timeout)

    # ---- waits -----------------------------------------------------------
    def wait_for(self, timeout: float) -> WebDriverWait:
        return WebDriverWait(
            self.driver,
            timeout,
            poll_frequency=0.5,
            ignored_exceptions=(StaleElementReferenceException,),
        )

    def wait_for_document_ready(self) -> None:
        self.wait.until(lambda d: d.execute_script("return document.readyState") == "complete")

    def find_visible(self, locator: Locator, timeout: float | None = None) -> WebElement:
        """First element matching `locator` that is visible (hidden matches are skipped)."""
        wait = self.wait if timeout is None else self.wait_for(timeout)
        return wait.until(lambda d: _first_match(d.find_elements(*locator), lambda e: e.is_displayed()))

    def is_visible(self, locator: Locator, timeout: float | None = None) -> bool:
        try:
            self.find_visible(locator, self.settings.short_timeout if timeout is None else timeout)
            return True
        except TimeoutException:
            return False

    # ---- actions ---------------------------------------------------------
    def click(self, locator: Locator, timeout: float | None = None) -> None:
        wait = self.wait if timeout is None else self.wait_for(timeout)
        element = wait.until(
            lambda d: _first_match(d.find_elements(*locator), lambda e: e.is_displayed() and e.is_enabled())
        )
        self.click_element(element)

    def click_element(self, element: WebElement) -> None:
        try:
            element.click()
        except ElementClickInterceptedException:
            # Something is covering the element: close known pop-ups, then retry.
            if self.popups.dismiss_all():
                element.click()
            else:
                self.driver.execute_script("arguments[0].click();", element)

    def type_text(self, locator: Locator, text: str) -> WebElement:
        element = self.wait.until(
            lambda d: _first_match(d.find_elements(*locator), lambda e: e.is_displayed() and e.is_enabled())
        )
        try:
            element.clear()
            element.send_keys(text)
        except (ElementNotInteractableException, ElementClickInterceptedException):
            # A pop-up opened over the field after the page loaded: close known pop-ups, then retry once.
            if not self.popups.dismiss_all():
                raise
            element.clear()
            element.send_keys(text)
        return element

    def scroll_down(self, times: int = 1, screen_ratio: float = 0.8) -> None:
        """Scroll down `times` screens. After each one, wait until the page height stops
        changing, so content that loads as you scroll has rendered before the next step."""
        for i in range(times):
            distance = int(self.driver.execute_script("return window.innerHeight") * screen_ratio)
            moved = self.driver.execute_script(_SCROLL_JS, distance)
            if moved:
                log.info("Scroll %d/%d moved %s px", i + 1, times, moved)
            else:
                log.warning("Scroll %d/%d did not move the page (end of content or no scrollable area)", i + 1, times)
            self._wait_for_layout_to_settle()

    def _wait_for_layout_to_settle(self) -> None:
        last = {"height": -1}

        def height_is_stable(driver) -> bool:
            height = driver.execute_script("return document.documentElement.scrollHeight")
            stable = height == last["height"]
            last["height"] = height
            return stable

        try:
            self.wait_for(self.settings.short_timeout * 2).until(height_is_stable)
        except TimeoutException:
            log.info("Page height still changing after scroll; continuing")

    # ---- evidence --------------------------------------------------------
    def take_screenshot(self, path: Path) -> Path:
        path.parent.mkdir(parents=True, exist_ok=True)
        if not self.driver.save_screenshot(str(path)):
            raise RuntimeError(f"Screenshot could not be saved to {path}")
        log.info("Screenshot saved: %s", path)
        return path
