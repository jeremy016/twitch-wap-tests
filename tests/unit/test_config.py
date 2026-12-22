"""Device profiles, settings and Chrome options: pure Python, no browser."""

from __future__ import annotations

import pytest

from config.devices import DEVICES
from config.settings import Settings, _env_bool
from core.driver_factory import build_chrome_options

pytestmark = pytest.mark.unit


def test_android_profile_sends_mobile_client_hints():
    emulation = DEVICES["pixel_7"].to_mobile_emulation()
    assert emulation["deviceMetrics"] == {"width": 412, "height": 915, "pixelRatio": 2.625, "touch": True}
    assert "Android" in emulation["userAgent"]
    assert emulation["clientHints"] == {"platform": "Android", "mobile": True}


def test_iphone_profile_sends_no_client_hints():
    # Safari does not send User-Agent Client Hints, so the iPhone profile must not either.
    emulation = DEVICES["iphone_14"].to_mobile_emulation()
    assert emulation["deviceMetrics"]["width"] == 390
    assert "iPhone" in emulation["userAgent"]
    assert "clientHints" not in emulation


def test_unknown_device_names_the_known_ones():
    with pytest.raises(ValueError, match="iphone_14, pixel_7"):
        _ = Settings(device_name="nokia_3310").device


@pytest.mark.parametrize(
    ("raw", "expected"),
    [("1", True), ("true", True), (" Yes ", True), ("on", True), ("0", False), ("no", False), ("", False)],
)
def test_env_bool(monkeypatch, raw, expected):
    monkeypatch.setenv("HEADLESS", raw)
    assert _env_bool("HEADLESS", default=not expected) is expected


def test_env_bool_uses_default_when_unset(monkeypatch):
    monkeypatch.delenv("HEADLESS", raising=False)
    assert _env_bool("HEADLESS", default=True) is True


def test_environment_overrides_defaults(monkeypatch):
    monkeypatch.setenv("TEST_DEVICE", "iphone_14")
    monkeypatch.setenv("HEADLESS", "true")
    monkeypatch.setenv("DEFAULT_TIMEOUT", "5")
    settings = Settings.from_env()
    assert settings.device_name == "iphone_14"
    assert settings.headless is True
    assert settings.default_timeout == 5.0


def test_command_line_beats_environment_and_none_is_ignored(monkeypatch):
    monkeypatch.setenv("TEST_DEVICE", "iphone_14")
    monkeypatch.setenv("TWITCH_BASE_URL", "https://example.test")
    # conftest.py passes None for every option the user did not give.
    settings = Settings.from_env(device_name="pixel_7", base_url=None, headless=None)
    assert settings.device_name == "pixel_7"
    assert settings.base_url == "https://example.test"


def test_chrome_options_carry_emulation_language_and_performance_log():
    settings = Settings(device_name="pixel_7", headless=True, language="en-US")
    options = build_chrome_options(settings)
    assert options.experimental_options["mobileEmulation"] == DEVICES["pixel_7"].to_mobile_emulation()
    assert options.experimental_options["prefs"] == {"intl.accept_languages": "en-US"}
    assert "--headless=new" in options.arguments
    assert "--lang=en-US" in options.arguments
    assert "--window-size=452,1075" in options.arguments
    assert options.to_capabilities()["goog:loggingPrefs"] == {"performance": "ALL"}


def test_headed_run_has_no_headless_flag():
    assert not any(a.startswith("--headless") for a in build_chrome_options(Settings(headless=False)).arguments)


def test_automation_is_not_hidden_from_the_site():
    # Deliberate: the framework does not try to get around bot detection (see README).
    options = build_chrome_options(Settings())
    assert "excludeSwitches" not in options.experimental_options
    assert "useAutomationExtension" not in options.experimental_options
    assert not any("AutomationControlled" in a for a in options.arguments)
