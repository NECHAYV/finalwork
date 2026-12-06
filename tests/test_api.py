from typing import Any

import allure
import pytest
import requests

from api.client import MovieClient

pytestmark = [pytest.mark.api, pytest.mark.all, allure.feature("ПоискКино API")]


def json_response(response: requests.Response, status: int) -> dict[str, Any]:
    with allure.step(f"Проверить HTTP {status} и JSON"):
        assert response.status_code == status, f"Expected {status}, got {response.status_code}"
        assert "application/json" in response.headers.get("Content-Type", "").lower()
        data = response.json()
        assert isinstance(data, dict)
        return data


@allure.title("API-01. Поиск Интерстеллара по названию")
@allure.story("Поиск фильма")
@allure.testcase("https://team-sl10.testit.software/projects/1/tests/63", "TestIT 63")
def test_search_movie(api: MovieClient) -> None:
    response = api.get(
        "/v1.5/movie/search", params={"page": "1", "limit": "5", "query": "Интерстеллар"}
    )
    data = json_response(response, 200)
    with allure.step("Проверить фильм и ограничение длины выдачи"):
        docs = data["docs"]
        assert isinstance(docs, list) and 0 < len(docs) <= 5
        assert any(
            movie.get("id") == 258687
            and movie.get("name") == "Интерстеллар"
            and movie.get("year") == 2014
            for movie in docs
        )


@allure.title("API-02. Карточка фильма по ID")
@allure.story("Карточка фильма")
@allure.testcase("https://team-sl10.testit.software/projects/1/tests/64", "TestIT 64")
def test_movie_details(api: MovieClient) -> None:
    data = json_response(api.get("/v1.5/movie/258687"), 200)
    with allure.step("Проверить стабильные сведения о фильме"):
        assert data["id"] == 258687
        assert data["name"] == "Интерстеллар"
        assert data["year"] == 2014
        assert data["movieLength"] == 169
        assert "фантастика" in [genre["name"] for genre in data["genres"]]
        assert "США" in [country["name"] for country in data["countries"]]


@allure.title("API-03. Фильтрация по жанру, стране и году")
@allure.story("Список фильмов")
@allure.testcase("https://team-sl10.testit.software/projects/1/tests/65", "TestIT 65")
def test_movie_filters(api: MovieClient) -> None:
    data = json_response(
        api.get(
            "/v1.5/movie",
            params={
                "genres.name": "фантастика",
                "countries.name": "США",
                "year": "2014",
                "limit": "5",
            },
        ),
        200,
    )
    with allure.step("Проверить каждую запись выдачи"):
        docs = data["docs"]
        assert isinstance(docs, list) and 0 < len(docs) <= 5
        for movie in docs:
            assert movie["year"] == 2014
            assert "фантастика" in [genre["name"] for genre in movie["genres"]]
            assert "США" in [country["name"] for country in movie["countries"]]


@allure.title("API-04. Отказ без API-ключа")
@allure.story("Негативные проверки")
@allure.testcase("https://team-sl10.testit.software/projects/1/tests/66", "TestIT 66")
def test_missing_api_key(api: MovieClient) -> None:
    data = json_response(api.get("/v1.5/movie/258687", authorized=False), 401)
    with allure.step("Проверить ошибку авторизации вместо карточки"):
        assert data["statusCode"] == 401
        assert data["error"] == "Unauthorized"
        assert data["message"]
        assert "id" not in data


@allure.title("API-05. Нечисловой ID фильма")
@allure.story("Негативные проверки")
@allure.testcase("https://team-sl10.testit.software/projects/1/tests/67", "TestIT 67")
def test_invalid_movie_id(api: MovieClient) -> None:
    data = json_response(api.get("/v1.5/movie/abc"), 400)
    with allure.step("Проверить ошибку валидации вместо карточки"):
        assert data["statusCode"] == 400
        assert data["message"]
        assert "id" not in data
