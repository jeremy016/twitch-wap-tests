"""Central test configuration.

The site URL, device, headless mode, browser language and timeouts can be
overridden with environment variables, and some of them with pytest
command-line options (see conftest.py and the README), so the same suite
runs locally, headless in CI, or against another device profile without
code changes. The artifacts folder is fixed to <project>/artifacts.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from config.devices import DEVICES, DeviceProfile

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def _env_bool(name: str, default: bool) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    base_url: str = "https://m.twitch.tv"
    device_name: str = "pixel_7"
    headless: bool = False
    language: str = "en-US"
    # Explicit waits (seconds)
    default_timeout: float = 15
    short_timeout: float = 2  # for optional elements, e.g. a header icon that may not exist
    page_load_timeout: float = 45
    video_ready_timeout: float = 45
    # Where screenshots and reports are written
    artifacts_dir: Path = field(default=PROJECT_ROOT / "artifacts")

    @property
    def device(self) -> DeviceProfile:
        try:
            return DEVICES[self.device_name]
        except KeyError as exc:
            known = ", ".join(sorted(DEVICES))
            raise ValueError(f"Unknown device '{self.device_name}'. Known devices: {known}") from exc

    @property
    def screenshots_dir(self) -> Path:
        return self.artifacts_dir / "screenshots"

    @classmethod
    def from_env(cls, **overrides) -> Settings:
        values = {
            "base_url": os.getenv("TWITCH_BASE_URL", cls.base_url),
            "device_name": os.getenv("TEST_DEVICE", cls.device_name),
            "headless": _env_bool("HEADLESS", cls.headless),
            "language": os.getenv("BROWSER_LANG", cls.language),
            "default_timeout": float(os.getenv("DEFAULT_TIMEOUT", cls.default_timeout)),
            "short_timeout": float(os.getenv("SHORT_TIMEOUT", cls.short_timeout)),
            "page_load_timeout": float(os.getenv("PAGE_LOAD_TIMEOUT", cls.page_load_timeout)),
            "video_ready_timeout": float(os.getenv("VIDEO_READY_TIMEOUT", cls.video_ready_timeout)),
        }
        values.update({k: v for k, v in overrides.items() if v is not None})
        return cls(**values)
