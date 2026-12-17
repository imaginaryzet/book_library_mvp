from __future__ import annotations

import pytest

fastapi = pytest.importorskip("fastapi")
from fastapi.testclient import TestClient  # noqa: E402

from app.deps import get_repository, get_storage  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Role  # noqa: E402
from app.repository import InMemoryRepository  # noqa: E402
from app.security import hash_password  # noqa: E402
from app.storage import InMemoryStorage  # noqa: E402
from tests.helpers import make_epub_bytes  # noqa: E402


@pytest.fixture()
def client() -> tuple[TestClient, InMemoryRepository, InMemoryStorage]:
    repo = InMemoryRepository()
    storage = InMemoryStorage()
    repo.create_user("admin@library.local", "Админ", hash_password("admin12345"), Role.ADMIN)
    app.dependency_overrides[get_repository] = lambda: repo
    app.dependency_overrides[get_storage] = lambda: storage
    with TestClient(app) as tc:
        yield tc, repo, storage
    app.dependency_overrides.clear()


def _login(tc: TestClient, email: str, password: str) -> str:
    resp = tc.post("/api/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200
    return resp.json()["access_token"]


def test_health_endpoint(client) -> None:
    tc, _, _ = client
    resp = tc.get("/api/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


def test_register_upload_duplicate_download_and_admin_delete(client) -> None:
    tc, _, _ = client
    reg = tc.post(
        "/api/auth/register",
        json={"email": "student@example.com", "full_name": "Студент", "password": "password123"},
    )
    assert reg.status_code == 201
    user_token = reg.json()["access_token"]
    user_headers = {"Authorization": f"Bearer {user_token}"}

    epub = make_epub_bytes(
        "Солярис", "Станислав Лем", isbn="978-5-17-111111-1", genre="Фантастика", year=1961
    )
    up1 = tc.post(
        "/api/books/upload",
        headers=user_headers,
        files={"file": ("solaris.epub", epub, "application/epub+zip")},
    )
    assert up1.status_code == 200
    assert up1.json()["status"] == "created"
    book_id = up1.json()["book"]["id"]

    # Duplicate warning without force
    up_dup = tc.post(
        "/api/books/upload",
        headers=user_headers,
        files={"file": ("solaris2.epub", epub, "application/epub+zip")},
    )
    assert up_dup.status_code == 200
    assert up_dup.json()["status"] == "duplicate_found"

    # Guest can search with year filter and download
    books = tc.get("/api/books", params={"q": "Лем", "year": 1961})
    assert books.status_code == 200
    assert len(books.json()) == 1

    dl = tc.get(f"/api/books/{book_id}/download")
    assert dl.status_code == 200
    assert dl.content == epub

    # Regular user cannot delete
    forbidden = tc.delete(f"/api/books/{book_id}", headers=user_headers)
    assert forbidden.status_code == 403

    # Admin deletes -> download returns 410, shelf keeps deleted card
    admin_token = _login(tc, "admin@library.local", "admin12345")
    admin_headers = {"Authorization": f"Bearer {admin_token}"}
    deleted = tc.delete(f"/api/books/{book_id}", headers=admin_headers)
    assert deleted.status_code == 200

    blocked = tc.get(f"/api/books/{book_id}/download")
    assert blocked.status_code == 410
    assert "удалена" in blocked.json()["detail"].lower()

    shelf = tc.get("/api/shelf", headers=user_headers)
    assert shelf.status_code == 200
    assert shelf.json()[0]["status"] == "deleted"
