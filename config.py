"""Configuration without embedded credentials or implicit dotenv loading."""

import os
from dataclasses import dataclass, field
from urllib.parse import urlparse


@dataclass(frozen=True)
class Settings:
    api_url: str = field(
        default_factory=lambda: os.getenv("POISKKINO_BASE_URL", "https://api.poiskkino.dev").rstrip(
            "/"
        )
    )
    ui_url: str = field(
        default_factory=lambda: os.getenv("KINOPOISK_BASE_URL", "https://www.kinopoisk.ru").rstrip(
            "/"
        )
    )
    token: str = field(default_factory=lambda: os.getenv("POISKKINO_TOKEN", ""), repr=False)

    def __post_init__(self) -> None:
        """Prevent accidental transmission of the API key to an unrelated host."""
        api = urlparse(self.api_url)
        if (
            api.scheme != "https"
            or api.netloc not in {"api.poiskkino.dev", "eu-api.poiskkino.dev"}
            or api.path
            or api.query
            or api.fragment
        ):
            raise ValueError("POISKKINO_BASE_URL must be an official HTTPS PoiskKino API host")
        ui = urlparse(self.ui_url)
        if (
            ui.scheme != "https"
            or ui.netloc != "www.kinopoisk.ru"
            or ui.path
            or ui.query
            or ui.fragment
        ):
            raise ValueError("KINOPOISK_BASE_URL must be https://www.kinopoisk.ru")
