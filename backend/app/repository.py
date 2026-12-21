from __future__ import annotations

import json
from typing import Optional, Protocol

from app.models import (
    BookFileRecord,
    BookRecord,
    BookStatus,
    MetadataHistoryRecord,
    Role,
    UserRecord,
)
from app.normalizer import normalize_isbn


def _isbn_query(query: Optional[str]) -> Optional[str]:
    value = normalize_isbn(query)
    if value and value.rstrip("X").isdigit():
        return value
    return None


class LibraryRepository(Protocol):
    def create_user(self, email: str, full_name: str, password_hash: str, role: Role) -> UserRecord: ...
    def get_user_by_id(self, user_id: int) -> Optional[UserRecord]: ...
    def get_user_by_email(self, email: str) -> Optional[UserRecord]: ...
    def list_users(self) -> list[UserRecord]: ...
    def update_user_role(self, user_id: int, role: Role) -> Optional[UserRecord]: ...

    def create_book(self, book: BookRecord, file_record: BookFileRecord) -> BookRecord: ...
    def get_book(self, book_id: int) -> Optional[BookRecord]: ...
    def save_book(self, book: BookRecord) -> BookRecord: ...
    def find_similar_active_books(self, norm_title: str, norm_isbn: Optional[str]) -> list[BookRecord]: ...
    def search_active_books(
        self,
        query: Optional[str],
        genre: Optional[str],
        year: Optional[int],
    ) -> list[BookRecord]: ...
    def list_genres(self) -> list[str]: ...

    def list_pending_deletions(self) -> list[BookFileRecord]: ...
    def mark_file_pending_delete(self, file_key: str, pending: bool) -> None: ...
    def delete_file_record(self, file_key: str) -> None: ...

    def add_shelf_item(self, user_id: int, book_id: int) -> None: ...
    def remove_shelf_item(self, user_id: int, book_id: int) -> None: ...
    def get_shelf_book_ids(self, user_id: int) -> list[int]: ...

    def add_history(
        self, book_id: int, editor_id: int, changes: dict[str, dict[str, object]]
    ) -> MetadataHistoryRecord: ...
    def list_history(self, book_id: int) -> list[MetadataHistoryRecord]: ...


