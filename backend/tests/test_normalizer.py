from __future__ import annotations

import unittest

from app.normalizer import is_valid_isbn_format, normalize_isbn, normalize_title


class TestNormalizer(unittest.TestCase):
    def test_normalize_title_collapses_spaces_and_case(self) -> None:
        self.assertEqual(normalize_title("  Война   и   МИР \t "), "война и мир")

    def test_normalize_isbn_strips_spaces_and_hyphens(self) -> None:
        self.assertEqual(normalize_isbn("978-5-17 090123-4"), "9785170901234")
        self.assertEqual(normalize_isbn("0-306-40615-x"), "030640615X")
        self.assertIsNone(normalize_isbn("  -  "))
        self.assertIsNone(normalize_isbn(None))

    def test_isbn_format_validation(self) -> None:
        self.assertTrue(is_valid_isbn_format(None))
        self.assertTrue(is_valid_isbn_format("   "))
        self.assertTrue(is_valid_isbn_format("978-5-17-090123-4"))
        self.assertTrue(is_valid_isbn_format("0-306-40615-X"))
        self.assertFalse(is_valid_isbn_format("12345"))
        self.assertFalse(is_valid_isbn_format("978-5-17-09012A-4"))
