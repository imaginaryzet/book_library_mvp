from __future__ import annotations

from functools import lru_cache
from typing import Optional

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.catalog_service import CatalogService
from app.config import settings
from app.models import Role, UserRecord
from app.repository import LibraryRepository, PostgresRepository
from app.security import decode_access_token
from app.storage import GarageS3Storage, LocalDiskStorage, ObjectStorage

_bearer_scheme = HTTPBearer(auto_error=False)


@lru_cache(maxsize=1)
def get_repository() -> LibraryRepository:
    return PostgresRepository(settings.database_url)


@lru_cache(maxsize=1)
def get_storage() -> ObjectStorage:
    if settings.storage_backend == "local":
        return LocalDiskStorage(settings.local_storage_dir)
    return GarageS3Storage(
        endpoint_url=settings.s3_endpoint_url,
        region_name=settings.s3_region,
        bucket=settings.s3_bucket,
        access_key=settings.s3_access_key,
        secret_key=settings.s3_secret_key,
    )


def get_catalog_service(
    repo: LibraryRepository = Depends(get_repository),
    storage: ObjectStorage = Depends(get_storage),
) -> CatalogService:
    return CatalogService(repo=repo, storage=storage)


def get_optional_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(_bearer_scheme),
    repo: LibraryRepository = Depends(get_repository),
) -> Optional[UserRecord]:
    if not credentials:
        return None
    try:
        payload = decode_access_token(credentials.credentials)
        user_id = int(str(payload.get("sub")))
    except (jwt.PyJWTError, ValueError, TypeError):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Недействительный токен")
    user = repo.get_user_by_id(user_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Пользователь не найден")
    return user


def get_current_user(user: Optional[UserRecord] = Depends(get_optional_user)) -> UserRecord:
    if user is None or user.role == Role.GUEST:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Требуется авторизация")
    return user
