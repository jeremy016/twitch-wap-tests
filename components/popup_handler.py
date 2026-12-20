"""Dismisses modals and pop-ups that can block the flow.

Pop-ups are data, not code: each one is a name plus a locator for the
control that closes it. To support a new pop-up, add one Popup entry.
dismiss_all() never fails when nothing is showing, so pages can call it
freely, for example inside a wait loop.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

from selenium.common.exceptions import (
    ElementClickInterceptedException,
    ElementNotInteractableException,
    StaleElementReferenceException,
)
from selenium.webdriver.common.by import By
from selenium.webdriver.remote.webdriver import WebDriver

log = logging.getLogger(__name__)


def button_with_text(*texts: str) -> tuple[str, str]:
    """XPath for a button whose visible text matches any of `texts` (case-insensitive)."""
    upper = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    lower = "abcdefghijklmnopqrstuvwxyz"
    label = f"translate(normalize-space(.), '{upper}', '{lower}')"
    conditions = " or ".join(f"{label}='{t.lower()}'" for t in texts)
    return By.XPATH, f"//button[{conditions}]"


@dataclass(frozen=True)
class Popup:
    name: str
    dismiss_locator: tuple[str, str]


DEFAULT_POPUPS: tuple[Popup, ...] = (
    # Shown on first visit: "Cookies and Advertising Choices" with a Proceed button.
    Popup("cookie consent banner", button_with_text("Proceed", "Accept", "Accept All")),
    # Mature-content warning some channels show before the video loads.
    Popup("mature content gate", button_with_text("Start Watching")),
    # Generic "content warning / I understand" style interstitials.
    Popup("content warning", button_with_text("I Understand")),
    # Sign-up prompt ("Create an account to keep up with your favorite creators") or "Get the Twitch app".
    # Seen on 20 Dec 2026 about 1 s after tapping Browse, i.e. after the page had loaded.
    Popup("sign-up / app prompt", button_with_text("Continue Watching")),
)


class PopupHandler:
    def __init__(self, driver: WebDriver, popups: tuple[Popup, ...] = DEFAULT_POPUPS):
        self.driver = driver
        self.popups = popups

    def dismiss_all(self) -> list[str]:
        """Close every known pop-up that is currently visible. Returns the names closed."""
        dismissed = []
        for popup in self.popups:
            for element in self.driver.find_elements(*popup.dismiss_locator):
                try:
                    if element.is_displayed() and element.is_enabled():
                        try:
                            element.click()
                        except ElementClickInterceptedException:
                            self.driver.execute_script("arguments[0].click();", element)
                        log.info("Dismissed pop-up: %s", popup.name)
                        dismissed.append(popup.name)
                        break
                except (StaleElementReferenceException, ElementNotInteractableException):
                    continue
        return dismissed
