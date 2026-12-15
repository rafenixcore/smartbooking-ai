from datetime import datetime, timezone
from typing import List

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

from app.config import config
from app.core.database import get_db
from app.core.dependencies import get_current_owner, require_owned_operational_business
from app.models import Appointment, Business, BusinessMembership, InboundChannelEvent, Owner, OwnerWhatsAppBinding, ScheduleRule, Service
from app.schemas import (
    BusinessCreate,
    BusinessOut,
    BusinessPage,
    BusinessReadinessOut,
    BusinessUpdate,
    OwnerTravelMarginOut,
    OwnerTravelMarginUpdate,
    OwnerTelegramActivationOut,
    TelegramActivationOut,
    TelegramUnlinkOut,
)
from app.services.owner_channel_service import (
    deactivate_owner_telegram_binding,
    get_owner_telegram_activation_snapshot,
)
from app.services.appointment_capacity import preview_owner_travel_conflicts
from app.services.telegram_link_service import (
    clear_business_telegram_bindings,
    get_telegram_activation_snapshot,
    rotate_invite_token,
)

router = APIRouter()

_ONBOARDING_FIELDS = {"name", "phone_number", "category", "description", "address", "latitude", "longitude", "timezone"}


def _required_profile(name: str, phone_number: str) -> tuple[str, str]:
    name = (name or "").strip()
    phone_number = (phone_number or "").strip()
    if not name or not phone_number:
        raise HTTPException(status_code=422, detail="Nombre y teléfono del negocio son obligatorios")
    return name, phone_number


def _is_duplicate_business_phone(exc: IntegrityError) -> bool:
    constraint_name = getattr(getattr(exc.orig, "diag", None), "constraint_name", None)
    if constraint_name == "businesses_phone_number_key":
        return True
    return "businesses.phone_number" in str(exc.orig).lower()


@router.get("/owner/travel-margin", response_model=OwnerTravelMarginOut)
async def get_owner_travel_margin(
    db: AsyncSession = Depends(get_db),
    current_owner: Owner = Depends(get_current_owner),
):
    owner = await db.get(Owner, current_owner.id)
    if owner is None:
        raise HTTPException(status_code=404, detail="Dueño no encontrado")
    return {"travel_minutes": owner.travel_minutes}


@router.patch("/owner/travel-margin", response_model=OwnerTravelMarginOut)
async def update_owner_travel_margin(
    margin_in: OwnerTravelMarginUpdate,
    db: AsyncSession = Depends(get_db),
    current_owner: Owner = Depends(get_current_owner),
):
    owner = await db.scalar(
        select(Owner).where(Owner.id == current_owner.id).with_for_update()
    )
    if owner is None:
        raise HTTPException(status_code=404, detail="Dueño no encontrado")
    active_business_count = await db.scalar(
        select(func.count(Business.id)).where(
            Business.owner_id == owner.id,
            Business.is_active.is_(True),
            Business.onboarding_completed_at.is_not(None),
        )
    )
    new_margin = margin_in.travel_minutes
    if int(active_business_count or 0) > 1 and new_margin is None:
        raise HTTPException(
            status_code=409,
            detail="El tiempo de traslado es obligatorio mientras tengas más de un negocio activo.",
        )
    old_margin = owner.travel_minutes
    if new_margin is not None and (old_margin is None or new_margin > old_margin):
        conflicts, count = await preview_owner_travel_conflicts(db, owner.id, new_margin)
        if count:
            await db.rollback()
            raise HTTPException(
                status_code=409,
                detail={
                    "reason": "travel_margin_conflicts",
                    "message": "El nuevo margen afecta citas futuras. Resuelve esos horarios antes de cambiarlo.",
                    "requested_travel_minutes": new_margin,
                    "affected_pair_count": count,
                    "affected_pairs": conflicts,
                },
            )
    owner.travel_minutes = new_margin
    await db.commit()
    return {"travel_minutes": owner.travel_minutes}

