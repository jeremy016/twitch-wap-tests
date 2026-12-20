"""Reads Twitch's GraphQL responses from Chrome's performance log.

Used to tell *why* a page came back empty, so the test only adapts to a known cause
and fails on anything else.
"""

from __future__ import annotations

import json
import logging

from selenium.common.exceptions import WebDriverException
from selenium.webdriver.remote.webdriver import WebDriver

log = logging.getLogger(__name__)

GQL_HOST = "gql.twitch.tv"
_INTEGRITY_MARKERS = ("IntegrityCheckFailed", "failed integrity check")


def _gql_response_ids(driver: WebDriver) -> list[str]:
    """Request ids of GraphQL responses logged since the last call (reading the log empties it)."""
    ids = []
    for entry in driver.get_log("performance"):
        message = json.loads(entry["message"])["message"]
        if message.get("method") != "Network.responseReceived":
            continue
        if GQL_HOST in message["params"]["response"].get("url", ""):
            ids.append(message["params"]["requestId"])
    return ids


def integrity_check_failed(driver: WebDriver) -> bool:
    """True if any GraphQL response since the last call says Twitch's integrity check failed."""
    for request_id in _gql_response_ids(driver):
        try:
            body = driver.execute_cdp_cmd("Network.getResponseBody", {"requestId": request_id}).get("body", "")
        except WebDriverException:
            continue  # the body is no longer available
        if any(marker in body for marker in _INTEGRITY_MARKERS):
            log.info("GraphQL response %s reports a failed integrity check: %s", request_id, body[:300])
            return True
    return False
