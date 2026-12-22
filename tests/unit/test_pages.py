"""Page objects against the local fake site: mobile check, search icon, search fallback, scrolling,
selecting a streamer and waiting for the stream."""

from __future__ import annotations

import logging
import warnings

import pytest

import pages.search_page as search_page_module
from config.settings import Settings
from pages.category_page import CategoryPage
from pages.home_page import HomePage
from pages.results_page import NoStreamersError, ResultsPage
from pages.search_page import NoSearchResultsError, SearchFallbackWarning, SearchPage, SearchTimeoutError
from pages.streamer_page import StreamerPage

pytestmark = pytest.mark.unit

SEARCH_FORM = '<form action="/search"><input type="search" name="term" data-a-target="tw-input"></form>'
EMPTY_RESULTS = SEARCH_FORM + "<main><h2>Please try a different keyword</h2></main>"
LIVE_CARD = '<main><article><a href="/esl_sc2">ESL SC2</a><p>2.1K viewers</p></article></main>'


# ---- HomePage.is_mobile_site: a fake driver, so the host name can be anything -------------------
class FakeDriver:
    def __init__(self, url: str, screen_width: int):
        self.current_url = url
        self.screen_width = screen_width

    def execute_script(self, script: str, *args):
        assert "screen.width" in script
        return self.screen_width


@pytest.mark.parametrize(
    ("url", "width", "mobile"),
    [
        ("https://m.twitch.tv/", 412, True),
        ("https://m.twitch.tv/directory", 390, True),
        ("https://www.twitch.tv/", 412, False),  # redirected to the desktop site
        ("https://m.twitch.tv/", 1280, False),  # mobile host but a desktop-sized screen
    ],
)
def test_mobile_site_needs_the_mobile_host_and_a_phone_sized_screen(url, width, mobile):
    assert HomePage(FakeDriver(url, width), Settings(device_name="pixel_7")).is_mobile_site() is mobile


# ---- HomePage.open_search: header icon first, Browse tab as the fallback -------------------------
def test_open_search_taps_the_header_icon_when_there_is_one(site, browser, unit_settings, caplog):
    site.serve("/", '<header><a href="/search" aria-label="Search">Search</a></header><a href="/directory">Browse</a>')
    site.serve("/search", SEARCH_FORM)
    with caplog.at_level(logging.INFO, logger="pages.home_page"):
        page = HomePage(browser, unit_settings).open().open_search()
    assert isinstance(page, SearchPage)
    assert browser.current_url.endswith("/search")
    assert "Tapping the header search icon" in caplog.text


def test_open_search_falls_back_to_browse_and_says_so(site, browser, unit_settings, caplog):
    site.serve("/", '<nav><a href="/directory">Browse</a></nav>')
    site.serve("/directory", SEARCH_FORM)
    with caplog.at_level(logging.INFO, logger="pages.home_page"):
        HomePage(browser, unit_settings).open().open_search()
    assert browser.current_url.endswith("/directory")
    assert "No header search icon" in caplog.text


# ---- SearchPage.search: the fallback is narrow --------------------------------------------------
@pytest.fixture
def search_page(site, browser, unit_settings) -> SearchPage:
    browser.get(site.serve("/directory", SEARCH_FORM))
    return SearchPage(browser, unit_settings).wait_until_open()


def test_search_with_results_stays_on_the_search_page(site, search_page, browser):
    site.serve("/search", SEARCH_FORM + LIVE_CARD)
    with warnings.catch_warnings():
        warnings.simplefilter("error")  # no fallback warning may be raised
        result = search_page.search("StarCraft II", fallback_category="starcraft-ii")
    assert result is search_page
    assert "term=StarCraft+II" in browser.current_url


def test_empty_results_without_a_fallback_category_fail(site, search_page):
    site.serve("/search", EMPTY_RESULTS)
    with pytest.raises(NoSearchResultsError, match="Please try a different keyword"):
        search_page.search("StarCraft II")


def test_empty_results_without_an_integrity_failure_fail(site, search_page):
    # The real check runs here: the fake site sends no GraphQL traffic, so nothing reports a failed check.
    site.serve("/search", EMPTY_RESULTS)
    with pytest.raises(NoSearchResultsError, match="looks like a real search failure"):
        search_page.search("StarCraft II", fallback_category="starcraft-ii")


def test_a_detected_integrity_failure_continues_on_the_category_page(site, search_page, browser, monkeypatch):
    monkeypatch.setattr(search_page_module, "integrity_check_failed", lambda _driver: True)
    site.serve("/search", EMPTY_RESULTS)
    site.serve("/directory/category/starcraft-ii", LIVE_CARD)
    with pytest.warns(SearchFallbackWarning, match="blocked by Twitch's integrity check"):
        result = search_page.search("StarCraft II", fallback_category="starcraft-ii")
    assert isinstance(result, CategoryPage)
    assert browser.current_url.endswith("/directory/category/starcraft-ii")


