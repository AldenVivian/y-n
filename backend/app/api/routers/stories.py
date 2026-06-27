"""Story endpoints (BUILD_SPEC.md §7.2). Interactive turns stream over SSE."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sse_starlette.sse import EventSourceResponse

from app.core.auth import get_current_user_id
from app.core.db import get_session
from app.models import schemas
from app.models.db import Character, Message, Story
from app.services import story_service

router = APIRouter(prefix="/stories", tags=["stories"])


def _thread_out(
    story: Story, characters: list[Character], messages: list[Message]
) -> schemas.ThreadOut:
    return schemas.ThreadOut(
        story=schemas.StoryOut.model_validate(story),
        characters=[schemas.CharacterOut.model_validate(c) for c in characters],
        messages=[schemas.MessageOut.model_validate(m) for m in messages],
    )


@router.post("", response_model=schemas.ThreadOut, status_code=status.HTTP_201_CREATED)
async def create_story(
    body: schemas.CreateStoryRequest,
    user_id: str = Depends(get_current_user_id),
    session: AsyncSession = Depends(get_session),
) -> schemas.ThreadOut:
    story, characters, messages = await story_service.create_story(
        session, user_id, body.premise, body.title
    )
    return _thread_out(story, characters, messages)


@router.get("", response_model=list[schemas.StorySummary])
async def list_stories(
    user_id: str = Depends(get_current_user_id),
    session: AsyncSession = Depends(get_session),
) -> list[Story]:
    return await story_service.list_stories(session, user_id)


@router.get("/{story_id}", response_model=schemas.ThreadOut)
async def get_story(
    story_id: uuid.UUID,
    user_id: str = Depends(get_current_user_id),
    session: AsyncSession = Depends(get_session),
) -> schemas.ThreadOut:
    result = await story_service.get_active_thread(session, story_id, user_id)
    if result is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="story not found")
    return _thread_out(*result)


@router.post("/{story_id}/messages")
async def send_message(
    story_id: uuid.UUID,
    body: schemas.SendMessageRequest,
    user_id: str = Depends(get_current_user_id),
    session: AsyncSession = Depends(get_session),
) -> EventSourceResponse:
    # Validate ownership before opening the stream so a 404 is a clean HTTP error.
    if await story_service.get_active_thread(session, story_id, user_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="story not found")
    return EventSourceResponse(story_service.stream_turn(story_id, user_id, body.content))


@router.post("/{story_id}/rewind", response_model=schemas.ThreadOut)
async def rewind(
    story_id: uuid.UUID,
    body: schemas.RewindRequest,
    user_id: str = Depends(get_current_user_id),
    session: AsyncSession = Depends(get_session),
) -> schemas.ThreadOut:
    try:
        result = await story_service.rewind(session, story_id, user_id, body.node_id)
    except story_service.InvalidNode as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    if result is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="story not found")
    return _thread_out(*result)


@router.post("/{story_id}/messages/{node_id}/regenerate")
async def regenerate(
    story_id: uuid.UUID,
    node_id: uuid.UUID,
    user_id: str = Depends(get_current_user_id),
    session: AsyncSession = Depends(get_session),
) -> EventSourceResponse:
    verdict = await story_service.validate_regen_target(session, story_id, user_id, node_id)
    if verdict == "notfound":
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="node not found")
    if verdict == "badnode":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="can only regenerate a reply node"
        )
    return EventSourceResponse(story_service.stream_regenerate(story_id, user_id, node_id))


@router.get("/{story_id}/branches", response_model=list[schemas.BranchPoint])
async def branches(
    story_id: uuid.UUID,
    user_id: str = Depends(get_current_user_id),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    result = await story_service.branch_points(session, story_id, user_id)
    if result is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="story not found")
    return result


@router.patch("/{story_id}/proactive", response_model=schemas.StoryOut)
async def set_proactive(
    story_id: uuid.UUID,
    body: schemas.ProactiveToggleRequest,
    user_id: str = Depends(get_current_user_id),
    session: AsyncSession = Depends(get_session),
) -> schemas.StoryOut:
    story = await story_service.set_proactive(session, story_id, user_id, body.enabled)
    if story is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="story not found")
    return schemas.StoryOut.model_validate(story)


@router.get("/{story_id}/export", response_model=schemas.StoryExport)
async def export_story(
    story_id: uuid.UUID,
    user_id: str = Depends(get_current_user_id),
    session: AsyncSession = Depends(get_session),
) -> schemas.StoryExport:
    result = await story_service.get_full_tree(session, story_id, user_id)
    if result is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="story not found")
    story, characters, messages = result
    return schemas.StoryExport(
        story=schemas.StoryOut.model_validate(story),
        characters=[schemas.CharacterOut.model_validate(c) for c in characters],
        messages=[schemas.MessageOut.model_validate(m) for m in messages],
    )
