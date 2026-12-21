from __future__ import annotations

import uuid
from itertools import chain
from typing import Iterator, Optional

from app.metadata_parser import CONTENT_TYPES, extract_metadata, validate_file
from app.models import (
    BookFileRecord,
    BookMetadataInput,
    BookRecord,
    BookResponse,
    BookStatus,
    BookUpdateInput,
    HistoryEntryResponse,
    MetadataPreviewResponse,
    Role,
    UploadResult,
    UserRecord,
)
from app.normalizer import is_valid_isbn_format, normalize_isbn, normalize_title
from app.permissions import (
    ensure_can_delete_from_catalog,
    ensure_can_edit_metadata,
    ensure_can_manage_roles,
    ensure_can_manage_shelf,
    ensure_can_upload,
    ensure_can_view_history,
)
from app.repository import LibraryRepository
from app.storage import ObjectStorage, StorageUnavailableError

DUPLICATE_WARNING = "В каталоге уже есть похожая книга. Продолжить все равно?"
BOOK_DELETED_MESSAGE = "Книга удалена из каталога"


class BookNotFoundError(Exception):
    pass


class BookDeletedError(Exception):
    pass


class UserNotFoundError(Exception):
    pass


class CatalogService:
    """Core library domain service decoupled from HTTP and database drivers."""

    def __init__(self, repo: LibraryRepository, storage: ObjectStorage) -> None:
        self.repo = repo
        self.storage = storage

    def to_response(self, book: BookRecord, shelf_ids: Optional[set[int]] = None) -> BookResponse:
        return BookResponse(
            id=book.id,
            title=book.title,
            author=book.author,
            genre=book.genre,
            isbn=book.isbn,
            year=book.year,
            description=book.description,
            status=book.status,
            original_filename=book.original_filename,
            content_type=book.content_type,
            in_shelf=book.id in shelf_ids if shelf_ids is not None else False,
        )

    def inspect_upload(self, user: UserRecord, filename: str, data: bytes) -> MetadataPreviewResponse:
        ensure_can_upload(user)
        ext = validate_file(filename, data)
        extracted = extract_metadata(ext, data)
        title = extracted.title or filename.rsplit(".", 1)[0]
        matches = self.find_similar_books(title, extracted.isbn)
        return MetadataPreviewResponse(
            filename=filename,
            format=ext.lstrip(".").upper(),
            size_bytes=len(data),
            title=title,
            author=extracted.author,
            genre=extracted.genre,
            isbn=extracted.isbn,
            year=extracted.year,
            matches=[self.to_response(b) for b in matches],
        )

    def find_similar_books(self, title: str, isbn: Optional[str] = None) -> list[BookRecord]:
        norm_title = normalize_title(title)
        norm_isbn = normalize_isbn(isbn)
        return self.repo.find_similar_active_books(norm_title, norm_isbn)

    def upload_book(
        self,
        user: UserRecord,
        filename: str,
        data: bytes,
        override: Optional[BookMetadataInput | dict[str, object]] = None,
        force: bool = False,
        add_to_user_shelf: bool = True,
    ) -> UploadResult:
        ensure_can_upload(user)
        ext = validate_file(filename, data)
        extracted = extract_metadata(ext, data)

        defaults = {
            "title": extracted.title or filename.rsplit(".", 1)[0],
            "author": extracted.author or "Неизвестный автор",
            "genre": extracted.genre or "Без жанра",
            "isbn": extracted.isbn,
            "year": extracted.year,
        }
        if isinstance(override, BookMetadataInput):
            override = override.model_dump()
        meta = BookMetadataInput.model_validate({**defaults, **(override or {})})
        title, author, genre = meta.title, meta.author, meta.genre
        isbn, year, description = meta.isbn, meta.year, meta.description
        if len(filename) > 255 or len(normalize_title(title)) > 300:
            raise ValueError("Слишком длинное имя файла или название книги")

        if not is_valid_isbn_format(isbn):
            raise ValueError("Некорректный формат ISBN (ожидается ISBN-10 или ISBN-13)")

        if not force:
            matches = self.find_similar_books(title, isbn)
            if matches:
                return UploadResult(
                    status="duplicate_found",
                    message=DUPLICATE_WARNING,
                    matches=[self.to_response(b) for b in matches],
                )

        content_type = CONTENT_TYPES[ext]
        file_key = f"books/{uuid.uuid4().hex}{ext}"
        self.storage.put_object(file_key, data, content_type=content_type)

        book = BookRecord(
            id=0,
            title=title.strip(),
            normalized_title=normalize_title(title),
            author=author.strip(),
            genre=genre.strip(),
            isbn=isbn.strip() if isbn else None,
            normalized_isbn=normalize_isbn(isbn),
            year=year,
            description=description.strip() if description else None,
            status=BookStatus.ACTIVE,
            file_key=file_key,
            original_filename=filename,
            content_type=content_type,
            created_by=user.id,
        )
        file_record = BookFileRecord(
            key=file_key,
            book_id=0,
            content_type=content_type,
            size_bytes=len(data),
        )
        try:
            created = self.repo.create_book(book, file_record)
        except Exception:
            self.storage.delete_object(file_key)
            raise
        self.repo.add_history(
            book_id=created.id,
            editor_id=user.id,
            changes={
                "title": {"old": None, "new": created.title},
                "author": {"old": None, "new": created.author},
            },
        )
        shelf_ids: set[int] = set()
        if add_to_user_shelf:
            self.repo.add_shelf_item(user.id, created.id)
            shelf_ids.add(created.id)
        return UploadResult(status="created", book=self.to_response(created, shelf_ids))

    def search_catalog(
        self,
        query: Optional[str] = None,
        genre: Optional[str] = None,
        year: Optional[int] = None,
        current_user: Optional[UserRecord] = None,
    ) -> list[BookResponse]:
        shelf_ids: set[int] = set()
        if current_user and current_user.role != Role.GUEST:
            shelf_ids = set(self.repo.get_shelf_book_ids(current_user.id))
        books = self.repo.search_active_books(query=query, genre=genre, year=year)
        return [self.to_response(b, shelf_ids) for b in books]

    def list_genres(self) -> list[str]:
        return self.repo.list_genres()

    def get_book_details(self, book_id: int, current_user: Optional[UserRecord] = None) -> BookResponse:
        book = self.repo.get_book(book_id)
        if not book:
            raise BookNotFoundError("Книга не найдена")
        shelf_ids: set[int] = set()
        if current_user and current_user.role != Role.GUEST:
            shelf_ids = set(self.repo.get_shelf_book_ids(current_user.id))
        return self.to_response(book, shelf_ids)

    def update_metadata(self, user: UserRecord, book_id: int, patch: BookUpdateInput) -> BookResponse:
        ensure_can_edit_metadata(user)
        book = self.repo.get_book(book_id)
        if not book:
            raise BookNotFoundError("Книга не найдена")
        if book.status == BookStatus.DELETED:
            raise BookDeletedError(BOOK_DELETED_MESSAGE)

        data = patch.model_dump(exclude_unset=True)
        if "isbn" in data and not is_valid_isbn_format(data["isbn"]):
            raise ValueError("Некорректный формат ISBN (ожидается ISBN-10 или ISBN-13)")

        changes: dict[str, dict[str, object]] = {}
        for field_name, new_val in data.items():
            if isinstance(new_val, str):
                new_val = new_val.strip()
            old_val = getattr(book, field_name)
            if old_val != new_val:
                setattr(book, field_name, new_val)
                changes[field_name] = {"old": old_val, "new": new_val}

        if "title" in changes:
            book.normalized_title = normalize_title(book.title)
        if "isbn" in changes:
            book.normalized_isbn = normalize_isbn(book.isbn)

        if changes:
            self.repo.save_book(book)
            self.repo.add_history(book_id=book.id, editor_id=user.id, changes=changes)
        shelf_ids = set(self.repo.get_shelf_book_ids(user.id))
        return self.to_response(book, shelf_ids)

    def add_to_shelf(self, user: UserRecord, book_id: int) -> None:
        ensure_can_manage_shelf(user, user.id)
        book = self.repo.get_book(book_id)
        if not book:
            raise BookNotFoundError("Книга не найдена")
        if book.status == BookStatus.DELETED:
            raise BookDeletedError(BOOK_DELETED_MESSAGE)
        self.repo.add_shelf_item(user.id, book_id)

    def remove_from_shelf(self, user: UserRecord, book_id: int) -> None:
        ensure_can_manage_shelf(user, user.id)
        self.repo.remove_shelf_item(user.id, book_id)

    def get_shelf(self, user: UserRecord, shelf_owner_id: int) -> list[BookResponse]:
        ensure_can_manage_shelf(user, shelf_owner_id)
        ids = self.repo.get_shelf_book_ids(shelf_owner_id)
        shelf_set = set(ids)
        items: list[BookResponse] = []
        for bid in ids:
            book = self.repo.get_book(bid)
            if book:
                items.append(self.to_response(book, shelf_set))
        return items

    def prepare_download(self, book_id: int) -> tuple[BookRecord, Iterator[bytes]]:
        book = self.repo.get_book(book_id)
        if not book:
            raise BookNotFoundError("Книга не найдена")
        if book.status == BookStatus.DELETED or not book.file_key:
            raise BookDeletedError(BOOK_DELETED_MESSAGE)
        # Fetch the first chunk before StreamingResponse commits the HTTP status.
        try:
            chunks = self.storage.iter_object(book.file_key)
            first = next(chunks)
        except (KeyError, OSError, StopIteration, StorageUnavailableError) as exc:
            raise StorageUnavailableError("Файл книги временно недоступен") from exc
        return book, chain((first,), chunks)

    def delete_book_from_catalog(self, admin: UserRecord, book_id: int) -> bool:
        ensure_can_delete_from_catalog(admin)
        book = self.repo.get_book(book_id)
        if not book:
            raise BookNotFoundError("Книга не найдена")
        book.status = BookStatus.DELETED
        self.repo.save_book(book)

        key = book.file_key
        if not key:
            return True
        try:
            self.storage.delete_object(key)
        except StorageUnavailableError:
            self.repo.mark_file_pending_delete(key, True)
            return False
        self.repo.delete_file_record(key)
        return True

    def retry_pending_deletions(self, admin: UserRecord) -> int:
        ensure_can_delete_from_catalog(admin)
        completed = 0
        for rec in self.repo.list_pending_deletions():
            try:
                self.storage.delete_object(rec.key)
            except StorageUnavailableError:
                continue
            self.repo.delete_file_record(rec.key)
            completed += 1
        return completed

    def change_user_role(self, admin: UserRecord, target_user_id: int, new_role: Role) -> UserRecord:
        ensure_can_manage_roles(admin)
        if admin.id == target_user_id and new_role != Role.ADMIN:
            raise ValueError("Нельзя понизить свою роль администратора")
        updated = self.repo.update_user_role(target_user_id, new_role)
        if not updated:
            raise UserNotFoundError("Пользователь не найден")
        return updated

    def list_users(self, admin: UserRecord) -> list[UserRecord]:
        ensure_can_manage_roles(admin)
        return self.repo.list_users()

    def get_metadata_history(self, admin: UserRecord, book_id: int) -> list[HistoryEntryResponse]:
        ensure_can_view_history(admin)
        records = self.repo.list_history(book_id)
        return [
            HistoryEntryResponse(
                id=r.id,
                book_id=r.book_id,
                editor_id=r.editor_id,
                changes=r.changes,
                changed_at=r.changed_at.isoformat(),
            )
            for r in records
        ]
