# Дипломная работа: Кинопоиск

7 UI-проверок kinopoisk.ru и 5 API-проверок стороннего сервиса ПоискКино.
API-тесты не проверяют внутренний backend Кинопоиска или его интеграцию с ПоискКино.
Только бесплатные функции. Нет покупок, пробных подписок и изменений пользовательских данных.

Тест-план и результаты Postman: [Yonote](https://denisnechaev.yonote.ru/doc/diplomnaya-rabota-1-shag-nu0PnaOylf).
Кейсы: [TestIT](https://team-sl10.testit.software/projects/1/tests?isolatedSection=20294bfd-a741-42ca-abe9-f50222ea5e82).

## Установка

Python 3.11+ (подготовка: Python 3.13.3). Команды выполняются из корня проекта.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m playwright install chromium
```

Проверенные установленные версии перечислены в requirements-lock.txt.
Для воспроизведения того же окружения используйте `pip install -r requirements-lock.txt`.
Активация окружения и изменение ExecutionPolicy не требуются.

## Запуск

Рекомендуемый запуск с видимым браузером и сохранением отдельного отчёта каждого прогона:

```powershell
.\.venv\Scripts\python.exe tools\run_suite.py --suite all --headed
```

Скрипт скрыто запросит бесплатный API-ключ. Возьмите его из своего локального Postman
или бота [ПоискКино](https://t.me/poiskkinodev_bot). Ключ передаётся дочернему pytest через
окружение процесса, в файл не записывается. Не вводите ключ в README, issue или git.

Команды напрямую (для API предварительно задайте POISKKINO_TOKEN в окружении):

```powershell
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m pytest -m "all" --headed
.\.venv\Scripts\python.exe -m pytest -m "ui" --headed
.\.venv\Scripts\python.exe -m pytest -m "api"
.\.venv\Scripts\python.exe -m ruff check .
```

Вместо Chromium можно использовать установленный Chrome (`--channel chrome`) или Edge
(`--channel msedge`). Это отдельные прогоны, а не утверждение о кросс-браузерном покрытии.
Firefox в этот набор автоматизации не включён; проверки в нём остаются отдельной ручной задачей.

Переменные окружения: POISKKINO_TOKEN, POISKKINO_BASE_URL (по умолчанию
https://api.poiskkino.dev; альтернативный документированный хост https://eu-api.poiskkino.dev),
KINOPOISK_BASE_URL (https://www.kinopoisk.ru). `.env` автоматически не читается.
Отсутствующий ключ даёт Skipped с причиной, а не Passed. Пять API-тестов расходуют до пяти
запросов за прогон. Не запускайте параллельно; учитывайте бесплатный суточный лимит и
запросы, уже выполненные в Postman.

## Покрытие

| Кейс | Проверка | Реализация |
|---|---|---|
| UI-01, UI-02 | Русское и оригинальное название; ID и год в выдаче | tests/test_ui.py::test_search, 2 параметра |
| UI-03 | Заголовок, год, страны, жанры, режиссёр, время, сюжет, формат рейтинга | test_movie_info |
| UI-04 | Состав участников и переход к Мэттью Макконахи | test_movie_cast |
| UI-05 | Жанр в карточках первых пяти фильмов и сброс | test_genre_and_reset |
| UI-06 | Фантастика + США + 2010–2019, возврат к выдаче | test_combined_filters |
| UI-07 | Невозрастающие рейтинги, граница двух страниц, возврат | test_sort_and_pagination |
| API-01 | Поиск, HTTP 200, JSON, ID 258687, название/год, limit | test_search_movie |
| API-02 | Карточка HTTP 200, стабильные поля | test_movie_details |
| API-03 | Каждая запись соответствует жанру/стране/2014 году | test_movie_filters |
| API-04 | Без ключа HTTP 401 и ошибка авторизации | test_missing_api_key |
| API-05 | Нечисловой ID HTTP 400 и ошибка валидации | test_invalid_movie_id |

UI-06 уточнён по живому интерфейсу 05.12.2026: выпадающий фильтр содержит 2010-2019,
но не содержит отдельного пункта 2014. Точный 2014 год проверяется через API-03.
Это исправление тестовой документации, а не заявленный дефект продукта.

## Структура и отчёты

`pages/` — Page Object; `api/client.py` — Requests-клиент; `tests/` — проверки и фикстуры;
`config.py` — конфигурация; `tools/run_suite.py` — воспроизводимый запуск с отчётами.
UI-тесты используют отдельный чистый BrowserContext, API-тесты не зависят друг от друга.
Ожидания — Playwright, без time.sleep(). Для Allure есть title, story, feature, step,
ссылки на кейсы TestIT, обезличенные сведения о запросах и снимки интерфейса.

Каждый запуск скрипта создаёт `artifacts/run-.../`: summary.json, summary.md,
pytest.log, junit.xml, allure-results. Скриншоты UI дополнительно лежат в
artifacts/screenshots. Прямой pytest пишет Allure в artifacts/allure-results.
Папка artifacts исключена из git: результаты анализируются и прикладываются отдельно.

HTML Allure строится отдельной бесплатной Allure CLI (нужна установка по
[официальной инструкции](https://allurereport.org/docs/install/)). Для Allure 2 требуется Java.
После установки замените RUN_DIR ниже на каталог фактического прогона:

```powershell
allure generate RUN_DIR\allure-results -o RUN_DIR\allure-report
allure open RUN_DIR\allure-report
```

## Ограничения и статус

CAPTCHA, HTTP 403/429 и явная сетевая блокировка останавливают соответствующую группу:
Skipped с префиксом BLOCKED. Обычная ошибка ожидания или проверки остаётся падением.
Skipped не означает успешное прохождение. Платные функции не используются.

Последний полный прогон 05.12.2026 23:59–06.12.2026 00:01 UTC+3:
8 Passed, 4 Failed; API — 5/5, UI — 3/7.
Последний отдельный UI-прогон 06.12.2026 00:14–00:15 UTC+3:
2 Passed, 5 Failed. Эти результаты относятся к прежней версии исходников.
После исправлений два последовательных UI-прогона 06.12.2026
(00:37:52–00:38:31 и 00:41:29–00:42:04 UTC+3) прошли: каждый 7 Passed,
0 Failed, 0 Errors, 0 Skipped. Исходники во время прогонов не менялись.
API в этих двух прогонах не запускались; ранее подтверждено 5/5 отдельно.

Аудит и исправления описаны в REVIEW.md, проверка — в VALIDATION.md.
Обработчик закрывает распознанные окна обычным нажатием конкретной кнопки закрытия,
последовательно, максимум пять за одно вмешательство. Неизвестные окна не нажимаются.
Неназванная кнопка рекламного окна — переход по рекламе, а не крестик;
прежняя версия обработчика определяла её неверно. Этот путь удалён.

Локальные инженерные проверки запускаются отдельно от 12 сценариев приложения:

```powershell
python -m pytest checks -q --alluredir=artifacts/offline-checks
```

Они используют локальные HTML-страницы и подменённый HTTP-ответ, не обращаются к сервисам
и не заменяют реальный UI/API-прогон. В командной среде агента внешняя сеть ограничена;
прогон сайта выполняется из обычного PowerShell Windows.
Runner сохраняет хеши исходников и отмечает их изменение во время прогона.

Postman отдельно подтвердил 5 запросов / 18 проверок. Это не результат Python-набора.
Ручные кейсы и NF-чек-лист автотестами автоматически не закрываются.

## Документация инструментов

- [Локаторы и ожидания Playwright](https://playwright.dev/python/docs/locators)
- [Маркеры pytest](https://docs.pytest.org/en/stable/example/markers.html)
- [Allure pytest](https://allurereport.org/docs/pytest-reference/)
- [ПоискКино API](https://api.poiskkino.dev/documentation)

## Ручной прогон 06.12.2026

В TestIT завершён план 69: 7 UI-кейсов и 5 API-кейсов пройдены.
Postman: 5 запросов, 18 успешных проверок. Это отдельное подтверждение от pytest.
В NF-чек-листе 3 пункта пройдены, по NF-03 зарегистрировано несоответствие
критерию фокуса кнопки «Найти» через Tab. Поиск через Enter работает.
Для 8 пунктов кросс-браузерности и производительности подтверждённых результатов нет;
в TestIT они отмечены «Пропущен». Этап закрыт по решению заказчика.
Полный отчёт и описание BUG-NF-03 находятся в документе Yonote по ссылке выше.
