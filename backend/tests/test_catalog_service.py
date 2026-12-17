from __future__ import annotations

import unittest

from app.catalog_service import (
    BOOK_DELETED_MESSAGE,
    DUPLICATE_WARNING,
    BookDeletedError,
    BookNotFoundError,
    CatalogService,
    UserNotFoundError,
)
from app.models import BookMetadataInput, BookStatus, BookUpdateInput, Role
from app.permissions import PermissionDeniedError
from app.repository import InMemoryRepository
from app.storage import InMemoryStorage
from tests.helpers import make_epub_bytes, make_fb2_bytes


class TestCatalogService(unittest.TestCase):
    def setUp(self) -> None:
        self.repo = InMemoryRepository()
        self.storage = InMemoryStorage()
        self.service = CatalogService(repo=self.repo, storage=self.storage)
        self.user1 = self.repo.create_user("reader1@example.com", "Читатель 1", "hash", Role.USER)
        self.user2 = self.repo.create_user("reader2@example.com", "Читатель 2", "hash", Role.USER)
        self.admin = self.repo.create_user("admin@example.com", "Админ", "hash", Role.ADMIN)

    def test_inspect_upload_detects_matches(self) -> None:
        epub = make_epub_bytes("Солярис", "Станислав Лем", isbn="978-5-17-111111-1", year=1961)
        self.service.upload_book(self.user1, "solaris.epub", epub)
        preview = self.service.inspect_upload(self.user2, "solaris_copy.epub", epub)
        self.assertEqual(preview.format, "EPUB")
        self.assertEqual(preview.title, "Солярис")
        self.assertEqual(len(preview.matches), 1)

    def test_duplicate_detection_title_isbn_and_force(self) -> None:
        epub = make_epub_bytes("Солярис", "Станислав Лем", isbn="978-5-17-111111-1", year=1961)
        first = self.service.upload_book(self.user1, "solaris.epub", epub)
        self.assertEqual(first.status, "created")
        self.assertIsNotNone(first.book)
        self.assertTrue(first.book.in_shelf)

        pdf = b"%PDF-1.7 test content"
        warn_isbn = self.service.upload_book(
            self.user2,
            "solaris_alt.pdf",
            pdf,
            override=BookMetadataInput(title="Другое название", author="Лем", isbn="978517 1111111"),
        )
        self.assertEqual(warn_isbn.status, "duplicate_found")
        self.assertEqual(warn_isbn.message, DUPLICATE_WARNING)
        self.assertEqual(len(warn_isbn.matches), 1)

        fb2_no_isbn = make_fb2_bytes("  солярис  ", "Станислав", "Лем", year=1961)
        warn_title = self.service.upload_book(self.user2, "solaris.fb2", fb2_no_isbn)
        self.assertEqual(warn_title.status, "duplicate_found")

        forced = self.service.upload_book(
            self.user2,
            "solaris.pdf",
            pdf,
            override=BookMetadataInput(title="Солярис (PDF)", author="Лем", isbn="978-5-17-111111-1"),
            force=True,
        )
        self.assertEqual(forced.status, "created")
        self.assertEqual(len(self.repo.books), 2)

    def test_upload_rejects_invalid_isbn(self) -> None:
        with self.assertRaises(ValueError):
            self.service.upload_book(
                self.user1,
                "bad.pdf",
                b"%PDF-1.4 data",
                override=BookMetadataInput(title="Тест", author="Автор", isbn="123"),
            )

    def test_metadata_edit_and_history_for_admin(self) -> None:
        res = self.service.upload_book(
            self.user1,
            "draft.epub",
            make_epub_bytes("Черновик", "Автор", genre="Драма", year=2020),
        )
        assert res.book is not None
        updated = self.service.update_metadata(
            self.user1,
            res.book.id,
            BookUpdateInput(title="  Финальное название  ", year=2021),
        )
        self.assertEqual(updated.title, "Финальное название")
        self.assertEqual(updated.year, 2021)

        details = self.service.get_book_details(res.book.id, current_user=self.user1)
        self.assertEqual(details.title, "Финальное название")

        history = self.service.get_metadata_history(self.admin, res.book.id)
        self.assertEqual(len(history), 2)
        self.assertEqual(history[1].changes["title"], {"old": "Черновик", "new": "Финальное название"})

        with self.assertRaises(ValueError):
            self.service.update_metadata(self.user1, res.book.id, BookUpdateInput(isbn="bad-isbn"))

        with self.assertRaises(PermissionDeniedError):
            self.service.get_metadata_history(self.user1, res.book.id)

    def test_search_filter_by_query_genre_and_year(self) -> None:
        self.service.upload_book(
            self.user1, "d1.epub", make_epub_bytes("Дюна", "Фрэнк Герберт", genre="Фантастика", year=1965)
        )
        self.service.upload_book(
            self.user1,
            "d2.epub",
            make_epub_bytes("Дюна (переиздание)", "Фрэнк Герберт", genre="Фантастика", year=2020),
            force=True,
        )
        self.service.upload_book(
            self.user1, "i.epub", make_epub_bytes("Идиот", "Федор Достоевский", genre="Классика", year=1869)
        )

        self.assertEqual(len(self.service.search_catalog(query="герберт")), 2)
        self.assertEqual(len(self.service.search_catalog(genre="Классика")), 1)
        self.assertEqual(self.service.list_genres(), ["Классика", "Фантастика"])
        filtered = self.service.search_catalog(query="дюна", year=1965, current_user=self.user1)
        self.assertEqual(len(filtered), 1)
        self.assertEqual(filtered[0].title, "Дюна")
        self.assertTrue(filtered[0].in_shelf)

    def test_remove_from_shelf_keeps_book_in_catalog(self) -> None:
        res = self.service.upload_book(self.user1, "m.epub", make_epub_bytes("Мастер", "Булгаков"))
        assert res.book is not None
        bid = res.book.id
        self.service.add_to_shelf(self.user2, bid)

        self.service.remove_from_shelf(self.user1, bid)
        self.service.remove_from_shelf(self.user2, bid)
        self.assertEqual(len(self.service.search_catalog(query="мастер")), 1)

        book, stream = self.service.prepare_download(bid)
        self.assertEqual(book.title, "Мастер")
        self.assertGreater(len(b"".join(stream)), 0)

    def test_admin_soft_delete_blocks_download_and_retries_storage(self) -> None:
        res = self.service.upload_book(self.user1, "r.epub", make_epub_bytes("Редкая книга", "Автор"))
        assert res.book is not None
        bid = res.book.id
        key = self.repo.books[bid].file_key
        assert key is not None

        self.storage.fail_on_delete = True
        deleted_now = self.service.delete_book_from_catalog(self.admin, bid)
        self.assertFalse(deleted_now)
        self.assertTrue(self.repo.book_files[key].pending_delete)
        self.assertEqual(self.service.search_catalog(query="редкая"), [])

        with self.assertRaises(BookDeletedError) as ctx:
            self.service.prepare_download(bid)
        self.assertEqual(str(ctx.exception), BOOK_DELETED_MESSAGE)

        with self.assertRaises(BookDeletedError):
            self.service.update_metadata(self.user1, bid, BookUpdateInput(title="Правка"))

        with self.assertRaises(BookDeletedError):
            self.service.add_to_shelf(self.user2, bid)

        shelf = self.service.get_shelf(self.user1, self.user1.id)
        self.assertEqual(len(shelf), 1)
        self.assertEqual(shelf[0].status, BookStatus.DELETED)

        self.storage.fail_on_delete = False
        retried = self.service.retry_pending_deletions(self.admin)
        self.assertEqual(retried, 1)
        self.assertNotIn(key, self.repo.book_files)
        self.assertFalse(self.storage.exists(key))

    def test_admin_role_management_and_not_found_errors(self) -> None:
        users = self.service.list_users(self.admin)
        self.assertEqual(len(users), 3)
        updated = self.service.change_user_role(self.admin, self.user2.id, Role.ADMIN)
        self.assertEqual(updated.role, Role.ADMIN)
        with self.assertRaises(UserNotFoundError):
            self.service.change_user_role(self.admin, 999, Role.USER)
        with self.assertRaises(BookNotFoundError):
            self.service.get_book_details(999)
        with self.assertRaises(BookNotFoundError):
            self.service.prepare_download(999)
        with self.assertRaises(BookNotFoundError):
            self.service.delete_book_from_catalog(self.admin, 999)
