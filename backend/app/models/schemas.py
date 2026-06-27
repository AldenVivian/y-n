"""Pydantic request/response schemas for the API."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


# ---- Requests ----
class CreateStoryRequest(BaseModel):
    premise: str = Field(min_length=1, max_length=2000)
    title: str | None = Field(default=None, max_length=200)


class SendMessageRequest(BaseModel):
    content: str = Field(min_length=1, max_length=4000)


class RewindRequest(BaseModel):
    node_id: uuid.UUID


class ProactiveToggleRequest(BaseModel):
    enabled: bool


class PushKeys(BaseModel):
    p256dh: str
    auth: str


class PushSubscribeRequest(BaseModel):
    endpoint: str
    keys: PushKeys


class PushUnsubscribeRequest(BaseModel):
    endpoint: str


class ProfileUpdate(BaseModel):
    proactive_enabled: bool | None = None
    quiet_hours_start: int | None = Field(default=None, ge=0, le=23)
    quiet_hours_end: int | None = Field(default=None, ge=0, le=23)
    timezone: str | None = None


class ProfileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    user_id: uuid.UUID
    proactive_enabled: bool
    quiet_hours_start: int | None
    quiet_hours_end: int | None
    timezone: str


# ---- Responses ----
class CharacterOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    name: str
    persona: str
    avatar_seed: str | None = None


class MessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    parent_id: uuid.UUID | None
    sender: str
    character_id: uuid.UUID | None
    content: str
    is_proactive: bool
    state_snapshot: dict
    created_at: datetime


class StoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    title: str
    premise: str
    current_node_id: uuid.UUID | None
    created_at: datetime
    proactive_enabled: bool
    is_mature: bool
    model: str
    open_threads: list = Field(default_factory=list)


class StorySummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    title: str
    created_at: datetime
    current_node_id: uuid.UUID | None


class ThreadOut(BaseModel):
    story: StoryOut
    characters: list[CharacterOut]
    messages: list[MessageOut]


class BranchPoint(BaseModel):
    node_id: uuid.UUID
    child_count: int


class StoryExport(BaseModel):
    story: StoryOut
    characters: list[CharacterOut]
    messages: list[MessageOut]  # the ENTIRE tree, not just the active thread
