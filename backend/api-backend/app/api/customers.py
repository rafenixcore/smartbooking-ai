from typing import List
from fastapi import APIRouter, Body, Depends, HTTPException, Query, status
from sqlalchemy import func, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

from app.core.database import get_db
from app.core.dependencies import get_current_owner, require_owned_operational_business
from app.models import Appointment, Business, Customer, CustomerMergeEvent, Owner, WaitlistEntry
from app.schemas import CustomerCreate, CustomerMergeRequest, CustomerOut, CustomerPage
from app.utils.channel_phone import normalize_channel_phone, normalized_channel_phone_sql

router = APIRouter(dependencies=[Depends(require_owned_operational_business)])


def _normalized_customer_phone(value: str) -> str:
    normalized = normalize_channel_phone(value)
    if not normalized or len(normalized) > 32:
        raise HTTPException(status_code=422, detail="El teléfono no tiene un formato válido")
    return normalized


async def _lock_business(db: AsyncSession, business_id: int) -> None:
    await db.execute(
        select(Business.id).where(Business.id == business_id).with_for_update()
    )


async def _phone_matches(
    db: AsyncSession,
    business_id: int,
    normalized_phone: str,
    *,
    exclude_customer_id: int | None = None,
) -> list[Customer]:
    query = select(Customer).where(
        Customer.business_id == business_id,
        Customer.is_active.is_(True),
        normalized_channel_phone_sql(Customer.phone_number) == normalized_phone,
    )
    if exclude_customer_id is not None:
        query = query.where(Customer.id != exclude_customer_id)
    return (await db.execute(query.order_by(Customer.id.asc()))).scalars().all()


def _duplicate_phone_error(candidates: list[Customer]) -> HTTPException:
    return HTTPException(
        status_code=409,
        detail={
            "reason": "duplicate_customer_phone",
            "message": "Ya existen fichas activas con este teléfono. Revisa y únelas antes de continuar.",
            "candidates": [
                {"id": row.id, "name": row.name, "phone_number": row.phone_number}
                for row in candidates
            ],
        },
    )

@router.post("/{business_id}/customers", response_model=CustomerOut, status_code=status.HTTP_201_CREATED)
async def create_customer(business_id: int, customer_in: CustomerCreate, db: AsyncSession = Depends(get_db)):
    # The business row lock serializes duplicate checks across manual and channel writes.
    await _lock_business(db, business_id)
    normalized_phone = _normalized_customer_phone(customer_in.phone_number)
    duplicates = await _phone_matches(db, business_id, normalized_phone)
    if duplicates:
        raise _duplicate_phone_error(duplicates)
    new_customer = Customer(
        name=customer_in.name,
        phone_number=normalized_phone,
        business_id=business_id,
    )
    db.add(new_customer)
    await db.commit()
    await db.refresh(new_customer)
    return new_customer

@router.get("/{business_id}/customers", response_model=CustomerPage)
async def get_customers(
    business_id: int,
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=100),
    q: str | None = Query(default=None, max_length=100),
    is_active: bool | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
    current_owner: Owner = Depends(get_current_owner),
):
    # Verify business belongs to owner
    result = await db.execute(select(Business).filter(Business.id == business_id, Business.owner_id == current_owner.id))
    if not result.scalars().first():
        raise HTTPException(status_code=404, detail="Business not found or unauthorized")
        
    query = select(Customer).filter(Customer.business_id == business_id)
    count_query = select(func.count(Customer.id)).filter(Customer.business_id == business_id)
    if is_active is not None:
        query = query.filter(Customer.is_active.is_(is_active))
        count_query = count_query.filter(Customer.is_active.is_(is_active))
    if q and q.strip():
        pattern = f"%{q.strip()}%"
        search = (Customer.name.ilike(pattern) | Customer.phone_number.ilike(pattern))
        query = query.filter(search)
        count_query = count_query.filter(search)
    total = int(await db.scalar(count_query) or 0)
    result = await db.execute(query.order_by(Customer.id.asc()).offset(offset).limit(limit))
    return {"items": result.scalars().all(), "total": total, "offset": offset, "limit": limit}


