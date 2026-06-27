"""Web-push subscription management (BUILD_SPEC.md §7.5)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, status
from sqlalchemy import delete as sa_delete
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import get_current_user_id
from app.core.config import settings
from app.core.db import get_session
from app.models import schemas
from app.models.db import PushSubscription

router = APIRouter(prefix="/push", tags=["push"])


@router.get("/vapid-public-key")
async def vapid_public_key() -> dict[str, str]:
    return {"key": settings.vapid_public_key}


@router.post("/subscribe", status_code=status.HTTP_201_CREATED)
async def subscribe(
    body: schemas.PushSubscribeRequest,
    user_id: str = Depends(get_current_user_id),
    session: AsyncSession = Depends(get_session),
) -> dict[str, str]:
    import uuid

    existing = (
        await session.execute(
            select(PushSubscription).where(PushSubscription.endpoint == body.endpoint)
        )
    ).scalar_one_or_none()
    if existing:
        existing.user_id = uuid.UUID(user_id)
        existing.p256dh = body.keys.p256dh
        existing.auth = body.keys.auth
    else:
        session.add(
            PushSubscription(
                user_id=uuid.UUID(user_id),
                endpoint=body.endpoint,
                p256dh=body.keys.p256dh,
                auth=body.keys.auth,
            )
        )
    await session.commit()
    return {"status": "subscribed"}


@router.delete("/subscribe", status_code=status.HTTP_204_NO_CONTENT)
async def unsubscribe(
    body: schemas.PushUnsubscribeRequest,
    user_id: str = Depends(get_current_user_id),
    session: AsyncSession = Depends(get_session),
) -> None:
    import uuid

    await session.execute(
        sa_delete(PushSubscription).where(
            PushSubscription.endpoint == body.endpoint,
            PushSubscription.user_id == uuid.UUID(user_id),
        )
    )
    await session.commit()