@router.post("/", response_model=BusinessOut, status_code=status.HTTP_201_CREATED)
async def create_business(business_in: BusinessCreate, db: AsyncSession = Depends(get_db), current_owner: Owner = Depends(get_current_owner)):
    if "is_active" in business_in.model_fields_set:
        raise HTTPException(status_code=403, detail="El estado del negocio solo lo gestiona la plataforma")
    name, phone_number = _required_profile(business_in.name, business_in.phone_number)
    new_business = Business(
        **(business_in.model_dump() | {"name": name, "phone_number": phone_number, "is_active": True}),
        owner_id=current_owner.id,
        onboarding_completed_at=datetime.now(timezone.utc),
    )
    db.add(new_business)
    try:
        await db.flush()
        db.add(BusinessMembership(
            business_id=new_business.id,
            user_id=current_owner.id,
            role="owner",
            is_active=True,
        ))
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        if _is_duplicate_business_phone(exc):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Este teléfono ya está en uso por otro negocio. Usa otro teléfono de contacto.",
            ) from exc
        raise
    await db.refresh(new_business)
    return new_business

@router.patch("/{business_id}", response_model=BusinessOut)
async def update_business(business_id: int, business_in: BusinessUpdate, db: AsyncSession = Depends(get_db), current_owner: Owner = Depends(get_current_owner)):
    result = await db.execute(select(Business).filter(Business.id == business_id, Business.owner_id == current_owner.id))
    business = result.scalars().first()
    if not business:
        raise HTTPException(status_code=404, detail="Business not found")
    if not business.is_active:
        raise HTTPException(status_code=403, detail="El negocio está suspendido")

    update_data = business_in.model_dump(exclude_unset=True)
    address_decisions = update_data.pop("address_appointment_decisions", None)
    effective_min_notice = update_data.get(
        "min_booking_notice_minutes", business.min_booking_notice_minutes
    )
    effective_max_days = update_data.get(
        "max_booking_advance_days", business.max_booking_advance_days
    )
    if (
        effective_min_notice is not None
        and effective_max_days is not None
        and int(effective_min_notice) > int(effective_max_days) * 24 * 60
    ):
        raise HTTPException(
            status_code=422,
            detail="La antelación mínima no puede superar el máximo de días configurado.",
        )
    if "is_active" in update_data:
        raise HTTPException(status_code=403, detail="El estado del negocio solo lo gestiona la plataforma")
    requested_address = update_data.get("address", business.address)
    if "address" in update_data and requested_address != business.address:
        # Serialize against appointment creation, which takes the same owner row lock.
        await db.scalar(select(Owner).where(Owner.id == current_owner.id).with_for_update())
        await db.refresh(business)
        requested_address = update_data.get("address", business.address)
        affected_result = await db.execute(
            select(Appointment)
            .where(
                Appointment.business_id == business.id,
                Appointment.status.in_(["P", "C"]),
                Appointment.date >= datetime.now(timezone.utc),
            )
            .order_by(Appointment.date.asc())
            .with_for_update()
        )
        affected = affected_result.scalars().all()
        if affected and address_decisions is None:
            await db.rollback()
            raise HTTPException(
                status_code=409,
                detail={
                    "reason": "address_review_required",
                    "message": "Revisa cada cita futura antes de cambiar la dirección.",
                    "appointments": [
                        {
                            "id": item.id,
                            "date": item.date.isoformat(),
                            "service_name": item.service_name_snapshot,
                            "address": item.location_address_snapshot,
                            "location_source": item.location_source,
                        }
                        for item in affected
                    ],
                },
            )
        if affected:
            active_ids = {item.id for item in affected}
            submitted = {int(key): value for key, value in address_decisions.items()}
            if set(submitted) != active_ids:
                await db.rollback()
                raise HTTPException(
                    status_code=409,
                    detail={
                        "reason": "address_review_required",
                        "message": "La lista de citas cambió. Revisa nuevamente cada cita.",
                        "appointments": [
                            {
                                "id": item.id,
                                "date": item.date.isoformat(),
                                "service_name": item.service_name_snapshot,
                                "address": item.location_address_snapshot,
                                "location_source": item.location_source,
                            }
                            for item in affected
                        ],
                    },
                )
            for item in affected:
                choice = submitted[item.id]
                if item.location_source == "legacy_unknown":
                    allowed = {"use_new_address", "keep_unverified"}
                else:
                    allowed = {"keep_previous", "use_new_address"}
                if choice not in allowed:
                    await db.rollback()
                    raise HTTPException(status_code=422, detail=f"La decisión de ubicación para la cita {item.id} no es válida")
                if choice == "use_new_address":
                    item.location_address_snapshot = requested_address
                    item.location_source = "owner_updated"
    if (
        "timezone" in update_data
        and business.onboarding_completed_at is not None
        and update_data["timezone"] != business.timezone
    ):
        future_appointments = await db.execute(
            select(Appointment.id)
            .filter(
                Appointment.business_id == business.id,
                Appointment.status.in_(["P", "C", "pending", "confirmed"]),
                Appointment.date >= datetime.now(timezone.utc),
            )
            .limit(1)
        )
        if future_appointments.scalars().first() is not None:
            raise HTTPException(
                status_code=409,
                detail=(
                    "No se puede cambiar la zona horaria mientras existan citas futuras activas. "
                    "Revisa y resuelve esas citas antes de volver a intentarlo."
                ),
            )
    if business.onboarding_completed_at is None and not set(update_data).issubset(_ONBOARDING_FIELDS):
        raise HTTPException(status_code=403, detail="Completa el alta del negocio antes de configurar el canal")
    name, phone_number = _required_profile(
        update_data.get("name", business.name),
        update_data.get("phone_number", business.phone_number),
    )
    update_data.update(name=name, phone_number=phone_number)
    for key, value in update_data.items():
        setattr(business, key, value)
    if business.onboarding_completed_at is None:
        business.onboarding_completed_at = datetime.now(timezone.utc)

    try:
        await db.commit()
    except IntegrityError:
        # El Phone Number ID es único: otro negocio ya tiene ese número registrado.
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Ese número de WhatsApp ya está registrado a otro negocio",
        )
    await db.refresh(business)
    return business

