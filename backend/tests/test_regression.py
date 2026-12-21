"""Regression cases for LR4. Run against v0.1.0 to reproduce the failures."""

import pytest
from fastapi.testclient import TestClient

from app.deps import get_repository, get_storage
from app.main import app
from app.models import Role
from app.repository import InMemoryRepository
from app.security import create_access_token
from app.storage import InMemoryStorage
from tests.helpers import make_epub_bytes

FILE = {"file": ("dune.epub", make_epub_bytes("Дюна", "Герберт", "978-5-17-090123-4"))}


@pytest.fixture
def api():
    repo = InMemoryRepository()
    storage = InMemoryStorage()
    admin = repo.create_user("test@example.org", "Иван", "unused", Role.ADMIN)
    token = create_access_token(admin.id, admin.role.value)
    app.dependency_overrides[get_repository] = lambda: repo
    app.dependency_overrides[get_storage] = lambda: storage
    try:
        with TestClient(app, raise_server_exceptions=False) as client:
            client.headers["Authorization"] = f"Bearer {token}"
            yield client, repo, storage
    finally:
        app.dependency_overrides.clear()


@pytest.mark.parametrize("data", [
    {"title": "   ", "author": "Лем"},
    {"title": "Книга", "author": "Лем", "year": "2101"},
    {"title": "Книга", "author": "Л" * 201},
])
def test_bad_upload(api, data):
    client, repo, storage = api
    res = client.post("/api/books/upload", files=FILE, data=data)
    assert res.status_code == 422
    assert not repo.books and not repo.history and not storage._objects


def test_partial_upload(api):
    client, _, _ = api
    res = client.post("/api/books/upload", files=FILE, data={"title": "Новое издание"})
    assert res.json()["book"]["title"] == "Новое издание"
    assert res.json()["book"]["author"] == "Герберт"


@pytest.mark.parametrize("patch", [{"title": None}, {"author": "   "}, {"genre": None}])
def test_bad_patch(api, patch):
    client, repo, _ = api
    book = client.post("/api/books/upload", files=FILE).json()["book"]
    assert client.patch("/api/books/1", json=patch).status_code == 422
    assert client.get("/api/books/1").json() == book
    assert len(repo.history) == 1