def test_a_timeout_fails_even_when_an_integrity_failure_would_allow_the_fallback(site, search_page, monkeypatch):
    monkeypatch.setattr(search_page_module, "integrity_check_failed", lambda _driver: True)
    site.serve("/search", SEARCH_FORM + "<main><p>Loading…</p></main>")  # neither results nor the empty state
    with pytest.raises(SearchTimeoutError):
        search_page.search("StarCraft II", fallback_category="starcraft-ii")


def test_a_category_page_with_no_channels_fails(site, browser, unit_settings):
    site.serve("/directory/category/empty-game", "<main><p>No live channels</p></main>")
    with pytest.raises(NoStreamersError, match="No channels listed"):
        CategoryPage(browser, unit_settings).open("empty-game")


# ---- BasePage.scroll_down -----------------------------------------------------------------------
def test_scroll_down_scrolls_the_page_one_screen_at_a_time(open_page, browser, unit_settings):
    open_page("/tall", '<div style="height:6000px">tall</div>')
    ResultsPage(browser, unit_settings).scroll_down(times=2)
    inner_height = browser.execute_script("return window.innerHeight")
    assert browser.execute_script("return window.scrollY") == pytest.approx(2 * int(inner_height * 0.8), abs=2)


def test_scroll_down_scrolls_the_list_container_when_the_page_itself_does_not_scroll(open_page, browser, unit_settings):
    open_page(
        "/container",
        '<main style="height:100vh; overflow-y:auto"><div style="height:6000px">list</div></main>'
        "<style>html, body { height:100%; overflow:hidden; }</style>",
    )
    ResultsPage(browser, unit_settings).scroll_down(times=1)
    assert browser.execute_script("return window.scrollY") == 0
    assert browser.execute_script("return document.querySelector('main').scrollTop") > 0


# ---- ResultsPage.select_streamer and StreamerPage.wait_until_loaded ----------------------------
# A real <video> fed by a canvas, so readyState, paused and currentTime behave as in a browser.
# With autostart=False the video only plays after the mature-content pop-up is dismissed.
def _channel_page(autostart: bool) -> str:
    start = "v.play();" if autostart else ""
    gate = (
        ""
        if autostart
        else '<div id="gate"><button onclick="v.play(); this.parentNode.remove()">Start Watching</button></div>'
    )
    return (
        f'{gate}<div data-a-target="video-player"><video id="v" muted playsinline width="320" height="180"></video>'
        "</div><script>"
        "const c = document.createElement('canvas'); c.width = 64; c.height = 36;"
        "const g = c.getContext('2d'); let i = 0;"
        "setInterval(() => { g.fillStyle = (i++ % 2) ? '#f00' : '#00f'; g.fillRect(0, 0, 64, 36); }, 40);"
        f"const v = document.getElementById('v'); v.srcObject = c.captureStream(25); {start}"
        "</script>"
    )


def test_select_streamer_opens_the_chosen_channel(site, browser, unit_settings):
    site.serve("/directory/category/starcraft-ii", LIVE_CARD)
    site.serve("/esl_sc2", _channel_page(autostart=True))
    streamer = CategoryPage(browser, unit_settings).open("starcraft-ii").select_streamer()
    assert streamer.channel == "esl_sc2"
    streamer.wait_until_loaded()
    assert browser.current_url.endswith("/esl_sc2")


def test_select_streamer_fails_clearly_when_nobody_is_listed(open_page, browser, unit_settings):
    open_page("/empty", "<main></main>")
    with pytest.raises(NoStreamersError, match="No streamer to select"):
        ResultsPage(browser, unit_settings).select_streamer()


def test_wait_until_loaded_dismisses_a_popup_that_blocks_playback(site, browser, unit_settings):
    site.serve("/gated_channel", _channel_page(autostart=False))
    browser.get(site.base_url + "/gated_channel")
    StreamerPage(browser, unit_settings, "gated_channel").wait_until_loaded()
    assert not browser.find_elements("id", "gate")
    state = browser.execute_script("const v = document.querySelector('video'); return [v.paused, v.currentTime];")
    assert state[0] is False and state[1] > 0


def test_a_stream_that_never_plays_fails_with_the_video_state(site, browser):
    site.serve("/paused_channel", _channel_page(autostart=True).replace("v.play();", ""))
    browser.get(site.base_url + "/paused_channel")
    quick = Settings(base_url=site.base_url, default_timeout=3, short_timeout=0.5, video_ready_timeout=2)
    with pytest.raises(AssertionError, match=r"did not start playing in 2s \(video state: .*'paused': True"):
        StreamerPage(browser, quick, "paused_channel").wait_until_loaded()
