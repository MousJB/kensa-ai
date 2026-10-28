from __future__ import annotations

import os

import pytest
from fastapi.testclient import TestClient

from kensa.api.main import create_app
from kensa.config import Settings
from kensa.data.builtin import builtin_datasets
from kensa.data.schema import Dataset
from kensa.storage.db import Database


@pytest.fixture(scope="session")
def demo() -> Dataset:
    return builtin_datasets()["demo-ja-v1"]


@pytest.fixture
def settings(tmp_path) -> Settings:
    return Settings(environment="test", database_url=f"sqlite:///{tmp_path}/kensa-test.db")


@pytest.fixture
def db(settings) -> Database:
    d = Database(settings.database_url)
    d.create_all()
    return d


@pytest.fixture
def client(settings):
    app = create_app(settings)
    with TestClient(app) as c:
        yield c


@pytest.fixture
def pg_url() -> str:
    url = os.environ.get("KENSA_TEST_POSTGRES_URL")
    if not url:
        pytest.skip("KENSA_TEST_POSTGRES_URL not set")
    return url
