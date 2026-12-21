from __future__ import annotations

from typing import Optional
from urllib.parse import quote

from fastapi import Depends, FastAPI, File, Form, HTTPException, Query, Request, UploadFile, status
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import ValidationError

from app.catalog_service import (
    BookDeletedError,
    BookNotFoundError,
    CatalogService,
    UserNotFoundError,
)
from app.config import settings
from app.deps import get_catalog_service, get_current_user, get_optional_user, get_repository
from app.metadata_parser import InvalidFileError
from app.models import (
    BookResponse,
    BookUpdateInput,
    HealthResponse,
    HistoryEntryResponse,
    LoginRequest,
    MetadataPreviewResponse,
    RegisterRequest,
    Role,
    RoleUpdateRequest,
    TokenResponse,
    UploadResult,
    UserRecord,
    UserResponse,
)
from app.permissions import PermissionDeniedError
from app.repository import LibraryRepository
from app.security import create_access_token, hash_password, verify_password
from app.storage import StorageUnavailableError

app = FastAPI(
    title="Электронная библиотека книг (MVP)",
    version="0.1.2",
    description="REST API модульного монолита электронной библиотеки (ТРПО, ЛР4)",
)

origins = [o.strip() for o in settings.cors_origins.split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _to_user_response(user: UserRecord) -> UserResponse:
    return UserResponse(id=user.id, email=user.email, full_name=user.full_name, role=user.role)


def _handle_domain_error(exc: Exception) -> None:
    if isinstance(exc, PermissionDeniedError):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
    if isinstance(exc, (BookNotFoundError, UserNotFoundError)):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    if isinstance(exc, BookDeletedError):
        raise HTTPException(status_code=status.HTTP_410_GONE, detail=str(exc)) from exc
    if isinstance(exc, ValidationError):
        raise HTTPException(422, "Проверьте поля книги, длину текста и год издания") from exc
    if isinstance(exc, (InvalidFileError, ValueError)):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    if isinstance(exc, StorageUnavailableError):
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc
    raise exc


@app.get("/api/health", response_model=HealthResponse, tags=["system"])
def health_check() -> HealthResponse:
    return HealthResponse(status="ok", storage_backend=settings.storage_backend)


@app.post(
    "/api/auth/register",
    response_model=TokenResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["auth"],
)
def register(payload: RegisterRequest, repo: LibraryRepository = Depends(get_repository)) -> TokenResponse:
    if repo.get_user_by_email(payload.email):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Пользователь с таким email уже существует",
        )
    user = repo.create_user(
        email=payload.email,
        full_name=payload.full_name.strip(),
        password_hash=hash_password(payload.password),
        role=Role.USER,
    )
    token = create_access_token(user.id, user.role.value)
    return TokenResponse(access_token=token, user=_to_user_response(user))


@app.post("/api/auth/login", response_model=TokenResponse, tags=["auth"])
def login(payload: LoginRequest, repo: LibraryRepository = Depends(get_repository)) -> TokenResponse:
    user = repo.get_user_by_email(payload.email)
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Неверный email или пароль")
    token = create_access_token(user.id, user.role.value)
    return TokenResponse(access_token=token, user=_to_user_response(user))


@app.get("/api/auth/me", response_model=UserResponse, tags=["auth"])
def get_me(current_user: UserRecord = Depends(get_current_user)) -> UserResponse:
    return _to_user_response(current_user)


@app.get("/api/genres", response_model=list[str], tags=["catalog"])
def list_genres(service: CatalogService = Depends(get_catalog_service)) -> list[str]:
    return service.list_genres()


@app.get("/api/books", response_model=list[BookResponse], tags=["catalog"])
def search_books(
    q: Optional[str] = Query(default=None, description="Поиск по названию, автору или ISBN"),
    genre: Optional[str] = Query(default=None, description="Фильтр по жанру"),
    year: Optional[int] = Query(default=None, ge=1000, le=2100, description="Фильтр по году издания"),
    current_user: Optional[UserRecord] = Depends(get_optional_user),
    service: CatalogService = Depends(get_catalog_service),
) -> list[BookResponse]:
    return service.search_catalog(query=q, genre=genre, year=year, current_user=current_user)


@app.get("/api/books/{book_id}", response_model=BookResponse, tags=["catalog"])
def get_book(
    book_id: int,
    current_user: Optional[UserRecord] = Depends(get_optional_user),
    service: CatalogService = Depends(get_catalog_service),
) -> BookResponse:
    try:
        return service.get_book_details(book_id, current_user=current_user)
    except Exception as exc:
        _handle_domain_error(exc)
        raise


@app.post("/api/books/inspect", response_model=MetadataPreviewResponse, tags=["upload"])
async def inspect_book(
    file: UploadFile = File(...),
    current_user: UserRecord = Depends(get_current_user),
    service: CatalogService = Depends(get_catalog_service),
) -> MetadataPreviewResponse:
    data = await file.read(settings.max_file_size_bytes + 1)
    if len(data) > settings.max_file_size_bytes:
        raise HTTPException(413, "Превышен допустимый размер файла")
    try:
        return await run_in_threadpool(
            service.inspect_upload, current_user, file.filename or "book.bin", data
        )
    except Exception as exc:
        _handle_domain_error(exc)
        raise


