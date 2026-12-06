"""Offline engineering checks. These are not executions against Kinopoisk/PoiskKino."""

from collections.abc import Iterator

import pytest
import requests
from playwright.sync_api import Browser, Page, TimeoutError, sync_playwright
from playwright.sync_api import Error as PlaywrightError

from api.client import MovieClient
from config import Settings
from pages.base import BasePage, checked_ui
from pages.catalog import CatalogPage
from pages.overlays import install_overlay_handler
from pages.search import SearchPage


@pytest.fixture(scope="session")
def browser() -> Iterator[Browser]:
    with sync_playwright() as pw:
        instance = pw.chromium.launch()
        yield instance
        instance.close()


@pytest.fixture
def page(browser: Browser) -> Iterator[Page]:
    instance = browser.new_page()
    instance.set_default_timeout(1200)
    yield instance
    instance.close()


PROMO = """<div class="ReactModalPortal"><div class="ReactModal__Overlay--after-open">
<button tabindex="-1" aria-hidden="true" onclick="window.cta++">→</button>
<button data-tid="ControlButton" aria-label="Правовая информация"
 onclick="window.legal++">i</button>
<button data-tid="CloseButton" aria-label="Закрыть коммуникацию"
 onclick="this.closest('.ReactModalPortal').remove()">×</button></div></div>"""
SHELL = """<style>.ReactModal__Overlay--after-open {
position:fixed;inset:0;z-index:10;background:#ddd}
</style><script>window.cta=0;window.legal=0;window.completed=false;</script>
<button onclick="window.completed=true">Continue</button>"""


@pytest.mark.parametrize("count", [0, 1, 2, 5])
def test_close_all_known_windows_without_advancing_promotion(page: Page, count: int) -> None:
    page.set_content(SHELL + PROMO * count)
    install_overlay_handler(page)
    page.get_by_role("button", name="Continue", exact=True).click()
    assert page.evaluate("window.completed")
    assert page.evaluate("window.cta") == 0
    assert page.evaluate("window.legal") == 0
    assert page.locator(".ReactModal__Overlay--after-open").count() == 0


def test_hidden_duplicate_and_aria_hidden_close_control(page: Page) -> None:
    hidden = PROMO.replace(
        'class="ReactModalPortal"', 'class="ReactModalPortal" style="display:none"'
    )
    visible = PROMO.replace(
        'class="ReactModalPortal"', 'class="ReactModalPortal" aria-hidden="true"'
    )
    page.set_content(SHELL + hidden + visible)
    install_overlay_handler(page)
    page.get_by_role("button", name="Continue", exact=True).click()
    assert page.evaluate("window.completed")
    assert page.evaluate("window.cta") == 0
    assert page.locator(".ReactModal__Overlay--after-open:visible").count() == 0


def test_excess_windows_stop_with_failure_instead_of_infinite_loop(page: Page) -> None:
    page.set_content(SHELL + PROMO * 6)
    install_overlay_handler(page)
    with pytest.raises(TimeoutError):
        page.get_by_role("button", name="Continue", exact=True).click(timeout=7000)
    assert page.locator(".ReactModalPortal").count() == 1
    assert page.locator(".ReactModal__Overlay--after-open:visible").count() == 1
    assert not page.evaluate("window.completed")
    assert page.evaluate("window.cta") == 0


def test_popup_arriving_during_actionability_wait(page: Page) -> None:
    page.set_content(
        SHELL.replace('onclick="window.completed=true"', 'disabled onclick="window.completed=true"')
    )
    page.evaluate(
        """html => setTimeout(() => {
      document.body.insertAdjacentHTML('beforeend',html);
      document.querySelector('button').disabled=false;
    }, 40)""",
        PROMO,
    )
    install_overlay_handler(page)
    page.get_by_role("button", name="Continue", exact=True).click()
    assert page.evaluate("window.completed")
    assert page.evaluate("window.cta") == 0


def test_filter_collapsed_by_popup_close_is_restored(page: Page) -> None:
    controls = """<button role="combobox" aria-label="Years" aria-expanded="true"
      onclick="this.setAttribute('aria-expanded','true');
      document.querySelector('[role=option]').style.display='block'">Years</button>
      <button role="option" onclick="window.completed=true">2010-2019</button>"""
    popup = PROMO.replace(
        "this.closest('.ReactModalPortal').remove()",
        "document.querySelector('[role=combobox]').setAttribute("
        "'aria-expanded','false');"
        "document.querySelector('[role=option]').style.display='none';"
        "this.closest('.ReactModalPortal').remove()",
    )
    page.set_content(SHELL + controls + popup)
    install_overlay_handler(page)
    page.get_by_role("option", name="2010-2019", exact=True).click()
    assert page.evaluate("window.completed")


