import json
import os
import platform
import re
from collections.abc import Iterator
from pathlib import Path

import allure
import pytest
from playwright.sync_api import Browser, Page, sync_playwright
from playwright.sync_api import Error as PlaywrightError

from api.client import MovieClient
from config import Settings
from pages.overlays import install_overlay_handler


def pytest_addoption(parser: pytest.Parser) -> None:
    parser.addoption("--headed", action="store_true", help="Show the test browser")
    parser.addoption("--channel", default=None, help="Installed Chrome/Edge: chrome or msedge")


@pytest.fixture(scope="session")
def settings() -> Settings:
    return Settings()


@pytest.fixture(scope="session")
def api(settings: Settings) -> Iterator[MovieClient]:
    with MovieClient(settings) as client:
        yield client


@pytest.fixture(scope="session")
def browser(request: pytest.FixtureRequest) -> Iterator[Browser]:
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(
            headless=not request.config.getoption("--headed"),
            channel=request.config.getoption("--channel"),
        )
        yield browser
        browser.close()


@pytest.fixture(scope="session")
def ui_state() -> dict[str, str]:
    return {}


@pytest.fixture
def page(browser: Browser, request: pytest.FixtureRequest) -> Iterator[Page]:
    context = browser.new_context(viewport={"width": 1440, "height": 1000}, locale="ru-RU")
    context.set_default_timeout(15_000)
    context.set_default_navigation_timeout(35_000)
    page = context.new_page()

    install_overlay_handler(page)
    allure.attach(
        json.dumps(
            {
                "os": platform.platform(),
                "browser": browser.version,
                "viewport": "1440x1000",
                "locale": "ru-RU",
            }
        ),
        "Environment",
        allure.attachment_type.JSON,
    )
    yield page
    # Screenshots are evidence only; no session cookies/storage or secrets are exported.
    name = re.sub(r"[^a-zA-Z0-9_-]", "_", request.node.name)
    destination = (
        Path(os.getenv("DIPLOMA_ARTIFACTS_DIR", "artifacts")) / "screenshots" / f"{name}.png"
    )
    destination.parent.mkdir(parents=True, exist_ok=True)
    if not page.is_closed():
        try:
            image = page.screenshot(path=str(destination), full_page=False, timeout=5000)
            allure.attach(image, "UI at end of test", allure.attachment_type.PNG)
            allure.attach(page.url, "Final URL", allure.attachment_type.TEXT)
            controls = page.locator(".ReactModalPortal").locator("button, [role='button']")
            diagnostics = controls.evaluate_all(
                "elements => elements.map(e => ({label: e.getAttribute('aria-label'), "
                "tid: e.getAttribute('data-tid'), html: e.outerHTML.slice(0,2000)}))"
            )
            allure.attach(
                json.dumps(diagnostics, ensure_ascii=False),
                "Remaining modal controls",
                allure.attachment_type.JSON,
            )
        except PlaywrightError as error:
            allure.attach(str(error), "Screenshot unavailable", allure.attachment_type.TEXT)
        finally:
            try:
                context.close()
            except PlaywrightError as error:
                allure.attach(
                    str(error), "Context cleanup unavailable", allure.attachment_type.TEXT
                )