@app.post("/api/books/upload", response_model=UploadResult, tags=["upload"])
async def upload_book(
    request: Request,
    file: UploadFile = File(...),
    title: Optional[str] = Form(default=None),
    author: Optional[str] = Form(default=None),
    genre: Optional[str] = Form(default=None),
    isbn: Optional[str] = Form(default=None),
    year: Optional[str] = Form(default=None),
    description: Optional[str] = Form(default=None),
    force: bool = Form(default=False),
    add_to_shelf: bool = Form(default=True),
    current_user: UserRecord = Depends(get_current_user),
    service: CatalogService = Depends(get_catalog_service),
) -> UploadResult:
    data = await file.read(settings.max_file_size_bytes + 1)
    if len(data) > settings.max_file_size_bytes:
        raise HTTPException(413, "Превышен допустимый размер файла")
    # FastAPI converts empty form strings to None. Keep explicit clears distinct from absent fields.
    form = await request.form()
    fields = dict(title=title, author=author, genre=genre, isbn=isbn or None, year=year or None,
                  description=description)
    override = {key: value for key, value in fields.items() if key in form}
    try:
        return await run_in_threadpool(
            service.upload_book,
            current_user,
            file.filename or "book.bin",
            data,
            override,
            force,
            add_to_shelf,
        )
    except Exception as exc:
        _handle_domain_error(exc)
        raise


@app.patch("/api/books/{book_id}", response_model=BookResponse, tags=["catalog"])
def update_book(
    book_id: int,
    patch: BookUpdateInput,
    current_user: UserRecord = Depends(get_current_user),
    service: CatalogService = Depends(get_catalog_service),
) -> BookResponse:
    try:
        return service.update_metadata(current_user, book_id, patch)
    except Exception as exc:
        _handle_domain_error(exc)
        raise


@app.get("/api/books/{book_id}/download", tags=["catalog"])
def download_book(
    book_id: int,
    service: CatalogService = Depends(get_catalog_service),
) -> StreamingResponse:
    try:
        book, stream = service.prepare_download(book_id)
    except Exception as exc:
        _handle_domain_error(exc)
        raise
    filename = book.original_filename or f"book-{book.id}"
    encoded = quote(filename)
    headers = {"Content-Disposition": f"attachment; filename*=UTF-8''{encoded}"}
    return StreamingResponse(
        stream, media_type=book.content_type or "application/octet-stream", headers=headers
    )


@app.delete("/api/books/{book_id}", tags=["admin"])
def delete_book(
    book_id: int,
    current_user: UserRecord = Depends(get_current_user),
    service: CatalogService = Depends(get_catalog_service),
) -> dict[str, object]:
    try:
        removed_file = service.delete_book_from_catalog(current_user, book_id)
    except Exception as exc:
        _handle_domain_error(exc)
        raise
    return {"status": "deleted", "file_removed_from_storage": removed_file}


@app.get("/api/shelf", response_model=list[BookResponse], tags=["shelf"])
def get_my_shelf(
    current_user: UserRecord = Depends(get_current_user),
    service: CatalogService = Depends(get_catalog_service),
) -> list[BookResponse]:
    try:
        return service.get_shelf(current_user, current_user.id)
    except Exception as exc:
        _handle_domain_error(exc)
        raise


@app.post(
    "/api/shelf/{book_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_model=None,
    tags=["shelf"],
)
def add_book_to_shelf(
    book_id: int,
    current_user: UserRecord = Depends(get_current_user),
    service: CatalogService = Depends(get_catalog_service),
) -> None:
    try:
        service.add_to_shelf(current_user, book_id)
    except Exception as exc:
        _handle_domain_error(exc)
        raise


@app.delete(
    "/api/shelf/{book_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_model=None,
    tags=["shelf"],
)
def remove_book_from_shelf(
    book_id: int,
    current_user: UserRecord = Depends(get_current_user),
    service: CatalogService = Depends(get_catalog_service),
) -> None:
    try:
        service.remove_from_shelf(current_user, book_id)
    except Exception as exc:
        _handle_domain_error(exc)
        raise


@app.get("/api/admin/users", response_model=list[UserResponse], tags=["admin"])
def list_users(
    current_user: UserRecord = Depends(get_current_user),
    service: CatalogService = Depends(get_catalog_service),
) -> list[UserResponse]:
    try:
        return [_to_user_response(u) for u in service.list_users(current_user)]
    except Exception as exc:
        _handle_domain_error(exc)
        raise


@app.patch("/api/admin/users/{user_id}/role", response_model=UserResponse, tags=["admin"])
def change_role(
    user_id: int,
    payload: RoleUpdateRequest,
    current_user: UserRecord = Depends(get_current_user),
    service: CatalogService = Depends(get_catalog_service),
) -> UserResponse:
    try:
        return _to_user_response(service.change_user_role(current_user, user_id, payload.role))
    except Exception as exc:
        _handle_domain_error(exc)
        raise


@app.get("/api/books/{book_id}/history", response_model=list[HistoryEntryResponse], tags=["admin"])
def get_history(
    book_id: int,
    current_user: UserRecord = Depends(get_current_user),
    service: CatalogService = Depends(get_catalog_service),
) -> list[HistoryEntryResponse]:
    try:
        return service.get_metadata_history(current_user, book_id)
    except Exception as exc:
        _handle_domain_error(exc)
        raise


@app.post("/api/admin/retry-deletions", tags=["admin"])
def retry_deletions(
    current_user: UserRecord = Depends(get_current_user),
    service: CatalogService = Depends(get_catalog_service),
) -> dict[str, int]:
    try:
        completed = service.retry_pending_deletions(current_user)
    except Exception as exc:
        _handle_domain_error(exc)
        raise
    return {"deleted_files": completed}
