"""StreamList: which links count as streamer cards, which cards are live, and which one is chosen."""

from __future__ import annotations

import logging

import pytest

from components.stream_list import StreamList

pytestmark = pytest.mark.unit

BELOW_THE_FOLD = "position:absolute; top:3000px; left:0;"


def card(channel: str, text: str, style: str = "") -> str:
    return f'<article style="{style}"><a href="/{channel}">{channel}</a><p>{text}</p></article>'


def test_cards_are_channel_links_deduplicated_in_page_order(open_page, browser):
    open_page(
        "/list",
        "<main>"
        '<article><a href="/alpha">Alpha</a><a href="/alpha/home">home</a><p>12 viewers</p></article>'
        '<article><a href="/directory">Browse</a></article>'  # site page, not a channel
        '<article><a href="/directory/category/starcraft-ii">StarCraft II</a></article>'  # two segments
        '<article><a href="/videos">Videos</a></article>'  # reserved name
        '<article><a href="/ab">too short</a></article>'  # channel names have 3-25 characters
        '<article><a href="/beta">Beta</a><p>Live</p></article>'
        '<article><a href="/alpha">Alpha again</a></article>'
        "</main>",
    )
    assert [c.channel for c in StreamList(browser).cards()] == ["alpha", "beta"]


def test_links_outside_cards_are_used_only_when_there_are_no_cards(open_page, browser):
    open_page("/no-articles", '<main><a href="/gamma">Gamma</a></main>')
    assert [c.channel for c in StreamList(browser).cards()] == ["gamma"]

    open_page("/with-articles", '<main><a href="/gamma">Gamma</a>' + card("delta", "5 viewers") + "</main>")
    assert [c.channel for c in StreamList(browser).cards()] == ["delta"]


@pytest.mark.parametrize(
    ("text", "live"),
    [
        ("108 viewers", True),
        ("6.6K viewers", True),
        ("1,234 viewers", True),
        ("1 viewer", True),
        ("StarCraft II<br>LIVE<br>English", True),
        ("Last live 3 days ago", False),
        ("Live music all day", False),
        ("Offline", False),
    ],
)
def test_live_detection(open_page, browser, text, live):
    open_page("/live", "<main>" + card("streamer1", text) + "</main>")
    (only,) = StreamList(browser).cards()
    assert only.is_live is live


def test_a_live_card_below_the_fold_beats_an_offline_card_in_view(open_page, browser):
    open_page(
        "/choose",
        "<main>" + card("offline1", "Last live yesterday") + card("live1", "50 viewers", BELOW_THE_FOLD) + "</main>",
    )
    assert StreamList(browser).choose().channel == "live1"


def test_among_live_cards_the_one_in_view_wins(open_page, browser):
    open_page(
        "/choose",
        "<main>" + card("far_away", "900 viewers", BELOW_THE_FOLD) + card("in_view", "3 viewers") + "</main>",
    )
    assert StreamList(browser).choose().channel == "in_view"


def test_with_nobody_live_the_card_in_view_is_opened_with_a_warning(open_page, browser, caplog):
    open_page(
        "/choose",
        "<main>" + card("far_away", "Offline", BELOW_THE_FOLD) + card("in_view", "Last live 2 days ago") + "</main>",
    )
    with caplog.at_level(logging.WARNING, logger="components.stream_list"):
        chosen = StreamList(browser).choose()
    assert chosen.channel == "in_view"
    assert "No live streamer found" in caplog.text


def test_choose_returns_none_when_the_list_is_empty(open_page, browser):
    open_page("/empty", "<main><h2>Please try a different keyword</h2></main>")
    assert StreamList(browser).choose() is None
