# Design Document: Chat Orchestration

## Overview

This design describes the implementation of Chat Orchestration endpoints for the DBA Agent FastAPI application. The system connects authenticated users to a MongoDB-backed chat persistence layer and invokes the LangGraph compiled graph for AI-powered database assistance conversations.

## Architecture

### Component Diagram

```
┌─────────────────────────────────────────────────────────────┐
│                      FastAPI Application                      │
│                                                              │
│  ┌──────────────┐    ┌──────────────────┐                   │
│  │  Auth Layer  │───▶│   Chat Router    │                   │
│  │(JWT Verify)  │    │ (chat/routes.py) │                   │
│  └──────────────┘    └────────┬─────────┘                   │
│                               │                              │
│                      ┌────────▼─────────┐                   │
│                      │  Chat Service    │                   │
│                      │(chat/service.py) │                   │
│                      └───┬────────┬─────┘                   │
│                          │        │                          │
│              ┌───────────▼┐  ┌────▼──────────┐              │
│              │  MongoDB   │  │  LangGraph    │              │
│              │ (chat_db)  │  │  (agent.py)   │              │
│              └────────────┘  └───────────────┘              │
└─────────────────────────────────────────────────────────────┘
```

### File Structure

```
DBA-agent/
├── chat/
│   ├── __init__.py
│   ├── routes.py        # FastAPI router with endpoint definitions
│   ├── schemas.py       # Pydantic request/response models
│   └── service.py       # Business logic: MongoDB ops, LangGraph invocation, title generation
├── main.py              # Updated to include chat router
└── agent.py             # Existing LangGraph graph (imported as `graph`)
```

## Components and Interfaces

### chat/service.py — Chat Service

The core business logic module responsible for MongoDB operations, LangGraph invocation, and title generation.

**Interfaces:**
- `generate_title(user_message: str) -> str`: Calls OpenAI API to produce a 50-70 character descriptive title from the user's first message.
- `invoke_agent(message: str, thread_id: str) -> str`: Invokes the LangGraph compiled graph with the user message and thread configuration, returns the agent's response text.
- `verify_thread_ownership(thread_id: str, user_id: int) -> dict`: Looks up a chat document by thread_id and validates that it belongs to the given user_id. Raises HTTP 404 if not found, HTTP 403 if ownership mismatch.
- `create_chat(user_id: int, message: str) -> dict`: Generates a new thread_id, creates a title, inserts the chat document, invokes the agent, appends messages, and returns the response payload.
- `continue_chat(thread_id: str, user_id: int, message: str) -> str`: Verifies ownership, invokes the agent, appends messages, updates timestamps, and returns the agent response.
- `get_chat_history(user_id: int) -> list[dict]`: Queries all chats for a user, returning thread_id, title, and created_at sorted by newest first.
- `get_chat_messages(thread_id: str, user_id: int) -> dict`: Verifies ownership and returns thread_id, title, created_at, and the full messages array for a chat.

**Dependencies:** pymongo, openai, agent.py (LangGraph graph)

### chat/routes.py — Chat Router

The FastAPI router module that defines HTTP endpoints and wires authentication.

**Interfaces:**
- `GET /api/chats` → Returns list of `ChatHistoryItem` for the authenticated user.
- `POST /api/chat` → Accepts `ChatMessageRequest`, returns `ChatCreateResponse`.
- `POST /api/chat/{thread_id}` → Accepts `ChatMessageRequest`, returns `ChatContinueResponse`.
- `GET /api/chat/{thread_id}` → Returns `ChatDetailResponse` containing thread_id, title, created_at, and list of `MessageItem`.

All endpoints depend on `get_current_user` (JWT authentication).

### chat/schemas.py — Pydantic Models

Defines request/response schemas for API validation and documentation.

**Models:**
- `ChatMessageRequest`: `{ message: str }`
- `ChatCreateResponse`: `{ thread_id: str, title: str, agent_response: str }`
- `ChatContinueResponse`: `{ agent_response: str }`
- `ChatHistoryItem`: `{ thread_id: str, title: str, created_at: datetime }`
- `ChatDetailResponse`: `{ thread_id: str, title: str, created_at: datetime, messages: list[MessageItem] }`
- `MessageItem`: `{ sender: str, text: str, timestamp: datetime }`

## Data Models

### MongoDB `chats` Collection Schema

```json
{
  "thread_id": "string (UUIDv4, max 100 chars, unique index)",
  "user_id": "integer",
  "title": "string (max 100 chars)",
  "created_at": "datetime (ISO 8601)",
  "updated_at": "datetime (ISO 8601)",
  "messages": [
    {
      "sender": "string ('user' | 'agent')",
      "text": "string",
      "timestamp": "datetime (ISO 8601)"
    }
  ]
}
```

