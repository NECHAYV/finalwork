"""Dismiss known obstructions without clicking promotional actions or guessing controls."""

import json

import allure
from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import Locator, Page


def install_overlay_handler(page: Page) -> None:
    # Captured production DOM: the unnamed arrow is not the X. CSS also locates
    # the visible close control when its ancestor is hidden from the accessibility tree.
    promo_close = page.locator(
        '.ReactModalPortal button[data-tid="CloseButton"][aria-label="Закрыть коммуникацию"]'
    ).filter(visible=True)
    login = page.locator(".ReactModalPortal").filter(
        has=page.get_by_role("heading", name="Войти в профиль", exact=True, include_hidden=True)
    )
    login_close = login.get_by_role("button", name="close", exact=True, include_hidden=True).filter(
        visible=True
    )
    known_close = promo_close.or_(login_close)
    exhausted = False

    def close_windows() -> None:
        nonlocal exhausted
        if exhausted:
            return
        with allure.step("Проверить и закрыть распознанные мешающие окна"):
            expanded = page.locator('[role="combobox"][aria-expanded="true"][aria-label]')
            label = expanded.first.get_attribute("aria-label") if expanded.count() == 1 else None
            combo = page.get_by_role("combobox", name=label, exact=True) if label else None
            for attempt in range(5):
                if not known_close.count():
                    break
                target = known_close.last
                # Pin this button instance; a dynamic .last may resolve to another modal
                # once this one disappears.
                button = target.element_handle()
                if button is None:
                    continue
                allure.attach(
                    json.dumps(
                        {
                            "attempt": attempt + 1,
                            "label": target.get_attribute("aria-label"),
                            "tid": target.get_attribute("data-tid"),
                        },
                        ensure_ascii=False,
                    ),
                    "Dismissed modal",
                    allure.attachment_type.JSON,
                )
                target.click()
                button.wait_for_element_state("hidden", timeout=5000)
            if known_close.count():
                exhausted = True
                allure.attach(
                    "Five close attempts exhausted; action remains blocked.",
                    "Modal dismissal limit",
                    allure.attachment_type.TEXT,
                )
                return
            if combo is not None and combo.is_visible():
                if combo.get_attribute("aria-expanded") == "false":
                    combo.click()

    def dismiss(_: Locator) -> None:
        try:
            close_windows()
        except PlaywrightError as error:
            # Do not leak an asynchronous listener exception into the next assertion or
            # fixture teardown. Playwright's handler wait keeps the original action blocked
            # and lets it time out normally if the obstruction remains visible.
            allure.attach(str(error), "Modal dismissal error", allure.attachment_type.TEXT)

    page.add_locator_handler(known_close.last, dismiss)