class InMemoryRepository:
    """Thread-safe-enough in-memory store for isolated unit tests."""

    def __init__(self) -> None:
        self.users: dict[int, UserRecord] = {}
        self.books: dict[int, BookRecord] = {}
        self.book_files: dict[str, BookFileRecord] = {}
        self.shelves: dict[int, set[int]] = {}
        self.history: list[MetadataHistoryRecord] = []
        self._next_user_id = 1
        self._next_book_id = 1
        self._next_history_id = 1

    def create_user(self, email: str, full_name: str, password_hash: str, role: Role) -> UserRecord:
        uid = self._next_user_id
        self._next_user_id += 1
        user = UserRecord(
            id=uid, email=email.lower(), full_name=full_name, password_hash=password_hash, role=role
        )
        self.users[uid] = user
        return user

    def get_user_by_id(self, user_id: int) -> Optional[UserRecord]:
        return self.users.get(user_id)

    def get_user_by_email(self, email: str) -> Optional[UserRecord]:
        target = email.lower()
        for user in self.users.values():
            if user.email == target:
                return user
        return None

    def list_users(self) -> list[UserRecord]:
        return sorted(self.users.values(), key=lambda u: u.id)

    def update_user_role(self, user_id: int, role: Role) -> Optional[UserRecord]:
        user = self.users.get(user_id)
        if not user:
            return None
        user.role = role
        return user

    def create_book(self, book: BookRecord, file_record: BookFileRecord) -> BookRecord:
        bid = self._next_book_id
        self._next_book_id += 1
        book.id = bid
        file_record.book_id = bid
        self.books[bid] = book
        self.book_files[file_record.key] = file_record
        return book

    def get_book(self, book_id: int) -> Optional[BookRecord]:
        return self.books.get(book_id)

    def save_book(self, book: BookRecord) -> BookRecord:
        self.books[book.id] = book
        return book

    def find_similar_active_books(self, norm_title: str, norm_isbn: Optional[str]) -> list[BookRecord]:
        matches: list[BookRecord] = []
        for book in self.books.values():
            if book.status != BookStatus.ACTIVE:
                continue
            title_match = book.normalized_title == norm_title
            isbn_match = bool(norm_isbn and book.normalized_isbn and book.normalized_isbn == norm_isbn)
            if title_match or isbn_match:
                matches.append(book)
        return sorted(matches, key=lambda b: b.id)

    def search_active_books(
        self,
        query: Optional[str],
        genre: Optional[str],
        year: Optional[int],
    ) -> list[BookRecord]:
        q = query.strip().casefold() if query else None
        isbn = _isbn_query(query)
        g = genre.strip().casefold() if genre else None
        results: list[BookRecord] = []
        for book in self.books.values():
            if book.status != BookStatus.ACTIVE:
                continue
            if (
                q
                and q not in book.normalized_title
                and q not in book.author.casefold()
                and not (isbn and isbn in (book.normalized_isbn or ""))
            ):
                continue
            if g and book.genre.casefold() != g:
                continue
            if year is not None and book.year != year:
                continue
            results.append(book)
        return sorted(results, key=lambda b: b.id, reverse=True)

    def list_genres(self) -> list[str]:
        return sorted({b.genre for b in self.books.values() if b.status == BookStatus.ACTIVE})

    def list_pending_deletions(self) -> list[BookFileRecord]:
        return [rec for rec in self.book_files.values() if rec.pending_delete]

    def mark_file_pending_delete(self, file_key: str, pending: bool) -> None:
        if file_key in self.book_files:
            self.book_files[file_key].pending_delete = pending

    def delete_file_record(self, file_key: str) -> None:
        self.book_files.pop(file_key, None)

    def add_shelf_item(self, user_id: int, book_id: int) -> None:
        self.shelves.setdefault(user_id, set()).add(book_id)

    def remove_shelf_item(self, user_id: int, book_id: int) -> None:
        if user_id in self.shelves:
            self.shelves[user_id].discard(book_id)

    def get_shelf_book_ids(self, user_id: int) -> list[int]:
        return sorted(self.shelves.get(user_id, set()), reverse=True)

    def add_history(
        self, book_id: int, editor_id: int, changes: dict[str, dict[str, object]]
    ) -> MetadataHistoryRecord:
        hid = self._next_history_id
        self._next_history_id += 1
        rec = MetadataHistoryRecord(id=hid, book_id=book_id, editor_id=editor_id, changes=changes)
        self.history.append(rec)
        return rec

    def list_history(self, book_id: int) -> list[MetadataHistoryRecord]:
        return [rec for rec in self.history if rec.book_id == book_id]


