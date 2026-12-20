"""WAP: search Twitch for a game, open a streamer and capture the loaded stream."""

from __future__ import annotations

import pytest

from pages.home_page import HomePage

# (search term, category slug used if Twitch blocks the search for automated browsers)
SEARCH_CASES = [("StarCraft II", "starcraft-ii")]


@pytest.mark.wap
@pytest.mark.parametrize(("search_term", "fallback_category"), SEARCH_CASES, ids=[c[0] for c in SEARCH_CASES])
def test_search_and_open_streamer(driver, settings, screenshot_path, search_term, fallback_category):
    # 1. Go to Twitch, and make sure the mobile (WAP) site is served, not the desktop one
    home = HomePage(driver, settings).open()
    assert home.is_mobile_site(), f"Expected the mobile site, got {driver.current_url}"

    # 2-3. Tap the search icon and search
    results = home.open_search().search(search_term, fallback_category=fallback_category)

    # 4. Scroll down two times
    results.scroll_down(times=2)

    # 5. Select one streamer
    streamer = results.select_streamer()

    # 6. Wait until the page and stream are loaded (pop-ups handled), then take a screenshot
    streamer.wait_until_loaded()
    shot = streamer.take_screenshot(screenshot_path(streamer.channel))

    assert shot.exists() and shot.stat().st_size > 0, "Screenshot file is empty"
