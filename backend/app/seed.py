from __future__ import annotations

import io
import zipfile

from app.catalog_service import CatalogService
from app.deps import get_repository, get_storage
from app.models import BookMetadataInput, Role
from app.security import hash_password


def _make_sample_epub(title: str, author: str, genre: str, isbn: str, year: int) -> bytes:
    buf = io.BytesIO()
    container = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">'
        '<rootfiles><rootfile full-path="OEBPS/content.opf" '
        'media-type="application/oebps-package+xml"/></rootfiles>'
        "</container>"
    )
    opf = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<package xmlns="http://www.idpf.org/2007/opf" version="3.0">'
        '<metadata xmlns:dc="http://purl.org/dc/elements/1.1/">'
        f"<dc:title>{title}</dc:title>"
        f"<dc:creator>{author}</dc:creator>"
        f"<dc:subject>{genre}</dc:subject>"
        f"<dc:date>{year}</dc:date>"
        f'<dc:identifier opf:scheme="ISBN" xmlns:opf="http://www.idpf.org/2007/opf">{isbn}</dc:identifier>'
        "</metadata></package>"
    )
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("META-INF/container.xml", container)
        zf.writestr("OEBPS/content.opf", opf)
    return buf.getvalue()


def run_seed() -> None:
    repo = get_repository()
    storage = get_storage()
    service = CatalogService(repo=repo, storage=storage)

    admin = repo.get_user_by_email("admin@library.local")
    if not admin:
        admin = repo.create_user(
            "admin@library.local", "Администратор", hash_password("admin12345"), Role.ADMIN
        )

    reader = repo.get_user_by_email("reader@library.local")
    if not reader:
        reader = repo.create_user("reader@library.local", "Читатель", hash_password("reader12345"), Role.USER)

    if repo.search_active_books(None, None, None):
        print("Catalog already contains books, skipping demo seed.")
        return

    samples = [
        ("solaris.epub", "Солярис", "Станислав Лем", "Фантастика", "978-5-17-111111-1", 1961,
         "Психолог Крис Кельвин прибывает на орбитальную станцию над планетой-океаном Солярис."),
        ("dune_1965.epub", "Дюна", "Фрэнк Герберт", "Фантастика", "978-5-17-090123-4", 1965,
         "Первое издание романа о пустынной планете Арракис."),
        ("dune_2020.epub", "Дюна (переиздание)", "Фрэнк Герберт", "Фантастика", "978-5-17-090124-1", 2020,
         "Переиздание для проверки фильтрации по году издания."),
        ("idiot.epub", "Идиот", "Федор Достоевский", "Классика", "978-5-389-04903-1", 1869,
         "История возвращения князя Мышкина в Петербург."),
    ]
    for fname, title, author, genre, isbn, year, desc in samples:
        data = _make_sample_epub(title, author, genre, isbn, year)
        service.upload_book(
            reader,
            fname,
            data,
            override=BookMetadataInput(
                title=title, author=author, genre=genre, isbn=isbn, year=year, description=desc
            ),
            force=True,
            add_to_user_shelf=(fname in ("solaris.epub", "dune_1965.epub")),
        )
    print("Demo users and sample books created.")


if __name__ == "__main__":
    run_seed()
