from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator
from typing import Optional, List
from datetime import date, datetime, time
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

# --- Token Schemas ---
class Token(BaseModel):
    access: str = Field(alias="access_token")
    refresh: str
    user: "OwnerOut"

    model_config = ConfigDict(populate_by_name=True)

class TokenData(BaseModel):
    email: Optional[str] = None

# --- Owner Schemas ---
class OwnerBase(BaseModel):
    name: str
    # str (no EmailStr): dominios de demo tipo .test / .local son rechazados por
    # email-validator al serializar Owner en /auth/token y rompen el login con 500.
    email: str
    phone: Optional[str] = None

class OwnerOut(OwnerBase):
    # Los dueños invitados solo definen contraseña; completan el nombre durante
    # el onboarding inicial del negocio.
    name: Optional[str] = None
    id: int
    email_verified: bool = False
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class VerifyEmailBody(BaseModel):
    token: str


class RefreshTokenBody(BaseModel):
    refresh: str


class RefreshTokenResponse(BaseModel):
    access_token: str
    refresh: str
    token_type: str = "bearer"


class ResendVerificationBody(BaseModel):
    email: EmailStr


class OwnerInvitationCreate(BaseModel):
    email: EmailStr


class OwnerInvitationOut(BaseModel):
    id: int
    email: str
    status: str
    delivery_status: str
    expires_at: datetime
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class OwnerInvitationListOut(BaseModel):
    items: List[OwnerInvitationOut]
    total: int
    offset: int
    limit: int


class OwnerInvitationAccept(BaseModel):
    token: str = Field(min_length=1, max_length=256)
    password: str = Field(min_length=12, max_length=72)


class OwnerInvitationPreviewRequest(BaseModel):
    token: str = Field(min_length=1, max_length=256)


class OwnerInvitationPreviewOut(BaseModel):
    email: str
    expires_at: datetime

    model_config = ConfigDict(from_attributes=True)

# --- Business Schemas ---
class BusinessBase(BaseModel):
    name: str
    phone_number: str
    category: Optional[str] = None
    description: Optional[str] = None
    address: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    timezone: str = "America/Santo_Domingo"
    min_booking_notice_minutes: Optional[int] = Field(default=None, ge=0)
    max_booking_advance_days: Optional[int] = Field(default=None, gt=0)
    appointment_start_increment_minutes: int = Field(default=15, ge=1)
    is_active: bool = True
    daily_notification_enabled: bool = True
    config_json: Optional[dict] = None
    model_config = ConfigDict(extra="forbid")

    @field_validator("timezone")
    @classmethod
    def validate_business_timezone(cls, value: str) -> str:
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, TypeError) as exc:
            raise ValueError("Selecciona una zona horaria IANA válida") from exc
        return value

class BusinessCreate(BusinessBase):
    pass

class BusinessUpdate(BaseModel):
    name: Optional[str] = None
    phone_number: Optional[str] = None
    category: Optional[str] = None
    description: Optional[str] = None
    address: Optional[str] = None
    address_appointment_decisions: Optional[dict[int, str]] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    timezone: Optional[str] = None
    min_booking_notice_minutes: Optional[int] = Field(default=None, ge=0)
    max_booking_advance_days: Optional[int] = Field(default=None, gt=0)
    appointment_start_increment_minutes: Optional[int] = Field(default=None, ge=1)
    is_active: Optional[bool] = None
    daily_notification_enabled: Optional[bool] = None
    config_json: Optional[dict] = None
    model_config = ConfigDict(extra="forbid")

    @field_validator("timezone")
    @classmethod
    def validate_business_timezone(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return value
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, TypeError) as exc:
            raise ValueError("Selecciona una zona horaria IANA válida") from exc
        return value

class BusinessOut(BusinessBase):
    id: int
    owner_id: int
    onboarding_completed_at: Optional[datetime] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class BusinessPage(BaseModel):
    items: list[BusinessOut]
    total: int
    offset: int
    limit: int


class BusinessReadinessOut(BaseModel):
    business_id: int
    business_active: bool
    profile_ready: bool
    catalog_ready: bool
    schedule_ready: bool
    travel_ready: bool
    whatsapp_configured: bool
    whatsapp_verified: bool
    ready_for_manual_appointments: bool
    ready_for_whatsapp_appointments: bool
    manual_blockers: list[str]
    whatsapp_blockers: list[str]


class OwnerTravelMarginUpdate(BaseModel):
    travel_minutes: Optional[int] = Field(..., ge=0)


class OwnerTravelMarginOut(BaseModel):
    travel_minutes: Optional[int] = None


class TelegramActivationOut(BaseModel):
    deep_link: str
    invite_token: str
    bot_username: str
    has_first_contact: bool
    active_binding_count: int = 0


class TelegramUnlinkOut(BaseModel):
    unlinked_count: int


class OwnerTelegramActivationOut(BaseModel):
    deep_link: str
    activation_token: str
    payload: str
    bot_username: str
    has_active_binding: bool
    activation_expires_at: datetime

# --- Schedule Schemas ---
class ScheduleRuleBase(BaseModel):
    day_of_week: int
    start_time: time
    end_time: time
    is_available: bool = True

class ScheduleRuleCreate(ScheduleRuleBase):
    confirm_conflicts: bool = False

class ScheduleRuleOut(ScheduleRuleBase):
    id: int
    business_id: int
    
    model_config = ConfigDict(from_attributes=True)


class ScheduleExceptionBase(BaseModel):
    date: date
    type: str
    all_day: bool = True
    start_time: Optional[time] = None
    end_time: Optional[time] = None
    reason: Optional[str] = None


