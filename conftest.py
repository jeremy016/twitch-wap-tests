"""pytest wiring: options, settings, the driver lifecycle and failure evidence."""

from __future__ import annotations

import base64
import logging
import re
from datetime import datetime
from pathlib import Path

import pytest
from selenium.common.exceptions import WebDriverException

from config.settings import Settings
from core.driver_factory import create_driver

log = logging.getLogger(__name__)


def pytest_addoption(parser: pytest.Parser) -> None:
    group = parser.getgroup("twitch")
    group.addoption("--device", default=None, help="Device profile from config/devices.py (default: pixel_7)")
    group.addoption("--headless", action="store_true", default=None, help="Run Chrome headless")
    group.addoption("--base-url", default=None, help="Site under test (default: https://m.twitch.tv)")


@pytest.fixture(scope="session")
def settings(pytestconfig: pytest.Config) -> Settings:
    return Settings.from_env(
        device_name=pytestconfig.getoption("--device"),
        headless=pytestconfig.getoption("--headless"),
        base_url=pytestconfig.getoption("--base-url"),
    )


@pytest.fixture
def driver(settings: Settings):
    web_driver = create_driver(settings)
    yield web_driver
    web_driver.quit()


@pytest.fixture
def screenshot_path(request: pytest.FixtureRequest, settings: Settings):
    """Builds a unique, readable screenshot path for the current test."""

    def build(label: str) -> Path:
        safe = re.sub(r"[^A-Za-z0-9_-]+", "_", f"{request.node.name}_{label}").strip("_")
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        return settings.screenshots_dir / f"{safe}_{stamp}.png"

    return build


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item: pytest.Item, call):
    """On failure, save a screenshot and embed it in the HTML report."""
    outcome = yield
    report = outcome.get_result()
    if report.when != "call" or not report.failed:
        return
    web_driver = item.funcargs.get("driver")
    test_settings = item.funcargs.get("settings")
    if web_driver is None or test_settings is None:
        return
    path = test_settings.artifacts_dir / "failures" / f"{item.name}.png"
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        png_base64 = web_driver.get_screenshot_as_base64()
        path.write_bytes(base64.b64decode(png_base64))
        log.error("Failure screenshot: %s (url: %s)", path, web_driver.current_url)
    except WebDriverException as exc:  # the browser may already be gone
        log.error("Could not capture failure screenshot: %s", exc)
        return
    html_plugin = item.config.pluginmanager.getplugin("html")
    if html_plugin is not None:
        # Embedded as base64, so the image travels with a self-contained report (e.g. a CI artifact).
        extras = getattr(report, "extras", [])
        extras.append(html_plugin.extras.image(png_base64, name="Failure screenshot"))
        report.extras = extras