@router.get("/", response_model=BusinessPage)
async def get_businesses(
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=100),
    q: str | None = Query(default=None, max_length=100),
    is_active: bool | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
    current_owner: Owner = Depends(get_current_owner),
):
    query = select(Business).filter(Business.owner_id == current_owner.id)
    count_query = select(func.count(Business.id)).filter(Business.owner_id == current_owner.id)
    if is_active is not None:
        query = query.filter(Business.is_active.is_(is_active))
        count_query = count_query.filter(Business.is_active.is_(is_active))
    if q and q.strip():
        pattern = f"%{q.strip()}%"
        query = query.filter(Business.name.ilike(pattern))
        count_query = count_query.filter(Business.name.ilike(pattern))
    total = int(await db.scalar(count_query) or 0)
    result = await db.execute(query.order_by(Business.id.asc()).offset(offset).limit(limit))
    return {"items": result.scalars().all(), "total": total, "offset": offset, "limit": limit}

@router.get("/{business_id}", response_model=BusinessOut)
async def get_business(business_id: int, db: AsyncSession = Depends(get_db), current_owner: Owner = Depends(get_current_owner)):
    result = await db.execute(select(Business).filter(Business.id == business_id, Business.owner_id == current_owner.id))
    business = result.scalars().first()
    if not business:
        raise HTTPException(status_code=404, detail="Business not found")
    if not business.is_active:
        raise HTTPException(status_code=403, detail="El negocio está suspendido")
    return business