class ScheduleExceptionAppointmentDecision(BaseModel):
    appointment_id: int = Field(gt=0)
    action: str
    new_start: Optional[datetime] = None
    manual_contact_confirmed: bool = False

    @field_validator("action")
    @classmethod
    def validate_exception_appointment_action(cls, value: str) -> str:
        if value not in {"keep", "cancel", "reschedule"}:
            raise ValueError("action must be keep, cancel, or reschedule")
        return value

    @field_validator("new_start", mode="before")
    @classmethod
    def require_zoned_reschedule_instant(cls, value):
        if value is None:
            return value
        from app.services.temporal import parse_aware_datetime

        return parse_aware_datetime(value)


class ScheduleExceptionCreate(ScheduleExceptionBase):
    confirm_conflicts: bool = False
    appointment_decisions: List[ScheduleExceptionAppointmentDecision] = Field(default_factory=list)


class ScheduleExceptionUpdate(BaseModel):
    date: Optional[date] = None
    type: Optional[str] = None
    all_day: Optional[bool] = None
    start_time: Optional[time] = None
    end_time: Optional[time] = None
    reason: Optional[str] = None


class ScheduleExceptionRestore(BaseModel):
    reason: Optional[str] = None


class ScheduleExceptionOut(ScheduleExceptionBase):
    id: int
    business_id: int
    created_at: datetime
    resolution_json: Optional[dict] = None
    updated_at: datetime
    deleted_at: Optional[datetime] = None
    deleted_by: Optional[int] = None

    model_config = ConfigDict(from_attributes=True)

# --- TimeBlock Schemas ---
class TimeBlockBase(BaseModel):
    start_at: datetime
    end_at: datetime
    reason: Optional[str] = None

class TimeBlockCreate(TimeBlockBase):
    @field_validator("start_at", "end_at", mode="before")
    @classmethod
    def require_zoned_block_instant(cls, value):
        from app.services.temporal import parse_aware_datetime

        return parse_aware_datetime(value)

    @model_validator(mode="after")
    def validate_order(self):
        if self.start_at >= self.end_at:
            raise ValueError("El fin del bloqueo debe ser posterior al inicio")
        return self

class TimeBlockOut(TimeBlockBase):
    id: int
    business_id: int
    
    model_config = ConfigDict(from_attributes=True)

# --- Service Schemas ---
class ServiceBase(BaseModel):
    name: str
    description: Optional[str] = None
    duration_minutes: int
    buffer_minutes: int = Field(..., ge=0, le=120)
    price: float = 0.0
    is_active: bool = True

class ServiceCreate(ServiceBase):
    pass

class ServiceOut(ServiceBase):
    id: int
    business_id: int
    buffer_configured: bool = False
    
    model_config = ConfigDict(from_attributes=True)

# --- Customer Schemas ---
class CustomerBase(BaseModel):
    name: Optional[str] = None
    phone_number: str

class CustomerCreate(CustomerBase):
    pass

class CustomerMergeRequest(BaseModel):
    primary_customer_id: int = Field(gt=0)
    duplicate_customer_ids: List[int] = Field(default_factory=list)
    primary_name: Optional[str] = Field(default=None, max_length=200)

    @field_validator("duplicate_customer_ids")
    @classmethod
    def validate_merge_ids(cls, values: List[int]) -> List[int]:
        if any(value <= 0 for value in values) or len(set(values)) != len(values):
            raise ValueError("Los clientes a unir deben ser IDs positivos y únicos")
        return values

class CustomerOut(CustomerBase):
    id: int
    business_id: int
    is_active: bool = True
    
    model_config = ConfigDict(from_attributes=True)


class CustomerPage(BaseModel):
    items: list[CustomerOut]
    total: int
    offset: int
    limit: int

# --- Appointment Schemas ---
class AppointmentBase(BaseModel):
    date: datetime
    status: str = "P" # P: Pending, C: Confirmed, A: Canceled, D: Done
    
class AppointmentCreate(AppointmentBase):
    service_id: int
    customer_id: int

    @field_validator("date", mode="before")
    @classmethod
    def require_zoned_appointment_instant(cls, value):
        from app.services.temporal import parse_aware_datetime

        return parse_aware_datetime(value)

class LegacyAppointmentIntervalReview(BaseModel):
    duration_minutes: int = Field(gt=0, le=480)
    buffer_minutes: int = Field(ge=0, le=120)

class AppointmentOut(AppointmentBase):
    id: int
    business_id: int
    service_id: int
    customer_id: int
    reminder_24h_sent: bool
    reminder_2h_sent: bool
    created_at: datetime
    service_name_snapshot: Optional[str] = None
    duration_minutes_snapshot: Optional[int] = None
    buffer_minutes_snapshot: Optional[int] = None
    price_snapshot: Optional[float] = None
    terms_source: str = "legacy_unknown"
    location_address_snapshot: Optional[str] = None
    location_source: str = "legacy_unknown"
    operational_interval_confirmed: bool = False
    customer: Optional[dict] = None
    service: Optional[dict] = None
    
    model_config = ConfigDict(from_attributes=True)


class AppointmentPage(BaseModel):
    items: list[AppointmentOut]
    total: int
    offset: int
    limit: int

# --- Availability Schemas ---
class AvailableSlot(BaseModel):
    start_time: str
    start_datetime: str
    end_datetime: str
    is_preferred: bool

class AvailabilityResponse(BaseModel):
    date: str
    service_id: int
    service_name: str
    available_slots: list[AvailableSlot]
