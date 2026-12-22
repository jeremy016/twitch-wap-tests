"""integrity_check_failed(): reading Twitch's GraphQL answers from Chrome's performance log, with a fake driver."""

from __future__ import annotations

import json

import pytest
from selenium.common.exceptions import WebDriverException

from core.network_log import integrity_check_failed

pytestmark = pytest.mark.unit

GQL_URL = "https://gql.twitch.tv/gql"
BLOCKED_BODY = json.dumps([{"errors": [{"message": "failed integrity check"}], "extensions": {}}])
NORMAL_BODY = json.dumps([{"data": {"searchFor": {"channels": {"items": [{"login": "esl_sc2"}]}}}}])


def _response(request_id: str, url: str, method: str = "Network.responseReceived") -> dict:
    message = {"message": {"method": method, "params": {"requestId": request_id, "response": {"url": url}}}}
    return {"message": json.dumps(message)}


class FakeDriver:
    def __init__(self, entries: list[dict], bodies: dict[str, str | Exception]):
        self.entries = entries
        self.bodies = bodies
        self.bodies_requested: list[str] = []

    def get_log(self, kind: str) -> list[dict]:
        assert kind == "performance"
        entries, self.entries = self.entries, []  # like Chrome: reading the log empties it
        return entries

    def execute_cdp_cmd(self, cmd: str, params: dict) -> dict:
        assert cmd == "Network.getResponseBody"
        request_id = params["requestId"]
        self.bodies_requested.append(request_id)
        body = self.bodies[request_id]
        if isinstance(body, Exception):
            raise body
        return {"body": body}


def test_failed_integrity_check_in_a_graphql_response_is_detected():
    driver = FakeDriver([_response("1", GQL_URL), _response("2", GQL_URL)], {"1": NORMAL_BODY, "2": BLOCKED_BODY})
    assert integrity_check_failed(driver) is True


def test_integrity_check_failed_error_code_is_detected():
    body = json.dumps({"error": "IntegrityCheckFailed"})
    assert integrity_check_failed(FakeDriver([_response("1", GQL_URL)], {"1": body})) is True


def test_normal_graphql_responses_are_not_a_block():
    assert integrity_check_failed(FakeDriver([_response("1", GQL_URL)], {"1": NORMAL_BODY})) is False


def test_responses_from_other_hosts_are_not_read():
    driver = FakeDriver([_response("1", "https://static.twitchcdn.net/app.js")], {"1": BLOCKED_BODY})
    assert integrity_check_failed(driver) is False
    assert driver.bodies_requested == []


def test_other_network_events_are_ignored():
    driver = FakeDriver([_response("1", GQL_URL, method="Network.requestWillBeSent")], {"1": BLOCKED_BODY})
    assert integrity_check_failed(driver) is False
    assert driver.bodies_requested == []


def test_a_body_that_is_gone_is_skipped():
    driver = FakeDriver(
        [_response("1", GQL_URL), _response("2", GQL_URL)],
        {"1": WebDriverException("No resource with given identifier found"), "2": BLOCKED_BODY},
    )
    assert integrity_check_failed(driver) is True
    assert driver.bodies_requested == ["1", "2"]


def test_only_responses_since_the_last_call_count():
    driver = FakeDriver([_response("1", GQL_URL)], {"1": BLOCKED_BODY})
    assert integrity_check_failed(driver) is True
    assert integrity_check_failed(driver) is False
