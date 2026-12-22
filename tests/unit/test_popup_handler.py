"""PopupHandler: closes known pop-ups, leaves everything else alone, never fails when nothing shows."""

from __future__ import annotations

import pytest

from components.popup_handler import Popup, PopupHandler, button_with_text

pytestmark = pytest.mark.unit

# Each button records its click in document.title, so the test can see what was clicked.
MODAL = '<div id="modal"><button onclick="document.title=\'{label}\'; this.parentNode.remove()">{label}</button></div>'


def test_a_visible_popup_is_closed_and_reported(open_page, browser):
    open_page("/cookies", MODAL.format(label="Proceed"))
    assert PopupHandler(browser).dismiss_all() == ["cookie consent banner"]
    assert browser.title == "Proceed"
    assert not browser.find_elements("id", "modal")


def test_button_text_matching_ignores_case_and_spacing(open_page, browser):
    open_page("/mature", MODAL.format(label="  START   WATCHING "))
    assert PopupHandler(browser).dismiss_all() == ["mature content gate"]


def test_several_popups_are_closed_in_one_call(open_page, browser):
    open_page("/both", MODAL.format(label="Proceed") + MODAL.format(label="Continue Watching"))
    assert PopupHandler(browser).dismiss_all() == ["cookie consent banner", "sign-up / app prompt"]


def test_hidden_buttons_are_not_clicked(open_page, browser):
    open_page("/hidden", '<button style="display:none" onclick="document.title=\'clicked\'">Proceed</button>')
    assert PopupHandler(browser).dismiss_all() == []
    assert browser.title != "clicked"


def test_unknown_buttons_such_as_close_this_stream_are_left_alone(open_page, browser):
    open_page("/stream", "<button onclick=\"document.title='clicked'\">Close this stream</button>")
    assert PopupHandler(browser).dismiss_all() == []
    assert browser.title != "clicked"


def test_nothing_showing_is_not_an_error(open_page, browser):
    open_page("/plain", "<main><p>No pop-ups here</p></main>")
    handler = PopupHandler(browser)
    assert handler.dismiss_all() == []
    assert handler.dismiss_all() == []


def test_a_covered_button_is_clicked_through_javascript(open_page, browser):
    open_page(
        "/covered",
        '<button style="margin:40px" onclick="document.title=\'clicked\'">I Understand</button>'
        '<div style="position:fixed; inset:0; z-index:10; background:transparent"></div>',
    )
    assert PopupHandler(browser).dismiss_all() == ["content warning"]
    assert browser.title == "clicked"


def test_a_new_popup_is_one_entry(open_page, browser):
    open_page("/custom", MODAL.format(label="Got it"))
    handler = PopupHandler(browser, popups=(Popup("tooltip", button_with_text("Got it")),))
    assert handler.dismiss_all() == ["tooltip"]