@router.get("/{business_id}/customers/{customer_id}", response_model=CustomerOut)
async def get_customer(
    business_id: int,
    customer_id: int,
    db: AsyncSession = Depends(get_db),
    current_owner: Owner = Depends(get_current_owner),
):
    result = await db.execute(
        select(Business).filter(Business.id == business_id, Business.owner_id == current_owner.id)
    )
    if not result.scalars().first():
        raise HTTPException(status_code=404, detail="Business not found or unauthorized")

    result = await db.execute(
        select(Customer).filter(Customer.id == customer_id, Customer.business_id == business_id)
    )
    customer = result.scalars().first()
    if not customer:
        raise HTTPException(status_code=404, detail="Customer not found")
    return customer


@router.patch("/{business_id}/customers/{customer_id}", response_model=CustomerOut)
async def update_customer(
    business_id: int,
    customer_id: int,
    customer_in: dict = Body(...),
    db: AsyncSession = Depends(get_db),
    current_owner: Owner = Depends(get_current_owner),
):
    await _lock_business(db, business_id)
    result = await db.execute(
        select(Business).filter(Business.id == business_id, Business.owner_id == current_owner.id)
    )
    if not result.scalars().first():
        raise HTTPException(status_code=404, detail="Business not found or unauthorized")

    result = await db.execute(
        select(Customer).filter(Customer.id == customer_id, Customer.business_id == business_id)
    )
    customer = result.scalars().first()
    if not customer:
        raise HTTPException(status_code=404, detail="Customer not found")

    # Keep unknown UI fields ignored (email/notes/is_active) for backward compatibility.
    if "name" in customer_in:
        customer.name = customer_in["name"]
    requested_phone = customer_in.get("phone_number", customer_in.get("phone"))
    if requested_phone is not None:
        normalized_phone = _normalized_customer_phone(str(requested_phone))
        duplicates = await _phone_matches(
            db,
            business_id,
            normalized_phone,
            exclude_customer_id=customer.id,
        )
        if duplicates:
            raise _duplicate_phone_error([customer, *duplicates])
        customer.phone_number = normalized_phone
    if "is_active" in customer_in:
        if not isinstance(customer_in["is_active"], bool):
            raise HTTPException(status_code=422, detail="is_active must be a boolean")
        customer.is_active = customer_in["is_active"]

    if customer_in.get("is_active") is True and requested_phone is None:
        duplicates = await _phone_matches(
            db,
            business_id,
            normalize_channel_phone(customer.phone_number),
            exclude_customer_id=customer.id,
        )
        if duplicates:
            raise _duplicate_phone_error([customer, *duplicates])

    await db.commit()
    await db.refresh(customer)
    return customer