**Indexes:**
- Unique index on `thread_id`
- Query pattern index on `user_id` (for listing user's chats)

### Pydantic Models (chat/schemas.py)

```python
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

class ChatDetailResponse(BaseModel):
    thread_id: str
    title: str
    created_at: datetime
    messages: list["MessageItem"]

class MessageItem(BaseModel):
    sender: Literal["user", "agent"]
    text: str
    timestamp: datetime
```

## Detailed Design

### 1. MongoDB Connection and Collection Setup (chat/service.py)

A module-level pymongo client connects to MongoDB using `MONGODB_URI` and targets the `chat_db` database. The `chats` collection is accessed from this database, and a unique index is ensured on `thread_id` at module initialization.

```python
import os
from pymongo import MongoClient

MONGODB_URI = os.getenv("MONGODB_URI", "mongodb://localhost:27017/")
mongo_client = MongoClient(MONGODB_URI)
db = mongo_client["chat_db"]
chats_collection = db["chats"]
chats_collection.create_index("thread_id", unique=True)
```

### 2. Pydantic Schemas (chat/schemas.py)

Request and response models for type safety and API documentation:

- `ChatMessageRequest`: Validates incoming `{"message": "text"}` payloads
- `ChatCreateResponse`: Returns `thread_id`, `title`, `agent_response`
- `ChatContinueResponse`: Returns `agent_response`
- `ChatHistoryItem`: Returns `thread_id`, `title`, `created_at`
- `ChatDetailResponse`: Returns `thread_id`, `title`, `created_at`, `messages: list[MessageItem]`
- `MessageItem`: Returns `sender`, `text`, `timestamp`

### 3. Title Generation (chat/service.py)

Uses the OpenAI API directly (via `openai` package) to generate a concise 50-70 character title from the user's first message. The prompt instructs the model to produce exactly one title line within the character bounds.

```python
from openai import OpenAI

openai_client = OpenAI()

def generate_title(user_message: str) -> str:
    response = openai_client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            {"role": "system", "content": "Generate a descriptive title (50-70 characters) for a chat that starts with the following message. Return ONLY the title, nothing else."},
            {"role": "user", "content": user_message}
        ],
        max_tokens=50,
        temperature=0.7
    )
    title = response.choices[0].message.content.strip()
    return title[:100]  # Hard limit enforcement
```

### 4. LangGraph Invocation (chat/service.py)

The compiled graph is imported from `agent.py` (where it's named `app`) and aliased as `graph`. Invocation uses `ainvoke` with the thread_id in the configurable dict. The agent response is extracted from the last message's content in the returned state.

```python
from agent import app as graph

async def invoke_agent(message: str, thread_id: str) -> str:
    result = await graph.ainvoke(
        {"messages": [("human", message)]},
        config={"configurable": {"thread_id": thread_id}}
    )
    return result["messages"][-1].content
```

### 5. Chat Router Endpoints (chat/routes.py)

All endpoints use `Depends(get_current_user)` for authentication. The router is mounted with no prefix (endpoints define their full paths).

#### GET /api/chats
- Queries `chats_collection` with `{"user_id": user.id}`
- Projects only `thread_id`, `title`, `created_at`
- Sorts by `created_at` descending
- Returns list of `ChatHistoryItem`

#### POST /api/chat
- Generates `thread_id = str(uuid.uuid4())`
- Calls `generate_title(message)`
- Inserts document with empty messages array
- Calls `invoke_agent(message, thread_id)`
- Appends user and agent messages via `$push` with `$each`
- Returns `ChatCreateResponse`

#### POST /api/chat/{thread_id}
- Queries for thread, validates `user_id == user.id` (403 if mismatch, 404 if not found)
- Calls `invoke_agent(message, thread_id)`
- Appends messages and updates `updated_at` via `$push` + `$set`
- Returns `ChatContinueResponse`

#### GET /api/chat/{thread_id}
- Queries for thread, validates ownership (403/404)
- Returns `ChatDetailResponse` containing `thread_id`, `title`, `created_at`, and the `messages` array

### 6. Main App Integration (main.py)

The chat router is included in the FastAPI app:

```python
from chat.routes import router as chat_router
app.include_router(chat_router)
```

## Ownership Verification Pattern

A shared helper function handles the repeated ownership check pattern:

```python
def verify_thread_ownership(thread_id: str, user_id: int):
    chat = chats_collection.find_one({"thread_id": thread_id})
    if chat is None:
        raise HTTPException(status_code=404, detail="Chat not found")
    if chat["user_id"] != user_id:
        raise HTTPException(status_code=403, detail="Forbidden")
    return chat
```

## Correctness Properties

### Property 1: Document Schema Invariant

*For any* chat document created or modified by the Chat_Service, the document always contains exactly the fields: thread_id (string), user_id (integer), title (string, max 100 chars), created_at (datetime), updated_at (datetime), and messages (list). Each message sub-document always contains exactly: sender (one of "user" or "agent"), text (string), and timestamp (datetime).

**Validates: Requirements 1.1, 1.3**

### Property 2: Ownership Isolation

*For any* authenticated request, the Chat_Router returns only chat documents where user_id matches the authenticated user's id. No endpoint ever returns or modifies a document belonging to a different user.

**Validates: Requirements 2.2, 2.3**

### Property 3: Message Append Idempotence of Structure

*For any* successful POST /api/chat or POST /api/chat/{thread_id}, the messages array grows by exactly 2 entries (one user, one agent), and all previously existing messages remain unchanged in content and order.

**Validates: Requirements 4.6, 5.3**

### Property 4: Thread ID Uniqueness

*For any* number of concurrent POST /api/chat requests, each generated thread_id is a valid UUIDv4 and no two chat documents share the same thread_id.

**Validates: Requirements 1.2, 4.1**

### Property 5: Sort Order Consistency

*For any* GET /api/chats response containing N items, item[i].created_at >= item[i+1].created_at for all valid indices i.

**Validates: Requirements 3.3**

### Property 6: Title Length Constraint

*For any* chat created via POST /api/chat, the stored title has a length between 1 and 100 characters (with the Title_Generator targeting 50-70 characters).

**Validates: Requirements 4.2**

## Error Handling

| Scenario | HTTP Status | Response |
|----------|-------------|----------|
| Missing/invalid JWT token | 401 | `{"detail": "Invalid or expired token"}` |
| Accessing another user's thread | 403 | `{"detail": "Forbidden"}` |
| Thread not found | 404 | `{"detail": "Chat not found"}` |
| Invalid request body | 422 | Pydantic validation error |
| LangGraph/OpenAI failure | 500 | `{"detail": "Internal server error"}` |

## Testing Strategy

### Unit Tests

- **Ownership verification**: Test that `verify_thread_ownership` raises HTTP 404 for missing threads and HTTP 403 for mismatched user_ids.
- **Title generation**: Mock OpenAI API and verify the returned title is truncated to 100 characters.
- **Schema validation**: Test that `ChatMessageRequest` rejects empty message strings.
- **Response extraction**: Test that `invoke_agent` correctly extracts the last message content from the LangGraph result.

### Property-Based Tests

Property-based testing is applicable to this feature for validating schema invariants, ownership isolation, and sort order guarantees. Use **Hypothesis** (Python PBT library) with a minimum of 100 iterations per property.

- **Property 1 (Document Schema Invariant)**: Generate random valid chat documents and verify all required fields are present with correct types after creation and modification.
  - Tag: `Feature: chat-orchestration, Property 1: Document Schema Invariant`
- **Property 2 (Ownership Isolation)**: Generate random user_id pairs and thread assignments, verify that queries never return documents belonging to other users.
  - Tag: `Feature: chat-orchestration, Property 2: Ownership Isolation`
- **Property 3 (Message Append Idempotence)**: Generate random existing message arrays and new message pairs, verify append grows by exactly 2 and preserves existing order.
  - Tag: `Feature: chat-orchestration, Property 3: Message Append Idempotence of Structure`
- **Property 4 (Thread ID Uniqueness)**: Generate batches of thread creations and verify all thread_ids are valid UUIDv4 and unique.
  - Tag: `Feature: chat-orchestration, Property 4: Thread ID Uniqueness`
- **Property 5 (Sort Order Consistency)**: Generate random sets of chat documents with varying created_at timestamps, verify the returned list is sorted descending.
  - Tag: `Feature: chat-orchestration, Property 5: Sort Order Consistency`
- **Property 6 (Title Length Constraint)**: Generate random user messages, mock OpenAI responses of varying lengths, verify stored title is always 1-100 characters.
  - Tag: `Feature: chat-orchestration, Property 6: Title Length Constraint`

### Integration Tests

- **End-to-end chat creation**: Create a chat, verify MongoDB document exists with correct structure.
- **End-to-end continue chat**: Create then continue a chat, verify messages array grows correctly.
- **Authentication enforcement**: Verify all endpoints return 401 without a valid JWT.
- **Cross-user access**: Verify 403 when accessing another user's thread.
- **LangGraph invocation**: Verify the agent produces a non-empty response for a sample message.

## Dependencies

- **pymongo**: MongoDB operations (already available via langgraph-checkpoint-mongodb)
- **openai**: Title generation (already available via langchain-openai dependency)
- **uuid**: Thread ID generation (Python standard library)
- **agent.py**: LangGraph compiled graph (existing file)
- **auth/dependencies.py**: `get_current_user` JWT dependency (existing)
