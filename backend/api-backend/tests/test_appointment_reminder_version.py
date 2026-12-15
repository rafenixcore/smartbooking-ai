import asyncio
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from app.services import appointment_capacity, background_tasks


class _Scalars:
    def __init__(self, item):
        self.item = item

    def first(self):
        return self.item


class _Result:
    def __init__(self, item):
        self.item = item

    def scalars(self):
        return _Scalars(self.item)


class _AppointmentSession:
    def __init__(self, appointment):
        self.appointment = appointment

    async def execute(self, _statement):
        return _Result(self.appointment)

    async def get(self, _model, _business_id):
        return SimpleNamespace(timezone="America/Santo_Domingo")

    async def flush(self):
        pass

    def add(self, _item):
        pass


@pytest.mark.asyncio
async def test_rescheduling_advances_notice_version_without_marking_new_notice_sent(monkeypatch):
    appointment = SimpleNamespace(
        id=5,
        business_id=1,
        customer_id=7,
        service_id=3,
        date=datetime(2027, 1, 5, 14, tzinfo=timezone.utc),
        status="C",
        terms_source="new_agreed",
        operational_interval_confirmed=True,
        duration_minutes_snapshot=30,
        buffer_minutes_snapshot=0,
        reminder_24h_sent=True,
        reminder_2h_sent=True,
        reminder_version=1,
        reminder_sent_version=1,
    )
    session = _AppointmentSession(appointment)

    async def no_op(*_args, **_kwargs):
        return SimpleNamespace(duration_minutes=30, buffer_minutes=0)

    monkeypatch.setattr(appointment_capacity, "_lock_owner_for_business", no_op)
    monkeypatch.setattr(appointment_capacity, "_references", no_op)
    monkeypatch.setattr(appointment_capacity, "ensure_business_booking_enabled", no_op)
    monkeypatch.setattr(appointment_capacity, "_validate_booking_window", lambda *_: None)
    monkeypatch.setattr(appointment_capacity, "_assert_business_schedule", no_op)
    monkeypatch.setattr(appointment_capacity, "_assert_free", no_op)
    monkeypatch.setattr(appointment_capacity, "_set_occupancy", no_op)

    await appointment_capacity.update_appointment(
        session,
        owner_id=9,
        business_id=1,
        appointment_id=5,
        start_at=appointment.date + timedelta(days=2),
    )

    assert appointment.reminder_version == 2
    assert appointment.reminder_sent_version == 1
    assert appointment.reminder_24h_sent is False
    assert appointment.reminder_2h_sent is False


def test_reminder_job_runs_only_the_24_hour_pass(monkeypatch):
    class _EmptyResult:
        def all(self):
            return []

    class _Session:
        def __init__(self):
            self.executed = []

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return False

        async def execute(self, statement):
            self.executed.append(statement)
            return _EmptyResult()

    session = _Session()
    monkeypatch.setattr(background_tasks.db_service, "_upcoming_now", lambda: datetime.now(timezone.utc))
    monkeypatch.setattr(background_tasks, "AsyncSessionLocal", lambda: session)

    asyncio.run(background_tasks.process_appointment_reminders())

    assert len(session.executed) == 1
    assert "reminder_sent_version" in str(session.executed[0].whereclause)
