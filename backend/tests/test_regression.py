"""Regression cases for LR4. Run against v0.1.0 to reproduce the failures."""

import pytest
from fastapi.testclient import TestClient

from app.deps import get_repository, get_storage
from app.main import app
from app.models import Role
from app.repository import InMemoryRepository
from app.security import create_access_token
from app.storage import InMemoryStorage, LocalDiskStorage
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


@pytest.mark.parametrize("query", ["978-5-17-090123-4", "978 5 17 090123 4"])
def test_isbn_search(api, query):
    client, _, _ = api
    client.post("/api/books/upload", files=FILE)
    assert [b["title"] for b in client.get("/api/books", params={"q": query}).json()] == ["Дюна"]


@pytest.mark.parametrize("email,name", [("no.domain", "Анна"), ("a@example.org", "   ")])
def test_invalid_registration(api, email, name):
    client, repo, _ = api
    data = {"email": email, "full_name": name, "password": "password123"}
    assert client.post("/api/auth/register", json=data).status_code == 422
    assert len(repo.users) == 1


def test_trimmed_login(api):
    client, _, _ = api
    data = {"email": "anna@example.org", "password": " password123 "}
    assert client.post("/api/auth/register", json={**data, "full_name": "Анна"}).status_code == 201
    data["email"] = " Anna@Example.org "
    assert client.post("/api/auth/login", json=data).status_code == 200
    assert client.post("/api/auth/register", json={**data, "full_name": "Анна"}).status_code == 409


def test_missing_file(api):
    client, repo, storage = api
    client.post("/api/books/upload", files=FILE)
    storage.delete_object(repo.get_book(1).file_key)
    assert client.get("/api/books/1/download").status_code == 503


def test_local_retry(api, tmp_path, monkeypatch):
    client, repo, _ = api
    disk = LocalDiskStorage(str(tmp_path))
    app.dependency_overrides[get_storage] = lambda: disk
    client.post("/api/books/upload", files=FILE)
    key = repo.get_book(1).file_key
    with monkeypatch.context() as m:
        m.setattr("os.remove", lambda path: (_ for _ in ()).throw(PermissionError()))
        response = client.delete("/api/books/1")
        assert response.status_code == 200
        assert response.json()["file_removed_from_storage"] is False
        assert repo.book_files[key].pending_delete
    assert client.post("/api/admin/retry-deletions").json()["deleted_files"] == 1
    assert not disk.exists(key) and not repo.book_files


def test_admin_keeps_access(api):
    client, _, _ = api
    assert client.patch("/api/admin/users/1/role", json={"role": "user"}).status_code == 400
    assert client.get("/api/admin/users").status_code == 200


def test_storage_cleanup_on_failed_insert(api, monkeypatch):
    client, repo, storage = api

    def fail_insert(*args):
        raise RuntimeError("insert failed")

    monkeypatch.setattr(repo, "create_book", fail_insert)
    assert client.post("/api/books/upload", files=FILE).status_code == 500
    assert not storage._objects


def test_clear_optional_fields(api):
    client, _, _ = api
    response = client.post("/api/books/upload", files=FILE, data={"isbn": "", "year": ""})
    assert response.json()["book"]["isbn"] is None
    assert response.json()["book"]["year"] is None
    assert client.patch("/api/books/1", json={"year": 2000}).status_code == 200
    assert client.patch("/api/books/1", json={"year": None}).json()["year"] is None
