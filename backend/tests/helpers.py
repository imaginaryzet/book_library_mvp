from __future__ import annotations

import io
import zipfile


def make_epub_bytes(
    title: str,
    author: str,
    isbn: str = "",
    genre: str = "Фантастика",
    year: str | int = "2024",
    extra_authors: list[str] | None = None,
) -> bytes:
    buf = io.BytesIO()
    container_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">'
        '<rootfiles><rootfile full-path="OEBPS/content.opf" '
        'media-type="application/oebps-package+xml"/></rootfiles>'
        "</container>"
    )
    creators = [author] + (extra_authors or [])
    creators_xml = "".join(f"<dc:creator>{name}</dc:creator>" for name in creators if name)
    isbn_xml = (
        f'<dc:identifier opf:scheme="ISBN" xmlns:opf="http://www.idpf.org/2007/opf">{isbn}</dc:identifier>'
        if isbn
        else ""
    )
    opf_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<package xmlns="http://www.idpf.org/2007/opf" version="3.0">'
        '<metadata xmlns:dc="http://purl.org/dc/elements/1.1/">'
        f"<dc:title>{title}</dc:title>"
        f"{creators_xml}"
        f"<dc:subject>{genre}</dc:subject>"
        f"<dc:date>{year}</dc:date>"
        f"{isbn_xml}"
        "</metadata></package>"
    )
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("META-INF/container.xml", container_xml)
        zf.writestr("OEBPS/content.opf", opf_xml)
    return buf.getvalue()


def make_fb2_bytes(
    title: str,
    first: str,
    last: str,
    middle: str = "",
    isbn: str = "",
    genre: str = "sf",
    year: str | int = "2021",
) -> bytes:
    middle_xml = f"<middle-name>{middle}</middle-name>" if middle else ""
    isbn_xml = f"<isbn>{isbn}</isbn>" if isbn else ""
    return (
        '<?xml version="1.0" encoding="utf-8"?>'
        '<FictionBook xmlns="http://www.gribuser.ru/xml/fictionbook/2.0">'
        "<description><title-info>"
        f"<genre>{genre}</genre>"
        f"<author><first-name>{first}</first-name>{middle_xml}<last-name>{last}</last-name></author>"
        f"<book-title>{title}</book-title>"
        f'<date value="{year}-01-01">{year}</date>'
        "</title-info>"
        f"<publish-info>{isbn_xml}</publish-info>"
        "</description></FictionBook>"
    ).encode("utf-8")
