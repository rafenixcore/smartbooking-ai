import pytest
from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError

from app.api.businesses import create_business, get_businesses
from app.models import Business, BusinessMembership
from app.schemas import BusinessCreate


class _ScalarResult:
    def __init__(self, value):
        self.value = value

    def first(self):
        return self.value

    def all(self):
        return self.value


class _ExecuteResult:
    def __init__(self, value):
        self.value = value

    def scalars(self):
        return _ScalarResult(self.value)


class _FakeOwner:
    id = 7


class _FakeDb:
    def __init__(self, existing_business_id=None):
        self.existing_business_id = existing_business_id
        self.added = []
        self.committed = False
        self.refreshed = False

    async def execute(self, *_args, **_kwargs):
        return _ExecuteResult(self.existing_business_id)

    def add(self, item):
        self.added.append(item)

    async def flush(self):
        self.added[0].id = 99

    async def commit(self):
        self.committed = True

    async def refresh(self, item):
        self.refreshed = True
        item.id = 99


def _business_payload():
    return BusinessCreate(
        name="Negocio Demo",
        phone_number="8095551111",
        address="Calle 1",
    )


@pytest.mark.asyncio
async def test_create_business_allowed_when_owner_has_no_business():
    db = _FakeDb(existing_business_id=None)

    created = await create_business(_business_payload(), db=db, current_owner=_FakeOwner())

    assert created.owner_id == _FakeOwner.id
    assert db.added[0] is created
    assert isinstance(db.added[1], BusinessMembership)
    assert db.added[1].business_id == created.id
    assert db.added[1].user_id == _FakeOwner.id
    assert db.added[1].role == "owner"
    assert db.added[1].is_active is True
    assert db.committed is True
    assert db.refreshed is True


@pytest.mark.asyncio
async def test_owner_can_create_multiple_businesses():
    db = _FakeDb(existing_business_id=1)

    created = await create_business(_business_payload(), db=db, current_owner=_FakeOwner())

    assert created.owner_id == _FakeOwner.id
    assert db.added[0] is created
    assert db.committed is True


@pytest.mark.asyncio
async def test_duplicate_business_phone_returns_actionable_conflict():
    class _DuplicatePhoneDb(_FakeDb):
        async def flush(self):
            error = RuntimeError("duplicate key")
            error.diag = type("Diagnostic", (), {"constraint_name": "businesses_phone_number_key"})()
            raise IntegrityError("INSERT INTO businesses", {}, error)

        async def rollback(self):
            self.rolled_back = True

    db = _DuplicatePhoneDb()

    with pytest.raises(HTTPException) as caught:
        await create_business(_business_payload(), db=db, current_owner=_FakeOwner())

    assert caught.value.status_code == 409
    assert "teléfono" in caught.value.detail.lower()
    assert "otro negocio" in caught.value.detail.lower()
    assert db.rolled_back is True


def test_public_business_phone_is_not_globally_unique():
    assert Business.__table__.c.phone_number.unique is not True


@pytest.mark.asyncio
async def test_business_list_is_paginated_and_preserves_suspension_status():
    active = Business(id=1, name="Clínica Centro", phone_number="8095551111", is_active=True)
    suspended = Business(id=2, name="Consultorio Norte", phone_number="8095551111", is_active=False)

    class _BusinessListDb:
        def __init__(self):
            self.calls = 0

        async def execute(self, *_args, **_kwargs):
            self.calls += 1
            return _ExecuteResult([suspended] if self.calls == 1 else None)

        async def scalar(self, *_args, **_kwargs):
            return 2

    result = await get_businesses(db=_BusinessListDb(), current_owner=_FakeOwner(), offset=1, limit=1, q=None)

    assert [(business.id, business.is_active) for business in result["items"]] == [(2, False)]
    assert result["total"] == 2
    assert result["offset"] == 1
    assert result["limit"] == 1


def test_new_business_has_no_sector_category_default():
    business = BusinessCreate(name="Estudio de ejemplo", phone_number="8095551111")

    assert business.category is None


def test_business_database_column_has_no_sector_category_default():
    assert Business.__table__.c.category.default is None
    assert Business.__table__.c.category.nullable is True


def test_business_create_schema_preserves_explicit_legacy_category():
    business = BusinessCreate(
        name="Estudio de ejemplo",
        phone_number="8095551111",
        category="beauty_salon",
    )

    assert business.category == "beauty_salon"
