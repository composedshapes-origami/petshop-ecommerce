"""A customer's saved addresses (R13). Area names come from the provider, by ID (D10)."""

import uuid

from sqlalchemy import func, update
from sqlmodel import col, select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.core.errors import AppError
from app.integrations.shipping import ShippingProvider
from app.models.base import utcnow
from app.models.orders import Address
from app.schemas.cart import AddressIn
from app.services import shipping as shipping_service

MAX_ADDRESSES = 20


async def list_addresses(session: AsyncSession, user_id: uuid.UUID) -> list[Address]:
    return list(
        (
            await session.exec(
                select(Address)
                .where(Address.user_id == user_id)
                .order_by(col(Address.is_default).desc(), col(Address.created_at))
            )
        ).all()
    )


async def get_address(session: AsyncSession, user_id: uuid.UUID, address_id: uuid.UUID) -> Address:
    a = await session.get(Address, address_id)
    if a is None or a.user_id != user_id:
        raise AppError("NOT_FOUND", "Alamat tidak ditemukan.", 404)
    return a


async def fill(
    session: AsyncSession, provider: ShippingProvider, address: Address, body: AddressIn
) -> Address:
    """Copies the form onto `address`, with area names from the provider. Not added or flushed."""
    province, city, district = await shipping_service.resolve_area(
        session, provider, body.province_id, body.city_id, body.district_id
    )
    for k, v in body.model_dump(exclude={"is_default"}).items():
        setattr(address, k, v)
    address.province, address.city, address.district = province.name, city.name, district.name
    return address


async def _only_default(session: AsyncSession, user_id: uuid.UUID, keep: uuid.UUID) -> None:
    await session.exec(  # pyright: ignore[reportCallIssue, reportArgumentType]
        update(Address)
        .where(col(Address.user_id) == user_id, col(Address.id) != keep)
        .values(is_default=False)
    )


async def create(
    session: AsyncSession, provider: ShippingProvider, user_id: uuid.UUID, body: AddressIn
) -> Address:
    """Flush only: checkout saves a new address inside its own transaction."""
    count = (
        await session.exec(
            select(func.count()).select_from(Address).where(Address.user_id == user_id)
        )
    ).one()
    if count >= MAX_ADDRESSES:
        raise AppError(
            "TOO_MANY_ADDRESSES", f"Maksimal {MAX_ADDRESSES} alamat. Hapus yang tidak dipakai.", 409
        )
    address = await fill(
        session,
        provider,
        Address(
            user_id=user_id,
            recipient="",
            phone="",
            province="",
            city="",
            district="",
            postal_code="",
            street="",
        ),
        body,
    )
    address.is_default = body.is_default or count == 0
    session.add(address)
    await session.flush()
    if address.is_default:
        await _only_default(session, user_id, address.id)
    return address


async def update_address(
    session: AsyncSession, provider: ShippingProvider, address: Address, body: AddressIn
) -> Address:
    await fill(session, provider, address, body)
    if body.is_default:
        address.is_default = True
        await _only_default(session, address.user_id, address.id)
    address.updated_at = utcnow()
    await session.flush()
    return address


async def delete_address(session: AsyncSession, address: Address) -> None:
    was_default, user_id = address.is_default, address.user_id
    await session.delete(address)
    await session.flush()
    if was_default:
        nxt = (
            await session.exec(
                select(Address).where(Address.user_id == user_id).order_by(col(Address.created_at))
            )
        ).first()
        if nxt:
            nxt.is_default = True
            await session.flush()


def snapshot(
    address: Address | AddressIn, names: tuple[str, str, str] | None = None
) -> dict[str, str]:
    """What the order keeps (R13): fixed at checkout, later edits don't change it."""
    if isinstance(address, Address):
        province, city, district = address.province, address.city, address.district
    else:
        assert names is not None
        province, city, district = names
    return {
        "recipient": address.recipient,
        "phone": address.phone,
        "province": province,
        "city": city,
        "district": district,
        "district_id": address.district_id or "",
        "postal_code": address.postal_code,
        "street": address.street,
        "notes": address.notes,
    }
