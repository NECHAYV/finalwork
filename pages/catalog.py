import json
import re
from urllib.parse import parse_qs, urlparse

import allure
from playwright.sync_api import Locator, expect

from pages.base import BasePage


class CatalogPage(BasePage):
    @property
    def rows(self) -> Locator:
        return self.page.locator('[data-test-id="movie-list-item"]')

    @allure.step("Дождаться списка фильмов")
    def wait_list(self) -> None:
        self.ready(self.rows.first)

    @allure.step("Выбрать {value} в фильтре {name}")
    def select(self, name: str, value: str) -> None:
        combo = self.page.get_by_role("combobox", name=name, exact=True)
        self.ready(combo)
        combo.click()
        self.page.get_by_role("option", name=value, exact=True).click()
        routes = {
            ("Жанры", "Фантастика"): "genre--sci-fi/",
            ("Страны", "США"): "country--1/",
            ("Годы", "2010-2019"): "year--2010-2019/",
        }
        if (name, value) in routes:
            self.page.wait_for_url(lambda url: routes[name, value] in urlparse(url).path)
        elif (name, value) == ("Сортировка", "По рейтингу"):
            self.page.wait_for_url(
                lambda url: parse_qs(urlparse(url).query).get("sort") == ["rating"]
            )
        self.check_access()
        expect(combo).to_contain_text(value)
        self.wait_list()

    def assert_filters(self, *, year: bool = False) -> None:
        expect(self.page.get_by_role("combobox", name="Жанры", exact=True)).to_contain_text(
            "Фантастика"
        )
        expect(self.page.get_by_role("combobox", name="Страны", exact=True)).to_contain_text("США")
        if year:
            expect(self.page.get_by_role("combobox", name="Годы", exact=True)).to_contain_text(
                "2010-2019"
            )

    @allure.step("Открыть фильм с позиции {index}")
    def open_movie(self, index: int = 0) -> None:
        link = self.rows.nth(index).locator('a[data-test-id="next-link"]')
        href = link.get_attribute("href")
        assert href and re.fullmatch(r"/film/\d+/", href), f"Unexpected film link: {href}"
        link.click()
        self.page.wait_for_url(re.compile(re.escape(href)))
        self.check_access()

    @allure.step("Зафиксировать первые пять фильмов выбранного списка")
    def first_five(self) -> list[str]:
        expect(self.rows.nth(4)).to_be_visible()
        hrefs = self.rows.locator('a[data-test-id="next-link"]').evaluate_all(
            "links => links.slice(0,5).map(link => link.getAttribute('href'))"
        )
        assert len(hrefs) == 5 and all(re.fullmatch(r"/film/\d+/", href) for href in hrefs)
        allure.attach(json.dumps(hrefs), "Selected five films", allure.attachment_type.JSON)
        return hrefs

    @allure.step("Открыть ранее зафиксированный фильм {href}")
    def open_selected_movie(self, href: str) -> None:
        assert re.fullmatch(r"/film/\d+/", href), f"Unexpected film path: {href}"
        self.rows.locator(f'a[data-test-id="next-link"][href="{href}"]').click()
        self.page.wait_for_url(re.compile(re.escape(href)))
        self.check_access()

    @allure.step("Сбросить жанр")
    def reset_genre(self) -> None:
        self.page.get_by_role("link", name="Сбросить фильтр", exact=True).click()
        expect(self.page.get_by_role("combobox", name="Жанры", exact=True)).to_contain_text(
            "Все жанры"
        )
        self.wait_list()

    @allure.step("Прочитать и проверить порядок числовых рейтингов")
    def ratings(self) -> list[float]:
        self.wait_list()
        snapshot = self.rows.evaluate_all(
            "rows => rows.map(row => ({text: row.innerText, "
            "href: row.querySelector('a[data-test-id=\"next-link\"]').getAttribute('href')}))"
        )
        ratings = []
        ids = [row["href"] for row in snapshot]
        for row in snapshot:
            text = row["text"]
            match = re.search(r"Рейтинг Кинопоиска (\d+(?:[.,]\d+)?)", text)
            if match:
                value = float(match.group(1).replace(",", "."))
                assert 0 <= value <= 10
                ratings.append(value)
        allure.attach(
            json.dumps({"url": self.page.url, "ids": ids, "ratings": ratings}),
            "Catalog ratings and IDs",
            allure.attachment_type.JSON,
        )
        assert len(ratings) >= 2, "At least two numeric ratings are needed to check ordering"
        assert ratings == sorted(ratings, reverse=True), f"Ratings are not descending: {ratings}"
        return ratings

    @allure.step("Перейти на страницу {number}")
    def page_number(self, number: int) -> None:
        old_ids = self.rows.locator('a[data-test-id="next-link"]').evaluate_all(
            "links => links.map(link => link.getAttribute('href'))"
        )
        self.page.get_by_role("navigation", name="Страницы", exact=True).get_by_role(
            "link", name=str(number), exact=True
        ).click()
        self.page.wait_for_url(
            lambda url: parse_qs(urlparse(url).query).get("page", ["1"]) == [str(number)]
        )
        self.check_access()
        self.wait_list()
        self.page.wait_for_function(
            "before => JSON.stringify(Array.from(document.querySelectorAll("
            '\'[data-test-id="movie-list-item"] a[data-test-id="next-link"]\''
            ")).map(link => link.getAttribute('href'))) !== JSON.stringify(before)",
            arg=old_ids,
        )
        query = parse_qs(urlparse(self.page.url).query)
        assert query.get("sort") == ["rating"]
        assert "/genre--sci-fi/" in self.page.url
