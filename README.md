# Twitch WAP Tests

Automated mobile-web (WAP) test for Twitch, written in Python with Selenium and pytest and run in Chrome's mobile emulation.
It is set up as the start of a framework for testing the Twitch mobile site, not as a single script.

![Test running locally](docs/demo.gif)

*A local run on 20 December 2026 (Pixel 7 emulation, played at 2x). In this run Twitch's integrity check blocked search for the automated browser, so the test typed the term, detected the empty result and continued on the StarCraft II category page (see Known deviation below). The GIF ends with the screenshot the test saved: macOS screen recording shows Chrome's hardware-decoded video as black, while the test's own screenshot shows the stream playing.*

> **Known deviation from the spec.** Twitch's search API answers Selenium-driven Chrome with `IntegrityCheckFailed`, so the results page is empty ("Please try a different keyword"). The same search in Chrome on a physical phone returns results ([screenshot](docs/phone_chrome_search.png)). The test does not try to get around the check. It types *StarCraft II* and, when the empty state appears, reads Twitch's GraphQL responses from Chrome's performance log. Only if one of them reports the failed integrity check ([captured response](docs/search_integrity_check.txt)) does it continue on the StarCraft II category page, where it scrolls, selects a live streamer and takes the screenshot. An empty result for any other reason, or a search that times out, fails the test, so a real search outage is not hidden. The fallback is logged as a WARNING and raised as a `SearchFallbackWarning`, which pytest lists in the warnings summary at the end of the run. The category page is opened by URL, not through the UI. Without a fallback category (`fallback_category=None`), the test fails at the search step.

## Scenario

| Step | Action | Where it lives |
|---|---|---|
| 1 | Go to Twitch, and check that the mobile (WAP) site is served | `HomePage.open()`, `HomePage.is_mobile_site()` |
| 2 | Tap the search icon | `HomePage.open_search()` |
| 3 | Search for *StarCraft II* | `SearchPage.search()` (falls back to `CategoryPage` when Twitch blocks the search, see Known deviation) |
| 4 | Scroll down 2 times | `BasePage.scroll_down(times=2)` |
| 5 | Select one streamer (from the search results, or from the category page after the fallback) | `ResultsPage.select_streamer()` with `StreamList` |
| 6 | Wait until the page is loaded, handle any pop-up, take a screenshot | `StreamerPage.wait_until_loaded()`, `BasePage.take_screenshot()` |

## Quick start

Requirements: Python 3.10+ and Google Chrome. Selenium Manager downloads the matching chromedriver.

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m pytest                   # unit tests + the Twitch flow, Pixel 7 emulation (default)
python -m pytest --device iphone_14
python -m pytest -m wap            # only the Twitch flow against the live site
python -m pytest -m unit           # only the framework's unit tests (offline, about 20 s)
```

`python -m pytest` runs the pytest installed in `.venv`. A bare `pytest` can pick up another installation first (for example Conda's base environment) and fail with `No module named 'selenium'`.

The screenshot is saved to `artifacts/screenshots/` and an HTML report to `artifacts/report.html`.

### Options

| Option | Environment variable | Default |
|---|---|---|
| `--device pixel_7` / `--device iphone_14` | `TEST_DEVICE` | `pixel_7` |
| `--headless` | `HEADLESS=true` | off |
| `--base-url` | `TWITCH_BASE_URL` | `https://m.twitch.tv` |
| | `BROWSER_LANG` | `en-US` |
| | `DEFAULT_TIMEOUT`, `SHORT_TIMEOUT`, `PAGE_LOAD_TIMEOUT`, `VIDEO_READY_TIMEOUT` | 15 s, 2 s, 45 s, 45 s |
| `--reruns 1` (pytest-rerunfailures) | | off |

The device profiles use fixed user-agent strings so the served site does not change from one machine to the next. The Pixel 7 string names `Chrome/131`, while the browser that runs is the local Chrome (159 in the recorded runs), so the user agent and the engine version differ. Both profiles passed against the live site on 20 December 2026. The iPhone profile sends no client hints, as Safari sends none.

### Unit tests

The framework's own logic has its own tests in `tests/unit/` (63 tests). They never contact Twitch: a small HTTP server on `127.0.0.1` serves hand-written pages that mimic the parts of m.twitch.tv the framework relies on (the search results page is modelled on what a phone shows, since an automated browser never receives real results), and one headless Chrome, built by the same `create_driver`, loads them. They cover:

