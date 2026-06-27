"""User profile: the GLOBAL proactive toggle + quiet hours + timezone (BUILD_SPEC.md §6 note)."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import get_current_user_id
from app.core.db import get_session
from app.models import schemas
from app.models.db import Profile

router = APIRouter(prefix="/profile", tags=["profile"])


async def _get_or_create(session: AsyncSession, user_id: str) -> Profile:
    uid = uuid.UUID(user_id)
    profile = (
        await session.execute(select(Profile).where(Profile.user_id == uid))
    ).scalar_one_or_none()
    if profile is None:
        profile = Profile(user_id=uid)
        session.add(profile)
        await session.commit()
        await session.refresh(profile)
    return profile


@router.get("", response_model=schemas.ProfileOut)
async def get_profile(
    user_id: str = Depends(get_current_user_id),
    session: AsyncSession = Depends(get_session),
) -> Profile:
    return await _get_or_create(session, user_id)


@router.put("", response_model=schemas.ProfileOut)
async def update_profile(
    body: schemas.ProfileUpdate,
    user_id: str = Depends(get_current_user_id),
    session: AsyncSession = Depends(get_session),
) -> Profile:
    profile = await _get_or_create(session, user_id)
    if body.proactive_enabled is not None:
        profile.proactive_enabled = body.proactive_enabled
    if body.quiet_hours_start is not None:
        profile.quiet_hours_start = body.quiet_hours_start
    if body.quiet_hours_end is not None:
        profile.quiet_hours_end = body.quiet_hours_end
    if body.timezone is not None:
        profile.timezone = body.timezone
    await session.commit()
    await session.refresh(profile)
    return profile
