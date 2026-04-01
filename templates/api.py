"""
<Service> API client.

Wraps the <Service> REST API.
Auth: <describe auth mechanism>
Rate limit: <describe rate limits>
API docs: <url>

Usage:
    from openkiln.skills.<name>.api import get_client
    client = get_client()
    data = client.list_things()
"""
from __future__ import annotations

import os
import time
from typing import Any

import httpx

from openkiln import config

BASE_URL = "https://api.example.com/v1"
REQUEST_TIMEOUT = 30.0
MAX_RETRIES = 3
MIN_REQUEST_INTERVAL = 0.2  # seconds between requests (adjust for API limits)


# ── Error Handling ───────────────────────────────────────────


class <Service>Error(Exception):
    """Base error for <Service> API failures."""

    def __init__(self, message: str, status_code: int | None = None) -> None:
        self.status_code = status_code
        super().__init__(message)


def _parse_error(body: str) -> str:
    """Extract a human-readable message from an API error response."""
    try:
        import json
        parsed = json.loads(body)
        return parsed.get("message") or parsed.get("error") or body[:200]
    except Exception:
        return body[:200]


# ── Client ───────────────────────────────────────────────────


class <Service>Client:
    """
    <Service> API client.
    All methods return parsed JSON (dict or list).
    Raises <Service>Error on API failures.
    """

    def __init__(self, api_key: str, base_url: str = BASE_URL) -> None:
        self._api_key = api_key
        self._base_url = base_url
        self._last_request_at: float = 0.0

    # ── HTTP layer ───────────────────────────────────────

    def _throttle(self) -> None:
        elapsed = time.monotonic() - self._last_request_at
        if elapsed < MIN_REQUEST_INTERVAL:
            time.sleep(MIN_REQUEST_INTERVAL - elapsed)

    def _request(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        json: Any | None = None,
    ) -> Any:
        url = f"{self._base_url}{path}"

        # --- AUTH ---
        # Adjust for your API's auth mechanism:
        # Query param:  query = {"api_key": self._api_key}
        # Header:       headers = {"Authorization": f"Bearer {self._api_key}"}
        query: dict[str, Any] = {"api_key": self._api_key}
        if params:
            query.update(params)

        last_error: Exception | None = None

        for attempt in range(MAX_RETRIES + 1):
            self._throttle()
            try:
                response = httpx.request(
                    method, url, params=query, json=json,
                    timeout=REQUEST_TIMEOUT,
                )
                self._last_request_at = time.monotonic()

                if response.status_code == 429:
                    if attempt < MAX_RETRIES:
                        time.sleep(2.0 * (attempt + 1))
                        continue
                    raise <Service>Error("Rate limited", 429)

                if response.status_code >= 500:
                    if attempt < MAX_RETRIES:
                        time.sleep(1.0 * (attempt + 1))
                        continue
                    raise <Service>Error(
                        f"Server error: {_parse_error(response.text)}",
                        response.status_code,
                    )

                if response.status_code >= 400:
                    raise <Service>Error(
                        _parse_error(response.text),
                        response.status_code,
                    )

                if not response.text:
                    return None
                return response.json()

            except httpx.TimeoutException:
                last_error = <Service>Error("Request timed out")
                if attempt < MAX_RETRIES:
                    continue
            except httpx.RequestError as e:
                last_error = <Service>Error(f"Network error: {e}")
                if attempt < MAX_RETRIES:
                    continue

        raise last_error or <Service>Error("Request failed after retries")

    def _get(self, path: str, **params: Any) -> Any:
        clean = {k: v for k, v in params.items() if v is not None}
        return self._request("GET", path, params=clean)

    def _post(self, path: str, body: Any = None, **params: Any) -> Any:
        clean = {k: v for k, v in params.items() if v is not None}
        return self._request("POST", path, params=clean, json=body)

    def _delete(self, path: str, **params: Any) -> Any:
        clean = {k: v for k, v in params.items() if v is not None}
        return self._request("DELETE", path, params=clean)

    # ── API Methods ──────────────────────────────────────
    # Add one method per API endpoint.
    # Every method here MUST have a corresponding CLI command.
    # Do not add methods you won't expose.

    # def list_things(self) -> list[dict]:
    #     return self._get("/things/")

    # def get_thing(self, thing_id: int) -> dict:
    #     return self._get(f"/things/{thing_id}")


# ── Factory ─────────────────────────────────────────────────


def _resolve_api_key() -> str:
    """Resolve API key from environment or config."""
    key = os.environ.get("<NAME>_API_KEY")
    if key:
        return key

    cfg = config.get()
    key = cfg.skill_config("<name>").get("api_key", "")
    if key:
        return key

    raise <Service>Error(
        "No <Service> API key configured.\n"
        "Set <NAME>_API_KEY or add it to ~/.openkiln/config.toml:\n"
        "  [skills.<name>]\n"
        '  api_key = "your-key-here"'
    )


def get_client() -> <Service>Client:
    """Returns a client using the configured API key."""
    return <Service>Client(_resolve_api_key())
