# chat/schemas.py
# Pydantic request/response validation models for chat orchestration.
# Defines ChatMessageRequest, ChatCreateResponse, ChatContinueResponse,
# ChatHistoryItem, MessageItem, and ChatDetailResponse schemas.

from pydantic import BaseModel, Field
from datetime import datetime
from typing import Literal


class ChatMessageRequest(BaseModel):
    message: str = Field(..., min_length=1)


class ChatCreateResponse(BaseModel):
    thread_id: str
    title: str
    agent_response: str


class ChatContinueResponse(BaseModel):
    agent_response: str


class ChatHistoryItem(BaseModel):
    thread_id: str
    title: str
    created_at: datetime


class MessageItem(BaseModel):
    sender: Literal["user", "agent"]
    text: str
    timestamp: datetime


class ChatDetailResponse(BaseModel):
    thread_id: str
    title: str
    created_at: datetime
    messages: list[MessageItem]