def test_recognized_login_window_is_closed(page: Page) -> None:
    page.set_content(
        SHELL
        + """<div class="ReactModalPortal">
      <div class="ReactModal__Overlay--after-open"><h3>Войти в профиль</h3>
      <button aria-label="close" onclick="this.closest('.ReactModalPortal').remove()">×</button>
      </div></div>"""
    )
    install_overlay_handler(page)
    page.get_by_role("button", name="Continue", exact=True).click()
    assert page.evaluate("window.completed")


def test_unknown_window_is_not_dismissed_or_force_clicked(page: Page) -> None:
    page.set_content(
        SHELL
        + """<div class="ReactModalPortal">
      <div class="ReactModal__Overlay--after-open"><button onclick="window.cta++">
      Confirm an unknown action</button></div></div>"""
    )
    install_overlay_handler(page)
    with pytest.raises(TimeoutError):
        page.get_by_role("button", name="Continue", exact=True).click(timeout=250)
    assert page.evaluate("window.cta") == 0
    assert not page.evaluate("window.completed")


def test_search_target_does_not_depend_on_whole_accessible_name(page: Page) -> None:
    page.set_content("""<a data-test-id="next-link" href="/film/1009186/">Наука Интерстеллар</a>
      <a data-test-id="next-link" href="/film/258687/" style="display:none">duplicate</a>
      <a data-test-id="next-link" href="/film/258687/">Интерстеллар • 2014 • Interstellar</a>""")
    SearchPage(page, "https://example.test").assert_interstellar_found()


def test_initial_five_ids_are_frozen_after_list_reorders(page: Page) -> None:
    rows = "".join(
        f'<div data-test-id="movie-list-item"><a data-test-id="next-link" '
        f'href="/film/{number}/">Film {number}</a></div>'
        for number in range(1, 7)
    )
    page.set_content(rows)
    catalog = CatalogPage(page, "https://example.test")
    selected = catalog.first_five()
    page.evaluate("document.body.prepend(document.body.lastElementChild)")
    assert selected == [f"/film/{number}/" for number in range(1, 6)]
    assert catalog.first_five() != selected


def test_pagination_waits_for_content_after_url_change(page: Page) -> None:
    html = """<nav aria-label="Страницы"><a href="?sort=rating&page=2" onclick="
      event.preventDefault();history.pushState({},'',this.href);
      setTimeout(() => document.querySelector('[data-test-id=next-link]').href='/film/2/',80)
      ">2</a></nav><div data-test-id="movie-list-item">
      <a data-test-id="next-link" href="/film/1/">First</a></div>"""
    page.route(
        "https://example.test/**",
        lambda route: route.fulfill(body=html, content_type="text/html; charset=utf-8"),
    )
    page.goto("https://example.test/lists/movies/genre--sci-fi/?sort=rating")
    catalog = CatalogPage(page, "https://example.test")
    catalog.page_number(2)
    assert catalog.rows.locator('a[data-test-id="next-link"]').get_attribute("href") == "/film/2/"


def test_diagnostic_error_preserves_original_failure(
    page: Page, monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken_diagnostic(self: BasePage) -> None:
        raise PlaywrightError("Browser closed during diagnostics")

    monkeypatch.setattr(BasePage, "check_access", broken_diagnostic)
    with pytest.raises(AssertionError, match="original failure"):
        with checked_ui(page, Settings(), {}):
            raise AssertionError("original failure")


def test_no_auth_case_can_run_without_environment_key(monkeypatch: pytest.MonkeyPatch) -> None:
    captured_headers = []

    def fake_get(
        url: str,
        *,
        params: dict[str, str] | None,
        headers: dict[str, str],
        timeout: tuple[int, int],
        allow_redirects: bool,
    ) -> requests.Response:
        captured_headers.append(headers)
        response = requests.Response()
        response.status_code = 401
        response._content = b'{"statusCode":401,"message":"Missing","error":"Unauthorized"}'
        response.headers["Content-Type"] = "application/json"
        return response

    with MovieClient(Settings(token="")) as client:
        monkeypatch.setattr(client.session, "get", fake_get)
        response = client.get("/v1.5/movie/258687", authorized=False)
        assert response.status_code == 401
        assert captured_headers == [{}]
        with pytest.raises(pytest.skip.Exception):
            client.get("/v1.5/movie/258687")
        assert len(captured_headers) == 1
