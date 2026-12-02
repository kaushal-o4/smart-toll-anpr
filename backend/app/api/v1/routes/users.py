"""User management endpoints (admin only)."""
from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session

from app.api.deps import client_ip, get_db, page_params, require_admin, require_staff
from app.models import User
from app.schemas.auth import UserCreate, UserOut, UserUpdate
from app.schemas.common import Message, Page, PageParams
from app.schemas.misc import PermissionsMatrix
from app.services import user_service

router = APIRouter(prefix="/users", tags=["Users"])


@router.get("/permissions", response_model=PermissionsMatrix, summary="Role -> permissions matrix")
def permissions(_: User = Depends(require_staff)):
    return user_service.permissions_matrix()


@router.get("", response_model=Page[UserOut], summary="List users (admin)")
def list_users(p: PageParams = Depends(page_params), role: str | None = Query(None), db: Session = Depends(get_db),
               _: User = Depends(require_admin)):
    return user_service.list_users(db, **p.model_dump(), role=role)


@router.post("", response_model=UserOut, status_code=status.HTTP_201_CREATED, summary="Create a user (admin)")
def create_user(body: UserCreate, request: Request, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    return user_service.create_user(db, body, admin.id, client_ip(request))


@router.put("/{user_id}", response_model=UserOut, summary="Update a user (admin)")
def update_user(user_id: int, body: UserUpdate, request: Request, db: Session = Depends(get_db),
                admin: User = Depends(require_admin)):
    return user_service.update_user(db, user_id, body, admin.id, client_ip(request))


@router.delete("/{user_id}", response_model=Message, summary="Delete a user (admin, not yourself)")
def delete_user(user_id: int, request: Request, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    user_service.delete_user(db, user_id, admin.id, client_ip(request))
    return {"message": "User deleted"}


@router.post("/{user_id}/toggle-active", response_model=UserOut, summary="Enable / disable a user (admin)")
def toggle_active(user_id: int, request: Request, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    return user_service.toggle_active(db, user_id, admin.id, client_ip(request))
