# chat/routes.py
# FastAPI route handlers for chat orchestration endpoints.

import uuid
from datetime import datetime

from fastapi import APIRouter, Depends

from auth.dependencies import get_current_user
from auth.models import User
from chat.schemas import (
    ChatMessageRequest,
    ChatCreateResponse,
    ChatContinueResponse,
    ChatHistoryItem,
    ChatDetailResponse,
    MessageItem,
)
from chat.service import (
    chats_collection,
    generate_title,
    invoke_agent,
    verify_thread_ownership,
)

router = APIRouter(tags=["chat"])


@router.get("/api/chats")
async def get_chats(current_user: User = Depends(get_current_user)):
    """Fetch sidebar chat history for the logged-in user."""
    cursor = chats_collection.find(
        {"user_id": current_user.id, "is_active": True},
        {"thread_id": 1, "title": 1, "created_at": 1, "_id": 0},
    ).sort("created_at", -1)

    chats = []
    for doc in cursor:
        chats.append(
            ChatHistoryItem(
                thread_id=doc["thread_id"],
                title=doc["title"],
                created_at=doc["created_at"],
            )
        )
    return chats


@router.post("/api/chat")
async def create_chat(
    data: ChatMessageRequest, current_user: User = Depends(get_current_user)
):
    """Initialize a new stateful chat session."""
    # Generate unique thread_id
    thread_id = str(uuid.uuid4())

    # Generate title from user's message
    title = generate_title(data.message)

    # Create MongoDB document
    now = datetime.utcnow()
    chat_doc = {
        "thread_id": thread_id,
        "user_id": current_user.id,
        "title": title,
        "created_at": now,
        "updated_at": now,
        "is_active": True,
        "messages": [],
    }
    chats_collection.insert_one(chat_doc)

    # Invoke LangGraph engine
    agent_response = await invoke_agent(data.message, thread_id)

    # Append user and agent messages
    user_msg = {"sender": "user", "text": data.message, "timestamp": now}
    agent_msg = {
        "sender": "agent",
        "text": agent_response,
        "timestamp": datetime.utcnow(),
    }
    chats_collection.update_one(
        {"thread_id": thread_id},
        {"$push": {"messages": {"$each": [user_msg, agent_msg]}}},
    )

    return ChatCreateResponse(
        thread_id=thread_id, title=title, agent_response=agent_response
    )


@router.post("/api/chat/{thread_id}")
async def continue_chat(
    thread_id: str,
    data: ChatMessageRequest,
    current_user: User = Depends(get_current_user),
):
    """Continue a running historical conversation turn."""
    # Verify ownership
    verify_thread_ownership(thread_id, current_user.id)

    # Invoke LangGraph engine
    agent_response = await invoke_agent(data.message, thread_id)

    # Append messages and update timestamp
    now = datetime.utcnow()
    user_msg = {"sender": "user", "text": data.message, "timestamp": now}
    agent_msg = {
        "sender": "agent",
        "text": agent_response,
        "timestamp": datetime.utcnow(),
    }
    chats_collection.update_one(
        {"thread_id": thread_id},
        {
            "$push": {"messages": {"$each": [user_msg, agent_msg]}},
            "$set": {"updated_at": datetime.utcnow()},
        },
    )

    return ChatContinueResponse(agent_response=agent_response)


@router.get("/api/chat/{thread_id}")
async def get_chat_detail(
    thread_id: str, current_user: User = Depends(get_current_user)
):
    """Reload a conversation - returns thread metadata and full message history."""
    # Verify ownership
    chat = verify_thread_ownership(thread_id, current_user.id)

    # Build response with metadata and messages
    messages = [
        MessageItem(
            sender=msg["sender"], text=msg["text"], timestamp=msg["timestamp"]
        )
        for msg in chat.get("messages", [])
    ]

    return ChatDetailResponse(
        thread_id=chat["thread_id"],
        title=chat["title"],
        created_at=chat["created_at"],
        messages=messages,
    )


@router.delete("/api/chat/{thread_id}")
async def delete_chat(
    thread_id: str, current_user: User = Depends(get_current_user)
):
    """Soft-delete a chat by setting is_active to False."""
    # Verify ownership
    verify_thread_ownership(thread_id, current_user.id)

    # Soft delete - set is_active to False
    chats_collection.update_one(
        {"thread_id": thread_id},
        {"$set": {"is_active": False, "updated_at": datetime.utcnow()}},
    )

    return {"message": "Chat deleted successfully"}