@router.get("/{business_id}/readiness", response_model=BusinessReadinessOut)
async def get_business_readiness(
    business_id: int,
    db: AsyncSession = Depends(get_db),
    current_owner: Owner = Depends(get_current_owner),
):
    business = await db.scalar(select(Business).where(
        Business.id == business_id, Business.owner_id == current_owner.id,
    ))
    if business is None:
        raise HTTPException(status_code=404, detail="Business not found")
    owner = await db.get(Owner, current_owner.id)
    active_business_count = int(await db.scalar(select(func.count(Business.id)).where(
        Business.owner_id == current_owner.id,
        Business.is_active.is_(True),
        Business.onboarding_completed_at.is_not(None),
    )) or 0)
    active_service_count = int(await db.scalar(select(func.count(Service.id)).where(
        Service.business_id == business_id, Service.is_active.is_(True),
    )) or 0)
    unconfigured_service_count = int(await db.scalar(select(func.count(Service.id)).where(
        Service.business_id == business_id, Service.is_active.is_(True),
        Service.buffer_configured.is_(False),
    )) or 0)
    available_schedule_count = int(await db.scalar(select(func.count(ScheduleRule.id)).where(
        ScheduleRule.business_id == business_id,
        ScheduleRule.is_available.is_(True),
        ScheduleRule.start_time < ScheduleRule.end_time,
    )) or 0)
    profile_ready = bool(business.onboarding_completed_at and business.name.strip() and business.phone_number.strip())
    business_active = bool(business.is_active)
    catalog_ready = active_service_count > 0 and unconfigured_service_count == 0
    schedule_ready = available_schedule_count > 0
    travel_ready = active_business_count <= 1 or owner.travel_minutes is not None
    binding = await db.scalar(select(OwnerWhatsAppBinding).where(
        OwnerWhatsAppBinding.owner_id == current_owner.id,
    ))
    whatsapp_configured = binding is not None and bool(binding.phone_number_id and binding.waba_id)
    whatsapp_verified = False
    if whatsapp_configured:
        whatsapp_verified = bool(await db.scalar(select(InboundChannelEvent.id).where(
            InboundChannelEvent.channel == "whatsapp",
            InboundChannelEvent.owner_id == current_owner.id,
            InboundChannelEvent.business_id == business_id,
            InboundChannelEvent.phone_number_id == binding.phone_number_id,
            InboundChannelEvent.created_at > binding.updated_at,
            InboundChannelEvent.status == "completed",
            InboundChannelEvent.send_status == "sent",
            InboundChannelEvent.provider_response_id.is_not(None),
        ).limit(1)))
    blockers = []
    if not profile_ready: blockers.append("Completa el perfil del negocio")
    if not business_active: blockers.append("El negocio está suspendido; solicita su reactivación a la plataforma")
    if not catalog_ready: blockers.append("Activa al menos un servicio y elige su tiempo de preparación")
    if not schedule_ready: blockers.append("Configura al menos un horario semanal disponible")
    if not travel_ready: blockers.append("Configura el tiempo de traslado entre negocios")
    whatsapp_blockers = list(blockers)
    if not whatsapp_configured: whatsapp_blockers.append("Vincula el número de WhatsApp del dueño")
    if whatsapp_configured and not whatsapp_verified:
        whatsapp_blockers.append("Completa una conversación de prueba de entrada y salida con este negocio")
    manual_ready = business_active and not blockers
    return {
        "business_id": business_id,
        "business_active": business_active,
        "profile_ready": profile_ready,
        "catalog_ready": catalog_ready,
        "schedule_ready": schedule_ready,
        "travel_ready": travel_ready,
        "whatsapp_configured": whatsapp_configured,
        "whatsapp_verified": whatsapp_verified,
        "ready_for_manual_appointments": manual_ready,
        "ready_for_whatsapp_appointments": manual_ready and whatsapp_configured and whatsapp_verified,
        "manual_blockers": blockers,
        "whatsapp_blockers": whatsapp_blockers,
    }


@router.get("/{business_id}/telegram", response_model=TelegramActivationOut, dependencies=[Depends(require_owned_operational_business)])
async def get_telegram_activation(
    business_id: int,
    db: AsyncSession = Depends(get_db),
    current_owner: Owner = Depends(get_current_owner),
):
    if not config.TELEGRAM_ENABLED:
        raise HTTPException(status_code=410, detail="Telegram está temporalmente desactivado")
    result = await db.execute(
        select(Business).filter(Business.id == business_id, Business.owner_id == current_owner.id)
    )
    business = result.scalars().first()
    if not business:
        raise HTTPException(status_code=404, detail="Business not found")

    snap = await get_telegram_activation_snapshot(business_id)
    if not snap or not snap.get("invite_token"):
        raise HTTPException(status_code=500, detail="No se pudo generar el enlace de Telegram")

    token = snap["invite_token"]
    bot = config.TELEGRAM_BOT_USERNAME or ""
    deep = f"https://t.me/{bot}?start={token}" if bot else ""

    return TelegramActivationOut(
        deep_link=deep,
        invite_token=token,
        bot_username=bot,
        has_first_contact=bool(snap.get("has_first_contact")),
        active_binding_count=int(snap.get("active_binding_count") or 0),
    )


