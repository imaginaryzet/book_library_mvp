from __future__ import annotations

import unittest

from app.models import Role, UserRecord
from app.permissions import (
    PermissionDeniedError,
    ensure_can_delete_from_catalog,
    ensure_can_edit_metadata,
    ensure_can_manage_roles,
    ensure_can_manage_shelf,
    ensure_can_upload,
    ensure_can_view_history,
)


class TestPermissions(unittest.TestCase):
    def setUp(self) -> None:
        self.guest = UserRecord(id=0, email="", full_name="Гость", password_hash="", role=Role.GUEST)
        self.user = UserRecord(
            id=1, email="u@example.com", full_name="Читатель", password_hash="h", role=Role.USER
        )
        self.admin = UserRecord(
            id=2, email="a@example.com", full_name="Админ", password_hash="h", role=Role.ADMIN
        )

    def test_guest_restrictions(self) -> None:
        with self.assertRaises(PermissionDeniedError):
            ensure_can_upload(self.guest)
        with self.assertRaises(PermissionDeniedError):
            ensure_can_edit_metadata(self.guest)
        with self.assertRaises(PermissionDeniedError):
            ensure_can_manage_shelf(self.guest, 1)

    def test_user_rights_and_limits(self) -> None:
        ensure_can_upload(self.user)
        ensure_can_edit_metadata(self.user)
        ensure_can_manage_shelf(self.user, self.user.id)
        with self.assertRaises(PermissionDeniedError):
            ensure_can_manage_shelf(self.user, self.admin.id)
        with self.assertRaises(PermissionDeniedError):
            ensure_can_delete_from_catalog(self.user)
        with self.assertRaises(PermissionDeniedError):
            ensure_can_manage_roles(self.user)
        with self.assertRaises(PermissionDeniedError):
            ensure_can_view_history(self.user)

    def test_admin_rights(self) -> None:
        ensure_can_upload(self.admin)
        ensure_can_edit_metadata(self.admin)
        ensure_can_manage_shelf(self.admin, self.admin.id)
        ensure_can_delete_from_catalog(self.admin)
        ensure_can_manage_roles(self.admin)
        ensure_can_view_history(self.admin)
