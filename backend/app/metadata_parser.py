from __future__ import annotations

import io
import xml.etree.ElementTree as ET
import zipfile
from dataclasses import dataclass
from typing import Optional

MAX_FILE_SIZE_BYTES = 50 * 1024 * 1024
ALLOWED_EXTENSIONS = {".epub", ".fb2", ".pdf"}
MAX_XML_MEMBER_BYTES = 4 * 1024 * 1024

CONTENT_TYPES = {
    ".epub": "application/epub+zip",
    ".fb2": "application/x-fictionbook+xml",
    ".pdf": "application/pdf",
}


class InvalidFileError(Exception):
    pass


@dataclass
class ExtractedMetadata:
    title: Optional[str] = None
    author: Optional[str] = None
    genre: Optional[str] = None
    isbn: Optional[str] = None
    year: Optional[int] = None


def get_extension(filename: str) -> str:
    dot = filename.rfind(".")
    return filename[dot:].lower() if dot != -1 else ""


def validate_file(filename: str, data: bytes, max_size_bytes: int = MAX_FILE_SIZE_BYTES) -> str:
    ext = get_extension(filename)
    if ext not in ALLOWED_EXTENSIONS:
        raise InvalidFileError(
            f"Недопустимый формат файла: {ext or 'без расширения'}. Разрешены: EPUB, FB2, PDF"
        )
    if len(data) == 0:
        raise InvalidFileError("Файл пуст")
    if len(data) > max_size_bytes:
        raise InvalidFileError("Превышен допустимый размер файла (50 МБ)")
    if ext == ".epub" and not data.startswith(b"PK\x03\x04"):
        raise InvalidFileError("Сигнатура файла не соответствует формату EPUB")
    if ext == ".pdf" and not data.startswith(b"%PDF-"):
        raise InvalidFileError("Сигнатура файла не соответствует формату PDF")
    if ext == ".fb2" and b"FictionBook" not in data[:2048]:
        raise InvalidFileError("Сигнатура файла не соответствует формату FB2")
    return ext


def _local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def extract_year(raw: Optional[str]) -> Optional[int]:
    if not raw:
        return None
    for token in raw.replace("-", " ").replace("/", " ").split():
        if len(token) == 4 and token.isdigit():
            val = int(token)
            if 1000 <= val <= 2100:
                return val
    return None


def _read_zip_member_limited(zf: zipfile.ZipFile, member_name: str) -> bytes:
    info = zf.getinfo(member_name)
    if info.file_size > MAX_XML_MEMBER_BYTES:
        raise InvalidFileError("XML-манифест внутри EPUB превышает допустимый размер")
    return zf.read(info)


def parse_epub_metadata(data: bytes) -> ExtractedMetadata:
    meta = ExtractedMetadata()
    try:
        with zipfile.ZipFile(io.BytesIO(data), "r") as zf:
            container = ET.fromstring(_read_zip_member_limited(zf, "META-INF/container.xml"))
            rootfile_path: Optional[str] = None
            for elem in container.iter():
                if _local_name(elem.tag) == "rootfile":
                    rootfile_path = elem.attrib.get("full-path")
                    break
            if not rootfile_path:
                return meta
            opf_root = ET.fromstring(_read_zip_member_limited(zf, rootfile_path))
    except (zipfile.BadZipFile, KeyError, ET.ParseError, InvalidFileError):
        return meta

    authors: list[str] = []
    for elem in opf_root.iter():
        name = _local_name(elem.tag)
        text = (elem.text or "").strip()
        if not text:
            continue
        if name == "title" and meta.title is None:
            meta.title = text
        elif name == "creator":
            authors.append(text)
        elif name == "subject" and meta.genre is None:
            meta.genre = text
        elif name == "identifier" and meta.isbn is None:
            if "isbn" in str(elem.attrib).lower() or text.replace("-", "").replace(" ", "").isdigit():
                meta.isbn = text
        elif name == "date" and meta.year is None:
            meta.year = extract_year(text)

    if authors:
        meta.author = ", ".join(authors)
    return meta


def parse_fb2_metadata(data: bytes) -> ExtractedMetadata:
    meta = ExtractedMetadata()
    try:
        root = ET.fromstring(data)
    except ET.ParseError:
        return meta

    authors: list[str] = []
    in_title_info = False
    for elem in root.iter():
        name = _local_name(elem.tag)
        if name == "title-info":
            in_title_info = True
            for sub in elem:
                sub_name = _local_name(sub.tag)
                if sub_name == "book-title" and meta.title is None and sub.text:
                    meta.title = sub.text.strip()
                elif sub_name == "genre" and meta.genre is None and sub.text:
                    meta.genre = sub.text.strip()
                elif sub_name == "date" and meta.year is None:
                    meta.year = extract_year(sub.attrib.get("value") or sub.text)
                elif sub_name == "author":
                    parts = [
                        child.text.strip()
                        for child in sub
                        if _local_name(child.tag) in ("first-name", "middle-name", "last-name")
                        and child.text
                        and child.text.strip()
                    ]
                    if parts:
                        authors.append(" ".join(parts))
        elif name == "isbn" and meta.isbn is None and elem.text:
            meta.isbn = elem.text.strip()

    if not in_title_info:
        return meta
    if authors:
        meta.author = ", ".join(authors)
    return meta


def extract_metadata(ext: str, data: bytes) -> ExtractedMetadata:
    if ext == ".epub":
        return parse_epub_metadata(data)
    if ext == ".fb2":
        return parse_fb2_metadata(data)
    return ExtractedMetadata()
