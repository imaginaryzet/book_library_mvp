from __future__ import annotations

from app.models import Role, UserRecord


class PermissionDeniedError(Exception):
    pass


def ensure_can_upload(user: UserRecord) -> None:
    if user.role not in (Role.USER, Role.ADMIN):
        raise PermissionDeniedError("Загрузка доступна только авторизованным пользователям")


def ensure_can_edit_metadata(user: UserRecord) -> None:
    if user.role not in (Role.USER, Role.ADMIN):
        raise PermissionDeniedError("Редактирование карточек доступно только авторизованным пользователям")


def ensure_can_manage_shelf(user: UserRecord, shelf_owner_id: int) -> None:
    if user.role == Role.GUEST:
        raise PermissionDeniedError("Личная полка недоступна гостю")
    if user.id != shelf_owner_id:
        raise PermissionDeniedError("Нельзя открыть или изменить чужую полку")


def ensure_can_delete_from_catalog(user: UserRecord) -> None:
    if user.role != Role.ADMIN:
        raise PermissionDeniedError("Удалять книги из общего каталога может только администратор")


def ensure_can_manage_roles(user: UserRecord) -> None:
    if user.role != Role.ADMIN:
        raise PermissionDeniedError("Изменять роли пользователей может только администратор")


def ensure_can_view_history(user: UserRecord) -> None:
    if user.role != Role.ADMIN:
        raise PermissionDeniedError("Просмотр истории правок доступен только администратору")
