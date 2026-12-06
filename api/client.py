"""Read-only Requests client. No automatic retries or load generation."""

import json
from types import TracebackType
from typing import Self

import allure
import pytest
import requests

from config import Settings


class MovieClient:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.session = requests.Session()
        self.session.headers.update({"Accept": "application/json"})
        self.blocked_reason: str | None = None

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        self.session.close()

    def get(
        self, path: str, *, params: dict[str, str] | None = None, authorized: bool = True
    ) -> requests.Response:
        if self.blocked_reason:
            pytest.skip(self.blocked_reason)
        if authorized and not self.settings.token:
            pytest.skip("BLOCKED: POISKKINO_TOKEN is missing; authorized request was not sent")
        if not path.startswith("/v1.5/movie") or "?" in path or "://" in path:
            raise ValueError("Only movie resource paths are supported")
        headers = {"X-API-KEY": self.settings.token} if authorized else {}
        with allure.step(f"GET {path}"):
            # Only non-secret request metadata is attached. Request headers are never exported.
            allure.attach(
                json.dumps(
                    {"path": path, "params": params, "authorized": authorized}, ensure_ascii=False
                ),
                "Request (without credentials)",
                allure.attachment_type.JSON,
            )
            try:
                response = self.session.get(
                    f"{self.settings.api_url}{path}",
                    params=params,
                    headers=headers,
                    timeout=(10, 30),
                    allow_redirects=False,
                )
            except (requests.ConnectionError, requests.Timeout) as error:
                self.blocked_reason = (
                    f"BLOCKED: API network connection unavailable ({type(error).__name__}); "
                    "no HTTP response. Other API tests stopped."
                )
                allure.attach(
                    self.blocked_reason, "Network restriction", allure.attachment_type.TEXT
                )
                pytest.skip(self.blocked_reason)
            safe_body = (
                response.text.replace(self.settings.token, "[REDACTED]")
                if self.settings.token
                else response.text
            )
            allure.attach(
                json.dumps(
                    {
                        "status": response.status_code,
                        "elapsed_ms": round(response.elapsed.total_seconds() * 1000, 1),
                        "body": safe_body[:100_000],
                    },
                    ensure_ascii=False,
                ),
                "Response",
                allure.attachment_type.JSON,
            )
            if response.status_code in {403, 429}:
                self.blocked_reason = (
                    f"BLOCKED: API returned HTTP {response.status_code}; "
                    "quota/access restriction. No retries, purchase or bypass."
                )
                pytest.skip(self.blocked_reason)
            return response
