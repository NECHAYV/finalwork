"""Common browser actions and explicit detection of external access restrictions."""

import re
from collections.abc import Iterator
from contextlib import contextmanager

import allure
import pytest
from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import Locator, Page, expect

from config import Settings


class UiBlocked(RuntimeError):
    """The product scenario cannot be tested because the site restricted access."""


class BasePage:
    def __init__(self, page: Page, base_url: str) -> None:
        self.page = page
        self.base_url = base_url

    def check_access(self) -> None:
        text = self.page.locator("body").inner_text(timeout=5000)
        title = self.page.title()
        if "showcaptcha" in self.page.url.lower() or re.search(
            r"captcha|access denied|доступ ограничен|подтвердите, что|вы не робот|ой!",
            title + "\n" + text[:4000],
            re.IGNORECASE,
        ):
            raise UiBlocked("BLOCKED: CAPTCHA/access restriction; no bypass performed")

    @allure.step("Открыть страницу {path}")
    def open(self, path: str) -> None:
        response = self.page.goto(f"{self.base_url}{path}", wait_until="domcontentloaded")
        self.check_access()
        if response is not None and response.status in {403, 429}:
            raise UiBlocked(f"BLOCKED: UI returned HTTP {response.status}")

    def ready(self, locator: Locator) -> None:
        self.check_access()
        expect(locator).to_be_visible()

    @allure.step("Вернуться к выдаче кнопкой Назад")
    def back(self) -> None:
        self.page.go_back(wait_until="domcontentloaded")
        self.check_access()


@contextmanager
def checked_ui(page: Page, settings: Settings, state: dict[str, str]) -> Iterator[None]:
    """A blocked suite stops sending requests; failed assertions remain failures."""
    if state.get("blocked"):
        pytest.skip(state["blocked"])
    try:
        yield
    except UiBlocked as error:
        state["blocked"] = str(error)
        pytest.skip(str(error))
    except Exception as error:
        if any(
            code in str(error)
            for code in (
                "ERR_NAME_NOT_RESOLVED",
                "ERR_PROXY_CONNECTION_FAILED",
                "ERR_INTERNET_DISCONNECTED",
                "ERR_NETWORK_ACCESS_DENIED",
            )
        ):
            state["blocked"] = "BLOCKED: browser network unavailable; no scenario result"
            pytest.skip(state["blocked"])
        try:
            BasePage(page, settings.ui_url).check_access()
        except UiBlocked as error:
            state["blocked"] = str(error)
            pytest.skip(str(error))
        except PlaywrightError:
            # A diagnostic failure must not replace the original assertion/timeout.
            pass
        raise