- **Stream cards** (`StreamList`): which links count as channels, live detection ("6.6K viewers" and a "Live" badge count, "Last live 3 days ago" does not), and the choice order (live and in view, then live, then in view).
- **Pop-ups** (`PopupHandler`): known pop-ups are closed and reported, hidden or unknown buttons such as "Close this stream" are left alone, a covered button is clicked through JavaScript.
- **Search fallback** (`SearchPage.search`): results stay on the search page; an empty result fails unless a failed integrity check was detected; a timeout fails even then.
- **Integrity-check detection** (`core/network_log.py`), with a fake driver feeding performance-log entries.
- **Pages**: the mobile-site check, header icon versus Browse, scrolling the page or its list container, selecting a streamer, and waiting for a real `<video>` (fed by a canvas) to play, including a pop-up that blocks playback.
- **Configuration**: device profiles, environment and command-line overrides, Chrome options, and that automation is not hidden from the site.

They run on every push and pull request (`.github/workflows/unit.yml`), together with `ruff`.

## Project structure

```
.
├── config/
│   ├── settings.py          # one Settings object; env vars and CLI options override it
│   └── devices.py           # mobile emulation profiles (metrics, user agent, client hints)
├── core/
│   ├── driver_factory.py    # the only place that configures Chrome
│   └── network_log.py       # reads Twitch's GraphQL responses from Chrome's performance log
├── components/              # parts shared by several pages
│   ├── popup_handler.py     # data-driven pop-up / modal dismissal
│   └── stream_list.py       # stream cards: channel links, live check, which one to open
├── pages/                   # Page Object Model
│   ├── base_page.py         # explicit waits, safe clicks and typing, scrolling, screenshots
│   ├── home_page.py
│   ├── results_page.py      # base for pages that list streamers
│   ├── search_page.py
│   ├── category_page.py     # /directory/category/<game>, the fallback when search is blocked
│   └── streamer_page.py
├── docs/
│   ├── demo.gif             # recording of a local run (shown at the top of this README)
│   ├── phone_chrome_search.png  # the same search in Chrome on a real phone, for comparison
│   ├── search_integrity_check.txt  # Twitch's response to the automated search
│   └── real_phone_selenium_search.*  # the same block when Selenium drives a real phone's Chrome
├── tests/
│   ├── test_search_streamer.py   # the WAP flow against the live site
│   └── unit/                 # the framework's own tests, offline (local pages, headless Chrome)
├── conftest.py              # fixtures, CLI options, screenshot on failure
├── pytest.ini
├── requirements.txt
├── pyproject.toml           # ruff lint settings
└── .github/workflows/
    ├── tests.yml            # the live-site flow, headless, triggered manually
    └── unit.yml             # unit tests and ruff on every push and pull request
```

## Design decisions

- **Page Object Model.** Tests describe the user flow; locators and waits live in page classes. A UI change means editing one page class, not every test.
- **Explicit waits only.** No `time.sleep`. Every wait has a condition and a timeout; the timeouts come from settings, except the half-second probe for the player inside the stream wait loop.
- **"Fully loaded" is defined, not guessed.** The streamer page counts as loaded when the document is complete, the player is visible, and the `<video>` element has buffered enough to play (`readyState >= 3`), is not paused and has a playback position above 0. On timeout the error reports the video's state, so a failure says why.
- **Pop-ups are data.** `PopupHandler` holds a list of known pop-ups, each with the locator that closes it. The sign-up / app prompt was seen on the live site on 20 December 2026; the cookie banner, the mature-content gate ("Start Watching") and the "I Understand" content warning were not seen in these runs, so their locators follow Twitch's usual button text and are not yet verified. It runs after each page loads, whenever a click is blocked, and on every poll of the stream wait, so a modal that shows up while the video loads is still handled. A new pop-up is one new entry.
- **Live streamers first.** After scrolling, the test prefers a live streamer that is in view, then any live streamer; an offline channel would never start a video, so one is opened only when no result is live, with a warning in the log.
- **The mobile site is verified.** The test asserts that Twitch served `m.twitch.tv` at a phone-sized viewport, so a run that silently falls back to the desktop site fails.
- **Device profiles are explicit.** Width, height, pixel ratio, user agent and client hints are spelled out instead of relying on Chrome's built-in device names, which change between Chrome versions.
- **Resilient selection.** Streamers are found by their channel URL (`/<login>`) rather than by CSS classes, which Twitch generates and changes often.
- **Evidence on failure.** When a test fails, a screenshot is saved to `artifacts/failures/` and embedded in the HTML report.
- **Scales by data.** Search terms are parametrized and devices are a dictionary, so new cases and devices need no new code.
- **Components for shared parts.** The stream-card rules live in `StreamList`, used by both the search results and the category page.

