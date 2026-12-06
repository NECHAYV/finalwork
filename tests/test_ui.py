import re

import allure
import pytest
from playwright.sync_api import Page, expect

from config import Settings
from pages.base import checked_ui
from pages.catalog import CatalogPage
from pages.movie import MoviePage
from pages.search import SearchPage

pytestmark = [pytest.mark.ui, pytest.mark.all, allure.feature("Кинопоиск UI")]


@pytest.mark.parametrize(
    "query,case",
    [("Интерстеллар", "UI-01"), ("Interstellar", "UI-02")],
    ids=["UI-01-russian", "UI-02-original"],
)
@allure.title("{case}. Поиск по запросу {query}")
@allure.story("Поиск фильма")
def test_search(
    page: Page, settings: Settings, ui_state: dict[str, str], query: str, case: str
) -> None:
    allure.dynamic.testcase(
        f"https://team-sl10.testit.software/projects/1/tests/{56 if case == 'UI-01' else 57}",
        case,
    )
    with checked_ui(page, settings, ui_state):
        search = SearchPage(page, settings.ui_url)
        search.open("/")
        search.search(query)
        search.assert_interstellar_found()
        if case == "UI-01":
            search.open_interstellar()
            MoviePage(page, settings.ui_url).assert_interstellar_title()


@allure.title("UI-03. Основная информация о фильме")
@allure.story("Карточка фильма")
@allure.testcase("https://team-sl10.testit.software/projects/1/tests/58", "TestIT 58")
def test_movie_info(page: Page, settings: Settings, ui_state: dict[str, str]) -> None:
    with checked_ui(page, settings, ui_state):
        movie = MoviePage(page, settings.ui_url)
        movie.open("/film/258687/")
        movie.assert_details()


@allure.title("UI-04. Участники фильма и карточка актёра")
@allure.story("Карточка фильма")
@allure.testcase("https://team-sl10.testit.software/projects/1/tests/59", "TestIT 59")
def test_movie_cast(page: Page, settings: Settings, ui_state: dict[str, str]) -> None:
    with checked_ui(page, settings, ui_state):
        movie = MoviePage(page, settings.ui_url)
        movie.open("/film/258687/")
        movie.assert_interstellar_title()
        movie.open_cast_and_actor()


@allure.title("UI-05. Жанр у первых пяти фильмов и сброс фильтра")
@allure.story("Список фильмов")
@allure.testcase("https://team-sl10.testit.software/projects/1/tests/60", "TestIT 60")
def test_genre_and_reset(page: Page, settings: Settings, ui_state: dict[str, str]) -> None:
    with checked_ui(page, settings, ui_state):
        catalog = CatalogPage(page, settings.ui_url)
        catalog.open("/lists/movies/?b=films")
        catalog.select("Жанры", "Фантастика")
        for href in catalog.first_five():
            catalog.open_selected_movie(href)
            MoviePage(page, settings.ui_url).assert_genre("фантастика")
            catalog.back()
            catalog.wait_list()
        catalog.reset_genre()


@allure.title("UI-06. Жанр + страна + диапазон годов, возврат к выдаче")
@allure.story("Список фильмов")
@allure.testcase("https://team-sl10.testit.software/projects/1/tests/61", "TestIT 61")
def test_combined_filters(page: Page, settings: Settings, ui_state: dict[str, str]) -> None:
    with checked_ui(page, settings, ui_state):
        catalog = CatalogPage(page, settings.ui_url)
        catalog.open("/lists/movies/?b=films")
        catalog.select("Жанры", "Фантастика")
        catalog.select("Страны", "США")
        catalog.select("Годы", "2010-2019")
        catalog.assert_filters(year=True)
        catalog.open_movie()
        movie = MoviePage(page, settings.ui_url)
        movie.assert_genre("фантастика")
        with allure.step("Проверить страну и год в открытой карточке"):
            expect(movie.detail("Страна")).to_contain_text("США")
            text = movie.detail("Год производства").inner_text()
            year = re.search(r"\b(20\d{2})\b", text)
            assert year and 2010 <= int(year.group()) <= 2019, f"Unexpected year: {text}"
        catalog.back()
        catalog.wait_list()
        catalog.assert_filters(year=True)


@allure.title("UI-07. Сортировка по рейтингу и пагинация")
@allure.story("Список фильмов")
@allure.testcase("https://team-sl10.testit.software/projects/1/tests/62", "TestIT 62")
def test_sort_and_pagination(page: Page, settings: Settings, ui_state: dict[str, str]) -> None:
    with checked_ui(page, settings, ui_state):
        catalog = CatalogPage(page, settings.ui_url)
        catalog.open("/lists/movies/genre--sci-fi/?b=films")
        catalog.select("Сортировка", "По рейтингу")
        first = catalog.ratings()
        catalog.page_number(2)
        second = catalog.ratings()
        with allure.step("Проверить границу рейтингов двух страниц"):
            assert second[0] <= first[-1], "Ratings increased across the page boundary"
        catalog.page_number(1)
        expect(page.get_by_role("combobox", name="Сортировка", exact=True)).to_contain_text(
            "По рейтингу"
        )
