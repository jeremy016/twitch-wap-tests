"""Fixtures for the framework's own unit tests.

These tests never contact Twitch. A small HTTP server on 127.0.0.1 serves hand-written pages that
mimic the parts of m.twitch.tv the framework relies on, and one headless Chrome (built by the
framework's own create_driver, so with the same mobile emulation) is shared by the whole session.
"""

from __future__ import annotations

import threading
from collections.abc import Iterator
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

import pytest

from config.settings import Settings
from core.driver_factory import create_driver

_PAGE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>body {{ margin: 0; font-family: sans-serif; }}</style>
</head><body>{body}</body></html>"""


@dataclass
class FakeSite:
    """Serves pages registered by path. Query strings are ignored, so /search?term=x serves /search."""

    base_url: str
    pages: dict[str, str] = field(default_factory=dict)

    def serve(self, path: str, body: str) -> str:
        self.pages[path] = _PAGE.format(body=body)
        return self.base_url + path


def _make_handler(site: FakeSite) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802 (name required by BaseHTTPRequestHandler)
            html = site.pages.get(urlparse(self.path).path)
            if html is None:
                self.send_error(404)
                return
            data = html.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *args) -> None:  # keep the test output quiet
            pass

    return Handler


@pytest.fixture(scope="session")
def _site_server() -> Iterator[FakeSite]:
    site = FakeSite(base_url="")
    server = ThreadingHTTPServer(("127.0.0.1", 0), _make_handler(site))
    site.base_url = f"http://127.0.0.1:{server.server_address[1]}"
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield site
    server.shutdown()
    server.server_close()


@pytest.fixture
def site(_site_server: FakeSite) -> FakeSite:
    """The fake site, emptied before each test."""
    _site_server.pages.clear()
    return _site_server


@pytest.fixture(scope="session")
def unit_settings(_site_server: FakeSite) -> Settings:
    """Short timeouts: every page is local, so anything slow is a real failure."""
    return Settings(
        base_url=_site_server.base_url,
        headless=True,
        default_timeout=3,
        short_timeout=0.5,
        page_load_timeout=10,
        video_ready_timeout=6,
    )


@pytest.fixture(scope="session")
def browser(unit_settings: Settings):
    web_driver = create_driver(unit_settings)
    yield web_driver
    web_driver.quit()


@pytest.fixture
def open_page(site: FakeSite, browser):
    """Serve `body` at `path` and load it in the browser."""

    def load(path: str, body: str) -> None:
        browser.get(site.serve(path, body))

    return load