class PostgresRepository:
    """SQLAlchemy 2.0 repository targeting PostgreSQL with tsvector and pg_trgm indexes."""

    def __init__(self, database_url: str) -> None:
        from sqlalchemy import create_engine

        self.engine = create_engine(database_url, pool_pre_ping=True, future=True)

    def _row_to_user(self, row: object) -> UserRecord:
        m = row._mapping  # type: ignore[attr-defined]
        return UserRecord(
            id=int(m["id"]),
            email=m["email"],
            full_name=m["full_name"],
            password_hash=m["password_hash"],
            role=Role(m["role"]),
            created_at=m["created_at"],
        )

    def _row_to_book(self, row: object) -> BookRecord:
        m = row._mapping  # type: ignore[attr-defined]
        return BookRecord(
            id=int(m["id"]),
            title=m["title"],
            normalized_title=m["normalized_title"],
            author=m["author"],
            genre=m["genre"],
            isbn=m["isbn"],
            normalized_isbn=m["normalized_isbn"],
            year=m["year"],
            description=m["description"],
            status=BookStatus(m["status"]),
            file_key=m["file_key"],
            original_filename=m["original_filename"],
            content_type=m["content_type"],
            created_by=m["created_by"],
            created_at=m["created_at"],
        )

    def create_user(self, email: str, full_name: str, password_hash: str, role: Role) -> UserRecord:
        from sqlalchemy import text

        with self.engine.begin() as conn:
            row = conn.execute(
                text(
                    """
                    INSERT INTO users (email, full_name, password_hash, role)
                    VALUES (:email, :full_name, :password_hash, :role)
                    RETURNING id, email, full_name, password_hash, role, created_at
                    """
                ),
                {
                    "email": email.lower(),
                    "full_name": full_name,
                    "password_hash": password_hash,
                    "role": role.value,
                },
            ).one()
        return self._row_to_user(row)

    def get_user_by_id(self, user_id: int) -> Optional[UserRecord]:
        from sqlalchemy import text

        with self.engine.connect() as conn:
            row = conn.execute(
                text(
                    "SELECT id, email, full_name, password_hash, role, created_at "
                    "FROM users WHERE id = :id"
                ),
                {"id": user_id},
            ).first()
        return self._row_to_user(row) if row else None

    def get_user_by_email(self, email: str) -> Optional[UserRecord]:
        from sqlalchemy import text

        with self.engine.connect() as conn:
            row = conn.execute(
                text(
                    "SELECT id, email, full_name, password_hash, role, created_at "
                    "FROM users WHERE email = :email"
                ),
                {"email": email.lower()},
            ).first()
        return self._row_to_user(row) if row else None

    def list_users(self) -> list[UserRecord]:
        from sqlalchemy import text

        with self.engine.connect() as conn:
            rows = conn.execute(
                text("SELECT id, email, full_name, password_hash, role, created_at FROM users ORDER BY id")
            ).all()
        return [self._row_to_user(r) for r in rows]

    def update_user_role(self, user_id: int, role: Role) -> Optional[UserRecord]:
        from sqlalchemy import text

        with self.engine.begin() as conn:
            row = conn.execute(
                text(
                    """
                    UPDATE users SET role = :role
                    WHERE id = :id
                    RETURNING id, email, full_name, password_hash, role, created_at
                    """
                ),
                {"id": user_id, "role": role.value},
            ).first()
        return self._row_to_user(row) if row else None

    def create_book(self, book: BookRecord, file_record: BookFileRecord) -> BookRecord:
        from sqlalchemy import text

        with self.engine.begin() as conn:
            row = conn.execute(
                text(
                    """
                    INSERT INTO books (
                        title, normalized_title, author, genre, isbn, normalized_isbn,
                        year, description, status, original_filename, created_by
                    ) VALUES (
                        :title, :norm_title, :author, :genre, :isbn, :norm_isbn,
                        :year, :description, :status, :orig_name, :created_by
                    )
                    RETURNING id, created_at
                    """
                ),
                {
                    "title": book.title,
                    "norm_title": book.normalized_title,
                    "author": book.author,
                    "genre": book.genre,
                    "isbn": book.isbn,
                    "norm_isbn": book.normalized_isbn,
                    "year": book.year,
                    "description": book.description,
                    "status": book.status.value,
                    "orig_name": book.original_filename,
                    "created_by": book.created_by,
                },
            ).one()
            book.id = int(row._mapping["id"])
            book.created_at = row._mapping["created_at"]
            file_record.book_id = book.id
            conn.execute(
                text(
                    """
                    INSERT INTO book_files (object_key, book_id, content_type, size_bytes, pending_delete)
                    VALUES (:key, :book_id, :content_type, :size_bytes, :pending_delete)
                    """
                ),
                {
                    "key": file_record.key,
                    "book_id": file_record.book_id,
                    "content_type": file_record.content_type,
                    "size_bytes": file_record.size_bytes,
                    "pending_delete": file_record.pending_delete,
                },
            )
        return book

    def _select_books_sql(self) -> str:
        return """
            SELECT b.id, b.title, b.normalized_title, b.author, b.genre,
                   b.isbn, b.normalized_isbn, b.year, b.description,
                   b.status, b.original_filename, b.created_by, b.created_at,
                   f.object_key AS file_key, f.content_type
            FROM books b
            LEFT JOIN book_files f ON f.book_id = b.id
        """

    def get_book(self, book_id: int) -> Optional[BookRecord]:
        from sqlalchemy import text

        with self.engine.connect() as conn:
            row = conn.execute(text(f"{self._select_books_sql()} WHERE b.id = :id"), {"id": book_id}).first()
        return self._row_to_book(row) if row else None

    def save_book(self, book: BookRecord) -> BookRecord:
        from sqlalchemy import text

        with self.engine.begin() as conn:
            conn.execute(
                text(
                    """
                    UPDATE books
                    SET title = :title, normalized_title = :norm_title, author = :author,
                        genre = :genre, isbn = :isbn, normalized_isbn = :norm_isbn,
                        year = :year, description = :description, status = :status
                    WHERE id = :id
                    """
                ),
                {
                    "id": book.id,
                    "title": book.title,
                    "norm_title": book.normalized_title,
                    "author": book.author,
                    "genre": book.genre,
                    "isbn": book.isbn,
                    "norm_isbn": book.normalized_isbn,
                    "year": book.year,
                    "description": book.description,
                    "status": book.status.value,
                },
            )
        return book

    def find_similar_active_books(self, norm_title: str, norm_isbn: Optional[str]) -> list[BookRecord]:
        from sqlalchemy import text

        with self.engine.connect() as conn:
            if norm_isbn:
                rows = conn.execute(
                    text(
                        f"{self._select_books_sql()} "
                        "WHERE b.status = 'active' "
                        "AND (b.normalized_title = :title OR b.normalized_isbn = :isbn) "
                        "ORDER BY b.id"
                    ),
                    {"title": norm_title, "isbn": norm_isbn},
                ).all()
            else:
                rows = conn.execute(
                    text(
                        f"{self._select_books_sql()} "
                        "WHERE b.status = 'active' AND b.normalized_title = :title "
                        "ORDER BY b.id"
                    ),
                    {"title": norm_title},
                ).all()
        return [self._row_to_book(r) for r in rows]

    def search_active_books(
        self,
        query: Optional[str],
        genre: Optional[str],
        year: Optional[int],
    ) -> list[BookRecord]:
        from sqlalchemy import text

        clauses = ["b.status = 'active'"]
        params: dict[str, object] = {}
        if query and query.strip():
            params["q"] = query.strip()
            literal = query.strip().replace("!", "!!").replace("%", "!%").replace("_", "!_")
            params["q_like"] = f"%{literal}%"
            params["isbn"] = _isbn_query(query)
            clauses.append(
                "(b.search_vector @@ plainto_tsquery('russian', :q) "
                "OR b.author ILIKE :q_like ESCAPE '!' "
                "OR b.title ILIKE :q_like ESCAPE '!' "
                "OR strpos(b.normalized_isbn, :isbn) > 0)"
            )
        if genre and genre.strip():
            params["genre"] = genre.strip()
            clauses.append("LOWER(b.genre) = LOWER(:genre)")
        if year is not None:
            params["year"] = year
            clauses.append("b.year = :year")

        sql = f"{self._select_books_sql()} WHERE {' AND '.join(clauses)} ORDER BY b.id DESC"
        with self.engine.connect() as conn:
            rows = conn.execute(text(sql), params).all()
        return [self._row_to_book(r) for r in rows]

    def list_genres(self) -> list[str]:
        from sqlalchemy import text

        with self.engine.connect() as conn:
            rows = conn.execute(
                text("SELECT DISTINCT genre FROM books WHERE status = 'active' ORDER BY genre")
            ).all()
        return [str(r[0]) for r in rows]

    def list_pending_deletions(self) -> list[BookFileRecord]:
        from sqlalchemy import text

        with self.engine.connect() as conn:
            rows = conn.execute(
                text(
                    "SELECT object_key, book_id, content_type, size_bytes, pending_delete "
                    "FROM book_files WHERE pending_delete = TRUE"
                )
            ).all()
        return [
            BookFileRecord(
                key=r._mapping["object_key"],
                book_id=int(r._mapping["book_id"]),
                content_type=r._mapping["content_type"],
                size_bytes=int(r._mapping["size_bytes"]),
                pending_delete=bool(r._mapping["pending_delete"]),
            )
            for r in rows
        ]

    def mark_file_pending_delete(self, file_key: str, pending: bool) -> None:
        from sqlalchemy import text

        with self.engine.begin() as conn:
            conn.execute(
                text("UPDATE book_files SET pending_delete = :pending WHERE object_key = :key"),
                {"pending": pending, "key": file_key},
            )

    def delete_file_record(self, file_key: str) -> None:
        from sqlalchemy import text

        with self.engine.begin() as conn:
            conn.execute(text("DELETE FROM book_files WHERE object_key = :key"), {"key": file_key})

    def add_shelf_item(self, user_id: int, book_id: int) -> None:
        from sqlalchemy import text

        with self.engine.begin() as conn:
            conn.execute(
                text("INSERT INTO shelves (user_id, book_id) VALUES (:uid, :bid) ON CONFLICT DO NOTHING"),
                {"uid": user_id, "bid": book_id},
            )

    def remove_shelf_item(self, user_id: int, book_id: int) -> None:
        from sqlalchemy import text

        with self.engine.begin() as conn:
            conn.execute(
                text("DELETE FROM shelves WHERE user_id = :uid AND book_id = :bid"),
                {"uid": user_id, "bid": book_id},
            )

    def get_shelf_book_ids(self, user_id: int) -> list[int]:
        from sqlalchemy import text

        with self.engine.connect() as conn:
            rows = conn.execute(
                text("SELECT book_id FROM shelves WHERE user_id = :uid ORDER BY added_at DESC"),
                {"uid": user_id},
            ).all()
        return [int(r[0]) for r in rows]

    def add_history(
        self, book_id: int, editor_id: int, changes: dict[str, dict[str, object]]
    ) -> MetadataHistoryRecord:
        from sqlalchemy import text

        with self.engine.begin() as conn:
            row = conn.execute(
                text(
                    """
                    INSERT INTO metadata_history (book_id, editor_id, changes)
                    VALUES (:book_id, :editor_id, CAST(:changes AS jsonb))
                    RETURNING id, changed_at
                    """
                ),
                {
                    "book_id": book_id,
                    "editor_id": editor_id,
                    "changes": json.dumps(changes, ensure_ascii=False),
                },
            ).one()
        return MetadataHistoryRecord(
            id=int(row._mapping["id"]),
            book_id=book_id,
            editor_id=editor_id,
            changes=changes,
            changed_at=row._mapping["changed_at"],
        )

    def list_history(self, book_id: int) -> list[MetadataHistoryRecord]:
        from sqlalchemy import text

        with self.engine.connect() as conn:
            rows = conn.execute(
                text(
                    "SELECT id, book_id, editor_id, changes, changed_at "
                    "FROM metadata_history WHERE book_id = :bid ORDER BY changed_at DESC"
                ),
                {"bid": book_id},
            ).all()
        return [
            MetadataHistoryRecord(
                id=int(r._mapping["id"]),
                book_id=int(r._mapping["book_id"]),
                editor_id=int(r._mapping["editor_id"]),
                changes=dict(r._mapping["changes"]),
                changed_at=r._mapping["changed_at"],
            )
            for r in rows
        ]
