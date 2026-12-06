import re

import allure
from playwright.sync_api import Locator, expect

from pages.base import BasePage


class SearchPage(BasePage):
    @property
    def interstellar(self) -> Locator:
        return (
            self.page.locator('a[data-test-id="next-link"][href="/film/258687/"]')
            .filter(visible=True)
            .first
        )

    @allure.step("Найти фильм по запросу {query}")
    def search(self, query: str) -> None:
        field = self.page.get_by_placeholder("Фильмы, сериалы, персоны", exact=True)
        self.ready(field)
        field.fill(query)
        expect(field).to_have_value(query)
        self.page.get_by_role("button", name="Найти", exact=True).click()
        self.page.wait_for_url(re.compile(r"/(new-search|index\.php)(/|\?)"))
        self.check_access()

    @allure.step("Проверить найденный Интерстеллар, 2014")
    def assert_interstellar_found(self) -> None:
        film = self.interstellar
        self.ready(film)
        expect(film).to_have_attribute("href", re.compile(r"/film/258687/"))
        expect(film).to_contain_text("2014")
        expect(film).to_contain_text("Интерстеллар")
        expect(film).to_contain_text("Interstellar")

    @allure.step("Открыть найденный фильм")
    def open_interstellar(self) -> None:
        self.interstellar.click()
        self.page.wait_for_url(re.compile(r"/film/258687/"))
        self.check_access()
