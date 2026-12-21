from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Annotated, Optional

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator


class Role(str, Enum):
    GUEST = "guest"
    USER = "user"
    ADMIN = "admin"


class BookStatus(str, Enum):
    ACTIVE = "active"
    DELETED = "deleted"


@dataclass
class UserRecord:
    id: int
    email: str
    full_name: str
    password_hash: str
    role: Role
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


@dataclass
class BookRecord:
    id: int
    title: str
    normalized_title: str
    author: str
    genre: str
    isbn: Optional[str] = None
    normalized_isbn: Optional[str] = None
    year: Optional[int] = None
    description: Optional[str] = None
    status: BookStatus = BookStatus.ACTIVE
    file_key: Optional[str] = None
    original_filename: Optional[str] = None
    content_type: Optional[str] = None
    created_by: Optional[int] = None
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


@dataclass
class BookFileRecord:
    key: str
    book_id: int
    content_type: str
    size_bytes: int
    pending_delete: bool = False


@dataclass
class MetadataHistoryRecord:
    id: int
    book_id: int
    editor_id: int
    changes: dict[str, dict[str, object]]
    changed_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


Email = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        to_lower=True,
        max_length=255,
        pattern=r"^[^\s@]+@[^\s@.]+(\.[^\s@.]+)+$",
    ),
]


class RegisterRequest(BaseModel):
    email: Email
    full_name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=120)]
    password: str = Field(min_length=8, max_length=128)


class LoginRequest(BaseModel):
    email: Email
    password: str = Field(min_length=1, max_length=128)


class UserResponse(BaseModel):
    id: int
    email: str
    full_name: str
    role: Role


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse


class RoleUpdateRequest(BaseModel):
    role: Role


class BookMetadataInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    title: str = Field(min_length=1, max_length=300)
    author: str = Field(min_length=1, max_length=200)
    genre: str = Field(default="Без жанра", min_length=1, max_length=100)
    isbn: Optional[str] = Field(default=None, max_length=32)
    year: Optional[int] = Field(default=None, ge=1000, le=2100)
    description: Optional[str] = Field(default=None, max_length=2000)


class BookUpdateInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    title: Optional[str] = Field(default=None, min_length=1, max_length=300)
    author: Optional[str] = Field(default=None, min_length=1, max_length=200)
    genre: Optional[str] = Field(default=None, min_length=1, max_length=100)
    isbn: Optional[str] = Field(default=None, max_length=32)
    year: Optional[int] = Field(default=None, ge=1000, le=2100)
    description: Optional[str] = Field(default=None, max_length=2000)

    @field_validator("title", "author", "genre")
    @classmethod
    def required_if_present(cls, value: Optional[str]) -> str:
        if value is None:
            raise ValueError("Обязательное поле нельзя очистить")
        return value


class BookResponse(BaseModel):
    id: int
    title: str
    author: str
    genre: str
    isbn: Optional[str] = None
    year: Optional[int] = None
    description: Optional[str] = None
    status: BookStatus
    original_filename: Optional[str] = None
    content_type: Optional[str] = None
    in_shelf: bool = False


class MetadataPreviewResponse(BaseModel):
    filename: str
    format: str
    size_bytes: int
    title: Optional[str] = None
    author: Optional[str] = None
    genre: Optional[str] = None
    isbn: Optional[str] = None
    year: Optional[int] = None
    matches: list[BookResponse] = Field(default_factory=list)


class UploadResult(BaseModel):
    status: str
    book: Optional[BookResponse] = None
    message: Optional[str] = None
    matches: list[BookResponse] = Field(default_factory=list)


class HistoryEntryResponse(BaseModel):
    id: int
    book_id: int
    editor_id: int
    changes: dict[str, dict[str, object]]
    changed_at: str


class HealthResponse(BaseModel):
    status: str
    storage_backend: str