## Locator strategy

Locators are chosen in this order, and each page keeps its locators at the top of the class:

1. **Twitch's own test attributes** (`data-a-target`): the video player (`video-player`). The search box has `tw-input`, but Twitch puts that on every text box, so `input[type='search']` is what picks it.
2. **Structure and standard attributes**: links by `href` (`/directory`, `/<channel>`), `input[type='search']`, `<article>` cards.
3. **Accessible names** (`aria-label`) as a fallback, e.g. the player's "Twitch video player".
4. **Visible text**, only where m.twitch.tv offers nothing else. On 20 December 2026 the pop-up buttons, the "Please try a different keyword" empty state and the live badge had no test attributes. To keep these stable the browser language is pinned to `en-US` through Chrome's `intl.accept_languages` preference (`--lang` alone is ignored on macOS), and each text appears in one place only.

## Notes on the live site

Observed in the runs on 20 December 2026 (Chrome 159 on macOS, Pixel 7 emulation). The live site can change.

- **Search icon.** The spec's screenshot shows a magnifier in the page header. The code taps it when it is present; on 20 December 2026 the header had none, so the test tapped the magnifier of the **Browse** tab in the bottom navigation. The log says which one was used.
- **Search is blocked for automated browsers.** Twitch's search API answered the Selenium-driven browser with `"failed integrity check"` (`IntegrityCheckFailed`, `"challenge": {"type": "integrity"}`), so the page showed "Please try a different keyword". Chrome on a physical Android phone on the same network got results for the same search ([screenshot](docs/phone_chrome_search.png)). The test does not try to get around this check. When the search comes back empty and a GraphQL response reports this check (detected by `core/network_log.py`), it logs a WARNING, raises a `SearchFallbackWarning` and continues on the game's category page (`/directory/category/starcraft-ii`). An empty search without that response fails the test. The scroll, selection, playback and screenshot steps then run on that page instead of on the search results.
- **A real phone does not change this.** On 22 December 2026 Selenium drove the Chrome app on a physical Pixel 5 (ChromeDriver's Android mode, no emulation, automation not hidden). The same search came back empty with the same `IntegrityCheckFailed` response, so the check targets automated browsers, not the emulation. This was a one-off experiment ([log](docs/real_phone_selenium_search.txt), [screenshot](docs/real_phone_selenium_search.png)); the framework itself still uses Chrome's mobile emulation, as the spec asks.
- **Sign-up and app prompts.** About a second after tapping Browse, a "Create an account" or a "Get the Twitch app" modal can open over the search box. `PopupHandler` closes either with its "Continue watching" button, and typing retries once after closing pop-ups.
- **Cookie banner.** A "Proceed" consent banner may appear on the first visit in some regions; it did not appear in these runs. `PopupHandler` has an entry for it.
- **Language.** Without the `intl.accept_languages` preference, Chrome on macOS sent the system language and Twitch answered in Traditional Chinese.
- **Viewport check.** While the home page is still rendering, `window.innerWidth` can be wider than the device, so the mobile check uses `screen.width`, the emulated device width. Under emulation that width always matches the profile, so the deciding part of the check is the `m.twitch.tv` host; the width check guards against a profile that was not applied.
- Twitch is a live site: results and streamers change minute to minute, so the test picks a live streamer in view after scrolling instead of a fixed one. `--reruns 1` absorbs one-off network hiccups.
- The live-site workflow (`tests.yml`) is manual-only, because the live site may block traffic from CI runners. It has not been run in CI yet. The unit tests do not depend on Twitch and run on every push (`unit.yml`).

## Possible next steps

- Run on several device profiles in parallel with `pytest-xdist`.
- Add visual checks of the screenshot (e.g. the player area is not blank).
- Add more flows (category browsing, channel tabs) reusing the same page objects.
