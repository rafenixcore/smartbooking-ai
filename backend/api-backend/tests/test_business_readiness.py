from datetime import datetime, timezone

import pytest

from app.api.businesses import get_business_readiness
from app.schemas import BusinessReadinessOut


class _Owner:
    id = 7
    travel_minutes = 0


class _Business:
    id = 12
    owner_id = 7
    name = "Consultorio Centro"
    phone_number = "8095550000"
    is_active = True
    onboarding_completed_at = datetime(2026, 1, 1, tzinfo=timezone.utc)


class _Binding:
    phone_number_id = "phone-1"
    waba_id = "waba-1"
    updated_at = datetime(2026, 1, 1, tzinfo=timezone.utc)


class _Db:
    def __init__(self, event_id):
        self.values = iter([_Business(), 1, 1, 0, 1, _Binding(), event_id])
        self.statements = []

    async def scalar(self, _statement):
        self.statements.append(_statement)
        return next(self.values)

    async def get(self, model, _id):
        return _Owner()


@pytest.mark.asyncio
async def test_readiness_separates_manual_setup_from_proven_whatsapp_exchange():
    result = await get_business_readiness(12, db=_Db(None), current_owner=_Owner())
    result = BusinessReadinessOut.model_validate(result).model_dump()

    assert result["ready_for_manual_appointments"] is True
    assert result["whatsapp_configured"] is True
    assert result["whatsapp_verified"] is False
    assert result["ready_for_whatsapp_appointments"] is False
    assert any("conversación de prueba" in item for item in result["whatsapp_blockers"])


@pytest.mark.asyncio
async def test_readiness_requires_real_inbound_and_successful_outbound_event():
    db = _Db(92)
    result = await get_business_readiness(12, db=db, current_owner=_Owner())
    result = BusinessReadinessOut.model_validate(result).model_dump()

    assert result["ready_for_manual_appointments"] is True
    assert result["ready_for_whatsapp_appointments"] is True
    proof_query = str(db.statements[-1])
    assert "inbound_channel_events.created_at >" in proof_query
    assert "inbound_channel_events.send_status =" in proof_query
    assert "inbound_channel_events.provider_response_id IS NOT NULL" in proof_query