@router.get("/{business_id}/owner-telegram", response_model=OwnerTelegramActivationOut, dependencies=[Depends(require_owned_operational_business)])
async def get_owner_telegram_activation(
    business_id: int,
    db: AsyncSession = Depends(get_db),
    current_owner: Owner = Depends(get_current_owner),
):
    if not config.TELEGRAM_ENABLED:
        raise HTTPException(status_code=410, detail="Telegram está temporalmente desactivado")
    result = await db.execute(
        select(Business).filter(Business.id == business_id, Business.owner_id == current_owner.id)
    )
    business = result.scalars().first()
    if not business:
        raise HTTPException(status_code=404, detail="Business not found")

    snap = await get_owner_telegram_activation_snapshot(
        owner_id=current_owner.id,
        business_id=business_id,
    )
    if not snap:
        raise HTTPException(status_code=404, detail="Business not found")
    if snap.get("status") == "requires_support":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "Tu cuenta tiene múltiples negocios heredados. "
                "Contacta soporte para resolver el negocio activo antes de activar el canal del dueño."
            ),
        )
    if snap.get("status") != "ok":
        raise HTTPException(status_code=500, detail="No se pudo generar el enlace del dueño")

    bot = config.TELEGRAM_BOT_USERNAME or ""
    payload = snap["payload"]
    deep = f"https://t.me/{bot}?start={payload}" if bot else ""

    return OwnerTelegramActivationOut(
        deep_link=deep,
        activation_token=snap["activation_token"],
        payload=payload,
        bot_username=bot,
        has_active_binding=bool(snap.get("has_active_binding")),
        activation_expires_at=snap["activation_expires_at"],
    )


@router.delete("/{business_id}/owner-telegram", status_code=status.HTTP_204_NO_CONTENT, dependencies=[Depends(require_owned_operational_business)])
async def unlink_owner_telegram(
    business_id: int,
    db: AsyncSession = Depends(get_db),
    current_owner: Owner = Depends(get_current_owner),
):
    if not config.TELEGRAM_ENABLED:
        raise HTTPException(status_code=410, detail="Telegram está temporalmente desactivado")
    result = await db.execute(
        select(Business).filter(Business.id == business_id, Business.owner_id == current_owner.id)
    )
    if not result.scalars().first():
        raise HTTPException(status_code=404, detail="Business not found")

    await deactivate_owner_telegram_binding(
        owner_id=current_owner.id,
        business_id=business_id,
    )
    return None


@router.delete("/{business_id}/telegram/bindings", response_model=TelegramUnlinkOut, dependencies=[Depends(require_owned_operational_business)])
async def unlink_customer_telegram_bindings(
    business_id: int,
    db: AsyncSession = Depends(get_db),
    current_owner: Owner = Depends(get_current_owner),
):
    if not config.TELEGRAM_ENABLED:
        raise HTTPException(status_code=410, detail="Telegram está temporalmente desactivado")
    result = await db.execute(
        select(Business).filter(Business.id == business_id, Business.owner_id == current_owner.id)
    )
    if not result.scalars().first():
        raise HTTPException(status_code=404, detail="Business not found")

    count = await clear_business_telegram_bindings(business_id)
    return TelegramUnlinkOut(unlinked_count=count)


@router.post("/{business_id}/telegram/rotate-invite", response_model=TelegramActivationOut, dependencies=[Depends(require_owned_operational_business)])
async def rotate_telegram_invite(
    business_id: int,
    db: AsyncSession = Depends(get_db),
    current_owner: Owner = Depends(get_current_owner),
):
    if not config.TELEGRAM_ENABLED:
        raise HTTPException(status_code=410, detail="Telegram está temporalmente desactivado")
    result = await db.execute(
        select(Business).filter(Business.id == business_id, Business.owner_id == current_owner.id)
    )
    business = result.scalars().first()
    if not business:
        raise HTTPException(status_code=404, detail="Business not found")

    new_token = await rotate_invite_token(business_id)
    if not new_token:
        raise HTTPException(status_code=500, detail="No se pudo rotar el token")

    snap = await get_telegram_activation_snapshot(business_id)
    bot = config.TELEGRAM_BOT_USERNAME or ""
    deep = f"https://t.me/{bot}?start={new_token}" if bot else ""

    return TelegramActivationOut(
        deep_link=deep,
        invite_token=new_token,
        bot_username=bot,
        has_first_contact=bool(snap and snap.get("has_first_contact")),
        active_binding_count=int((snap or {}).get("active_binding_count") or 0),
    )
