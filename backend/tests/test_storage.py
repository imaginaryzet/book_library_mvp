from __future__ import annotations

import tempfile
import unittest

from app.storage import InMemoryStorage, LocalDiskStorage, StorageUnavailableError


class TestStorage(unittest.TestCase):
    def test_in_memory_storage_roundtrip_and_failure(self) -> None:
        st = InMemoryStorage()
        st.put_object("books/a.pdf", b"%PDF-1.7 abcdef")
        self.assertTrue(st.exists("books/a.pdf"))
        self.assertEqual(st.get_object("books/a.pdf"), b"%PDF-1.7 abcdef")
        self.assertEqual(b"".join(st.iter_object("books/a.pdf", chunk_size=4)), b"%PDF-1.7 abcdef")
        st.fail_on_delete = True
        with self.assertRaises(StorageUnavailableError):
            st.delete_object("books/a.pdf")
        st.fail_on_delete = False
        st.delete_object("books/a.pdf")
        self.assertFalse(st.exists("books/a.pdf"))

    def test_local_disk_storage_roundtrip_and_traversal_guard(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            st = LocalDiskStorage(tmp)
            st.put_object("books/b.epub", b"PK\x03\x04payload")
            self.assertTrue(st.exists("books/b.epub"))
            self.assertEqual(st.get_object("books/b.epub"), b"PK\x03\x04payload")
            self.assertEqual(b"".join(st.iter_object("books/b.epub", chunk_size=3)), b"PK\x03\x04payload")
            st.delete_object("books/b.epub")
            self.assertFalse(st.exists("books/b.epub"))
            with self.assertRaises(ValueError):
                st.put_object("../escape.txt", b"bad")
