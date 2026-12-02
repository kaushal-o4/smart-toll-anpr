"""Vehicle registry and tariff endpoints (operators read, admins write)."""
from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session

from app.api.deps import client_ip, get_db, page_params, require_admin, require_staff
from app.models import User
from app.schemas.common import Message, Page, PageParams
from app.schemas.vehicle import (BlacklistRequest, StolenRequest, VehicleCreate, VehicleOut, VehicleTypeOut,
                                 VehicleTypeUpdate, VehicleUpdate)
from app.services import vehicle_service

router = APIRouter(prefix="/vehicles", tags=["Vehicles"])
types_router = APIRouter(prefix="/vehicle-types", tags=["Vehicles"])


@router.get("", response_model=Page[VehicleOut], summary="List / search registered vehicles")
def list_vehicles(p: PageParams = Depends(page_params), vehicle_type: str | None = Query(None),
                  is_blacklisted: bool | None = Query(None), is_stolen: bool | None = Query(None),
                  db: Session = Depends(get_db), _: User = Depends(require_staff)):
    return vehicle_service.list_vehicles(db, **p.model_dump(), vehicle_type=vehicle_type,
                                         is_blacklisted=is_blacklisted, is_stolen=is_stolen)


@router.get("/by-number/{vehicle_number}", response_model=VehicleOut, summary="Find a vehicle by plate number")
def by_number(vehicle_number: str, db: Session = Depends(get_db), _: User = Depends(require_staff)):
    return vehicle_service.get_by_number(db, vehicle_number)


@router.get("/{vehicle_id}", response_model=VehicleOut, summary="Vehicle details")
def get_vehicle(vehicle_id: int, db: Session = Depends(get_db), _: User = Depends(require_staff)):
    return vehicle_service.get_vehicle(db, vehicle_id)


@router.post("", response_model=VehicleOut, status_code=status.HTTP_201_CREATED, summary="Register a vehicle (admin)")
def create_vehicle(body: VehicleCreate, request: Request, db: Session = Depends(get_db),
                   user: User = Depends(require_admin)):
    return vehicle_service.create_vehicle(db, body, user.id, client_ip(request))


@router.put("/{vehicle_id}", response_model=VehicleOut, summary="Update a vehicle (admin)")
def update_vehicle(vehicle_id: int, body: VehicleUpdate, request: Request, db: Session = Depends(get_db),
                   user: User = Depends(require_admin)):
    return vehicle_service.update_vehicle(db, vehicle_id, body, user.id, client_ip(request))


@router.delete("/{vehicle_id}", response_model=Message, summary="Delete a vehicle (admin)")
def delete_vehicle(vehicle_id: int, request: Request, db: Session = Depends(get_db),
                   user: User = Depends(require_admin)):
    vehicle_service.delete_vehicle(db, vehicle_id, user.id, client_ip(request))
    return {"message": "Vehicle deleted"}


@router.post("/{vehicle_id}/blacklist", response_model=VehicleOut, summary="Blacklist / un-blacklist (admin)")
def blacklist(vehicle_id: int, body: BlacklistRequest, request: Request, db: Session = Depends(get_db),
              user: User = Depends(require_admin)):
    return vehicle_service.set_flag(db, vehicle_id, "is_blacklisted", body.is_blacklisted, body.reason, user.id,
                                    client_ip(request))


@router.post("/{vehicle_id}/stolen", response_model=VehicleOut, summary="Mark / clear stolen (admin)")
def stolen(vehicle_id: int, body: StolenRequest, request: Request, db: Session = Depends(get_db),
           user: User = Depends(require_admin)):
    return vehicle_service.set_flag(db, vehicle_id, "is_stolen", body.is_stolen, body.reason, user.id,
                                    client_ip(request))


@types_router.get("", response_model=list[VehicleTypeOut], summary="Vehicle types and toll tariffs")
def list_types(db: Session = Depends(get_db), _: User = Depends(require_staff)):
    return vehicle_service.list_types(db)


@types_router.put("/{type_id}", response_model=VehicleTypeOut, summary="Change a toll tariff (admin)")
def update_type(type_id: int, body: VehicleTypeUpdate, request: Request, db: Session = Depends(get_db),
                user: User = Depends(require_admin)):
    return vehicle_service.update_type_toll(db, type_id, body.toll_amount, user.id, client_ip(request))
