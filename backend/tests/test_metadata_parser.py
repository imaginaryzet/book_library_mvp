from __future__ import annotations

import io
import unittest
import zipfile

from app.metadata_parser import (
    InvalidFileError,
    extract_metadata,
    extract_year,
    validate_file,
)
from tests.helpers import make_epub_bytes, make_fb2_bytes


class TestMetadataParser(unittest.TestCase):
    def test_extract_epub_metadata_and_multiple_authors(self) -> None:
        raw = make_epub_bytes(
            "Дюна",
            "Фрэнк Герберт",
            isbn="978-5-17-123456-7",
            genre="Фантастика",
            year=1965,
            extra_authors=["Соавтор"],
        )
        ext = validate_file("dune.epub", raw)
        meta = extract_metadata(ext, raw)
        self.assertEqual(meta.title, "Дюна")
        self.assertEqual(meta.author, "Фрэнк Герберт, Соавтор")
        self.assertEqual(meta.isbn, "978-5-17-123456-7")
        self.assertEqual(meta.genre, "Фантастика")
        self.assertEqual(meta.year, 1965)

    def test_extract_fb2_metadata_with_middle_name(self) -> None:
        raw = make_fb2_bytes(
            "Пикник на обочине",
            "Аркадий",
            "Стругацкий",
            middle="Натанович",
            isbn="978-5-17-000001-2",
            genre="sf",
            year=1972,
        )
        ext = validate_file("picnic.fb2", raw)
        meta = extract_metadata(ext, raw)
        self.assertEqual(meta.title, "Пикник на обочине")
        self.assertEqual(meta.author, "Аркадий Натанович Стругацкий")
        self.assertEqual(meta.isbn, "978-5-17-000001-2")
        self.assertEqual(meta.genre, "sf")
        self.assertEqual(meta.year, 1972)

    def test_pdf_returns_empty_metadata(self) -> None:
        ext = validate_file("sample.pdf", b"%PDF-1.7 body")
        meta = extract_metadata(ext, b"%PDF-1.7 body")
        self.assertIsNone(meta.title)
        self.assertIsNone(meta.author)

    def test_validation_rejects_bad_files(self) -> None:
        with self.assertRaises(InvalidFileError):
            validate_file("malware.exe", b"MZ...")
        with self.assertRaises(InvalidFileError):
            validate_file("empty.pdf", b"")
        with self.assertRaises(InvalidFileError):
            validate_file("big.pdf", b"%PDF-" + b"a" * 100, max_size_bytes=20)
        with self.assertRaises(InvalidFileError):
            validate_file("fake.epub", b"not zip")
        with self.assertRaises(InvalidFileError):
            validate_file("fake.pdf", b"hello")
        with self.assertRaises(InvalidFileError):
            validate_file("fake.fb2", b"<html/>")

    def test_corrupted_archives_and_xml_fall_back_gracefully(self) -> None:
        bad_epub = b"PK\x03\x04broken"
        self.assertIsNone(extract_metadata(".epub", bad_epub).title)

        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as zf:
            zf.writestr(
                "META-INF/container.xml",
                '<?xml version="1.0"?><container><rootfiles/></container>',
            )
        self.assertIsNone(extract_metadata(".epub", buf.getvalue()).title)

        self.assertIsNone(extract_metadata(".fb2", b"<FictionBook><broken").title)
        self.assertIsNone(extract_metadata(".fb2", b"<FictionBook/>").title)

    def test_extract_year_helper(self) -> None:
        self.assertIsNone(extract_year(None))
        self.assertIsNone(extract_year("invalid"))
        self.assertEqual(extract_year("2020-05-11"), 2020)
        self.assertIsNone(extract_year("0999"))
