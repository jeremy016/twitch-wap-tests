"""Device profiles for Chrome's mobile emulation.

Profiles are spelled out (metrics + user agent) instead of relying on
Chrome's built-in device names, which change between Chrome releases.
Adding a device is one entry in DEVICES.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class DeviceProfile:
    name: str
    width: int
    height: int
    pixel_ratio: float
    user_agent: str
    platform: str | None = None  # User-Agent Client Hints platform; None for Safari, which sends no hints

    def to_mobile_emulation(self) -> dict:
        emulation = {
            "deviceMetrics": {
                "width": self.width,
                "height": self.height,
                "pixelRatio": self.pixel_ratio,
                "touch": True,
            },
            "userAgent": self.user_agent,
        }
        if self.platform:
            emulation["clientHints"] = {"platform": self.platform, "mobile": True}
        return emulation


DEVICES: dict[str, DeviceProfile] = {
    "pixel_7": DeviceProfile(
        name="Pixel 7",
        width=412,
        height=915,
        pixel_ratio=2.625,
        user_agent=(
            "Mozilla/5.0 (Linux; Android 14; Pixel 7) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36"
        ),
        platform="Android",
    ),
    "iphone_14": DeviceProfile(
        name="iPhone 14",
        width=390,
        height=844,
        pixel_ratio=3.0,
        user_agent=(
            "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 "
            "(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"
        ),
    ),
}