@router.post("/{business_id}/customers/merge")
async def merge_customers(
    business_id: int,
    merge_in: CustomerMergeRequest,
    db: AsyncSession = Depends(get_db),
    current_owner: Owner = Depends(get_current_owner),
):
    """Explicitly merge all active duplicate rows into the owner's chosen primary record."""
    await _lock_business(db, business_id)
    ids = sorted(set([merge_in.primary_customer_id, *merge_in.duplicate_customer_ids]))
    if merge_in.primary_customer_id in merge_in.duplicate_customer_ids:
        raise HTTPException(status_code=422, detail="La ficha principal no puede repetirse como duplicada")
    rows = (await db.execute(
        select(Customer)
        .where(Customer.business_id == business_id, Customer.id.in_(ids))
        .order_by(Customer.id.asc())
        .with_for_update()
    )).scalars().all()
    by_id = {row.id: row for row in rows}
    if set(by_id) != set(ids) or any(not row.is_active for row in rows):
        raise HTTPException(status_code=404, detail="Una o más fichas no están disponibles en este negocio")

    primary = by_id[merge_in.primary_customer_id]
    normalized_phone = normalize_channel_phone(primary.phone_number)
    if not normalized_phone or any(
        normalize_channel_phone(by_id[item].phone_number) != normalized_phone
        for item in merge_in.duplicate_customer_ids
    ):
        raise HTTPException(status_code=409, detail="Solo se pueden unir fichas del mismo teléfono normalizado")

    # Require the complete active duplicate group so no competing record remains hidden.
    matches = await _phone_matches(db, business_id, normalized_phone)
    if {row.id for row in matches} != set(ids):
        raise HTTPException(status_code=409, detail={
            "reason": "duplicate_customer_group_changed",
            "message": "Las fichas cambiaron. Recarga la lista y revisa el grupo completo.",
            "candidates": [
                {"id": row.id, "name": row.name, "phone_number": row.phone_number}
                for row in matches
            ],
        })

    primary_name_before = primary.name
    primary.phone_number = normalized_phone
    if merge_in.primary_name is not None and merge_in.primary_name.strip():
        primary.name = merge_in.primary_name.strip()
    moved_appointments = 0
    moved_waitlist = 0
    for source_id in merge_in.duplicate_customer_ids:
        source = by_id[source_id]
        appointment_ids = (await db.execute(
            select(Appointment.id).where(
                Appointment.business_id == business_id,
                Appointment.customer_id == source_id,
            ).order_by(Appointment.id.asc())
        )).scalars().all()
        waitlist_ids = (await db.execute(
            select(WaitlistEntry.id).where(
                WaitlistEntry.business_id == business_id,
                WaitlistEntry.customer_id == source_id,
            ).order_by(WaitlistEntry.id.asc())
        )).scalars().all()
        if appointment_ids:
            await db.execute(
                update(Appointment)
                .where(Appointment.business_id == business_id, Appointment.id.in_(appointment_ids))
                .values(customer_id=primary.id)
            )
        if waitlist_ids:
            await db.execute(
                update(WaitlistEntry)
                .where(WaitlistEntry.business_id == business_id, WaitlistEntry.id.in_(waitlist_ids))
                .values(customer_id=primary.id)
            )
        source.is_active = False
        db.add(CustomerMergeEvent(
            business_id=business_id,
            owner_id=current_owner.id,
            primary_customer_id=primary.id,
            source_customer_id=source.id,
            primary_name_before=primary_name_before,
            primary_name_after=primary.name,
            source_name_snapshot=source.name,
            source_phone_snapshot=source.phone_number,
            moved_appointment_ids=list(appointment_ids),
            moved_waitlist_ids=list(waitlist_ids),
        ))
        moved_appointments += len(appointment_ids)
        moved_waitlist += len(waitlist_ids)

    await db.commit()
    await db.refresh(primary)
    return {
        "primary_customer": CustomerOut.model_validate(primary).model_dump(),
        "archived_customer_ids": merge_in.duplicate_customer_ids,
        "appointments_moved": moved_appointments,
        "waitlist_entries_moved": moved_waitlist,
    }


@router.delete("/{business_id}/customers/{customer_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_customer(
    business_id: int,
    customer_id: int,
    db: AsyncSession = Depends(get_db),
    current_owner: Owner = Depends(get_current_owner),
):
    result = await db.execute(
        select(Business).filter(Business.id == business_id, Business.owner_id == current_owner.id)
    )
    if not result.scalars().first():
        raise HTTPException(status_code=404, detail="Business not found or unauthorized")

    result = await db.execute(
        select(Customer).filter(Customer.id == customer_id, Customer.business_id == business_id)
    )
    customer = result.scalars().first()
    if not customer:
        raise HTTPException(status_code=404, detail="Customer not found")

    # The ordinary remove action is archival: historical appointments retain
    # their customer relation and can still render the original identity.
    customer.is_active = False
    await db.commit()
    return None
