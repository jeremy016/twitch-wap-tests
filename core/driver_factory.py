"""Creates the WebDriver. The only place that knows how Chrome is configured."""

from __future__ import annotations

import logging

from selenium import webdriver
from selenium.webdriver.chrome.options import Options

from config.settings import Settings

log = logging.getLogger(__name__)


def build_chrome_options(settings: Settings) -> Options:
    device = settings.device
    options = Options()
    options.add_experimental_option("mobileEmulation", device.to_mobile_emulation())

    if settings.headless:
        options.add_argument("--headless=new")
    # Keep the window close to the device size so headed runs look like a phone.
    options.add_argument(f"--window-size={device.width + 40},{device.height + 160}")
    # A fixed position makes screen recordings of headed runs easy to crop.
    options.add_argument("--window-position=0,0")
    options.add_argument(f"--lang={settings.language}")
    # --lang alone is ignored on macOS (Chrome follows the system language); this sets Accept-Language.
    options.add_experimental_option("prefs", {"intl.accept_languages": settings.language})
    # Let the stream start without a user gesture, and keep the run silent.
    options.add_argument("--autoplay-policy=no-user-gesture-required")
    options.add_argument("--mute-audio")
    options.add_argument("--disable-notifications")
    options.add_argument("--no-first-run")
    options.add_argument("--no-default-browser-check")
    # Network events go to the performance log, so the test can read why a search came back empty.
    options.set_capability("goog:loggingPrefs", {"performance": "ALL"})
    return options


def create_driver(settings: Settings) -> webdriver.Chrome:
    """Start Chrome with mobile emulation. Selenium Manager resolves chromedriver."""
    log.info("Starting Chrome (device=%s, headless=%s)", settings.device.name, settings.headless)
    driver = webdriver.Chrome(options=build_chrome_options(settings))
    driver.set_page_load_timeout(settings.page_load_timeout)
    return driver
