import re

import allure
from playwright.sync_api import Locator, expect

from pages.base import BasePage


class MoviePage(BasePage):
    @allure.step("Проверить заголовок Интерстеллар (2014)")
    def assert_interstellar_title(self) -> None:
        heading = self.page.get_by_role("heading", level=1)
        self.ready(heading)
        expect(heading).to_have_text("Интерстеллар (2014)")

    def detail(self, label: str) -> Locator:
        # DOM row anchored by the visible field label; no dependency on generated CSS hashes.
        return (
            self.page.get_by_role("main")
            .get_by_text(label, exact=True)
            .filter(visible=True)
            .first.locator("..")
        )

    @allure.step("Проверить основные сведения о фильме")
    def assert_details(self) -> None:
        self.assert_interstellar_title()
        expect(self.detail("Год производства")).to_contain_text("2014")
        for country in ("США", "Великобритания", "Канада"):
            expect(self.detail("Страна")).to_contain_text(country)
        for genre in ("фантастика", "драма", "приключения"):
            expect(self.detail("Жанр")).to_contain_text(genre)
        expect(self.detail("Режиссер")).to_contain_text("Кристофер Нолан")
        expect(self.detail("Время")).to_contain_text("2 ч 49 мин")
        synopsis = self.page.get_by_role("paragraph").filter(has_text="Когда засуха")
        expect(synopsis).to_be_visible()
        assert len(synopsis.inner_text()) > 40, "Synopsis must not be empty"
        rating = self.page.get_by_role("link", name=re.compile(r"^Рейтинг Кинопоиска \d"))
        expect(rating).to_be_visible()
        text = rating.inner_text()
        match = re.search(r"\d+(?:[.,]\d+)?", text)
        assert match is not None, f"Rating has no number: {text}"
        assert 0 <= float(match.group().replace(",", ".")) <= 10
        expect(
            self.page.get_by_role(
                "button", name=re.compile(r"оцен(?:ок|ки|ка)\.\s*Перейти к рейтингу")
            )
        ).to_be_visible()

    @allure.step("Проверить жанр {genre} в карточке")
    def assert_genre(self, genre: str) -> None:
        self.ready(self.page.get_by_role("heading", level=1))
        expect(self.detail("Жанр")).to_contain_text(genre)

    @allure.step("Открыть актёров и карточку Мэттью Макконахи")
    def open_cast_and_actor(self) -> None:
        self.page.get_by_role("link", name="В главных ролях", exact=True).click()
        self.page.wait_for_url(re.compile(r"/film/258687/cast/"))
        self.check_access()
        actor = self.page.get_by_role("link", name="Мэттью Макконахи", exact=True).first
        self.ready(actor)
        expect(actor).to_have_attribute("href", re.compile(r"/name/797/"))
        actor.click()
        self.page.wait_for_url(re.compile(r"/name/797/"))
        self.check_access()
        expect(self.page.get_by_role("heading", level=1)).to_contain_text("Мэттью Макконахи")
