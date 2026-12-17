from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    database_url: str = os.getenv(
        "DATABASE_URL",
        "postgresql+psycopg://library:library@postgres:5432/library",
    )
    storage_backend: str = os.getenv("STORAGE_BACKEND", "s3")  # s3 | local
    local_storage_dir: str = os.getenv("LOCAL_STORAGE_DIR", "./data/objects")
    s3_endpoint_url: str = os.getenv("S3_ENDPOINT_URL", "http://garage:3900")
    s3_region: str = os.getenv("S3_REGION", "garage")
    s3_bucket: str = os.getenv("S3_BUCKET", "library-books")
    s3_access_key: str = os.getenv("S3_ACCESS_KEY", "GK000000000000000000000000")
    s3_secret_key: str = os.getenv("S3_SECRET_KEY", "change-me")
    jwt_secret: str = os.getenv("JWT_SECRET", "dev-only-change-in-production-secret-key-32b")
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = int(os.getenv("JWT_EXPIRE_MINUTES", "720"))
    cors_origins: str = os.getenv(
        "CORS_ORIGINS", "http://localhost:5173,http://localhost:8080,http://localhost"
    )
    max_file_size_bytes: int = int(os.getenv("MAX_FILE_SIZE_BYTES", str(50 * 1024 * 1024)))
    seed_demo_data: bool = os.getenv("SEED_DEMO_DATA", "false").lower() == "true"


settings = Settings()
