"""User management (admin only) and the static role -> permission matrix."""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import BadRequestError, ConflictError, NotFoundError
from app.core.security import hash_password
from app.models import User
from app.repositories.base import paginate
from app.repositories.repos import UserRepository
from app.services.audit_service import log_action

PERMISSIONS: dict[str, list[str]] = {
    "ADMIN": ["dashboard:view", "vehicles:read", "vehicles:write", "vehicles:delete", "transactions:read",
              "transactions:settle", "violations:read", "violations:create", "violations:pay", "violations:waive",
              "wallets:read", "wallets:recharge", "cameras:read", "cameras:write", "cameras:delete",
              "detections:simulate", "detections:ingest", "reports:generate", "analytics:view", "users:manage",
              "settings:write", "logs:view", "notifications:read"],
    "OPERATOR": ["dashboard:view", "vehicles:read", "transactions:read", "transactions:settle",
                 "violations:read", "violations:create", "violations:pay", "wallets:read", "wallets:recharge",
                 "cameras:read", "detections:simulate", "reports:generate", "analytics:view",
                 "notifications:read"],
}


def permissions_matrix() -> dict:
    """Role -> permissions plus a table form (permission x role booleans) for the UI."""
    all_perms = PERMISSIONS["ADMIN"]
    matrix = [{"permission": p, "ADMIN": p in PERMISSIONS["ADMIN"], "OPERATOR": p in PERMISSIONS["OPERATOR"]}
              for p in all_perms]
    return {"roles": list(PERMISSIONS), "permissions": PERMISSIONS, "matrix": matrix}


def list_users(db: Session, *, page: int, page_size: int, search: str | None, sort_by: str | None,
               sort_order: str, role: str | None) -> dict:
    stmt = select(User)
    if role:
        stmt = stmt.where(User.role == role.upper())
    return paginate(db, stmt, page=page, page_size=page_size, search=search,
                    search_columns=[User.full_name, User.username, User.email], sort_by=sort_by,
                    sort_order=sort_order, default_sort=User.id,
                    sortable={"full_name": User.full_name, "username": User.username, "role": User.role,
                              "created_at": User.created_at, "last_login": User.last_login, "id": User.id})


def _get(db: Session, user_id: int) -> User:
    u = UserRepository(db).get(user_id)
    if not u:
        raise NotFoundError("User not found")
    return u


def create_user(db: Session, data, actor_id: int, ip: str | None) -> User:
    """Create a staff account; username and e-mail must be unique."""
    repo = UserRepository(db)
    if repo.by_login(data.username) or repo.by_email(str(data.email)):
        raise ConflictError("Username or e-mail already exists")
    u = User(full_name=data.full_name, email=str(data.email).lower(), username=data.username.lower(),
             hashed_password=hash_password(data.password), role=str(data.role.value), phone=data.phone,
             is_active=True)
    repo.add(u)
    log_action(db, "USER_CREATE", "user", u.id, {"username": u.username, "role": u.role}, actor_id, ip)
    db.commit()
    return u


def update_user(db: Session, user_id: int, data, actor_id: int, ip: str | None) -> User:
    """Partial update; admins cannot demote or disable themselves (avoids lock-out)."""
    u = _get(db, user_id)
    changes = data.model_dump(exclude_unset=True)
    if u.id == actor_id and (changes.get("role") not in (None, u.role) or changes.get("is_active") is False):
        raise BadRequestError("You cannot change your own role or disable your own account")
    if "email" in changes and changes["email"]:
        other = UserRepository(db).by_email(str(changes["email"]))
        if other and other.id != u.id:
            raise ConflictError("E-mail already in use")
        u.email = str(changes["email"]).lower()
    for field in ("full_name", "phone", "is_active"):
        if field in changes and changes[field] is not None:
            setattr(u, field, changes[field])
    if changes.get("role"):
        u.role = str(changes["role"].value if hasattr(changes["role"], "value") else changes["role"])
    if changes.get("password"):
        u.hashed_password = hash_password(changes["password"])
    log_action(db, "USER_UPDATE", "user", u.id, {k: v for k, v in changes.items() if k != "password"}, actor_id, ip)
    db.commit()
    return u


def delete_user(db: Session, user_id: int, actor_id: int, ip: str | None) -> None:
    if user_id == actor_id:
        raise BadRequestError("You cannot delete your own account")
    u = _get(db, user_id)
    log_action(db, "USER_DELETE", "user", u.id, {"username": u.username}, actor_id, ip)
    db.delete(u)
    db.commit()


def toggle_active(db: Session, user_id: int, actor_id: int, ip: str | None) -> User:
    if user_id == actor_id:
        raise BadRequestError("You cannot disable your own account")
    u = _get(db, user_id)
    u.is_active = not u.is_active
    log_action(db, "USER_TOGGLE_ACTIVE", "user", u.id, {"is_active": u.is_active}, actor_id, ip)
    db.commit()
    return u
