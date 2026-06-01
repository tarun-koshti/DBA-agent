# Implementation Plan: Chat Orchestration

## Overview

This plan implements Chat Orchestration endpoints for the DBA Agent FastAPI application. The implementation creates a `chat/` package with Pydantic schemas, a service layer for MongoDB operations and LangGraph invocation, and a FastAPI router with authenticated endpoints for creating, continuing, and retrieving chat sessions.

## Tasks

- [x] 1. Create chat package structure and schemas
  - [x] 1.1 Create `chat/__init__.py` empty module file
    - Initialize the chat package
    - _Requirements: 1.1_

  - [x] 1.2 Create `chat/schemas.py` with Pydantic models
    - `ChatMessageRequest` with field `message: str`
    - `ChatCreateResponse` with fields `thread_id: str`, `title: str`, `agent_response: str`
    - `ChatContinueResponse` with field `agent_response: str`
    - `ChatHistoryItem` with fields `thread_id: str`, `title: str`, `created_at: datetime`
    - `ChatDetailResponse` with fields `thread_id: str`, `title: str`, `created_at: datetime`, `messages: list[MessageItem]`
    - `MessageItem` with fields `sender: str`, `text: str`, `timestamp: datetime`
    - _Requirements: 1.1, 1.3, 3.2, 4.7, 5.5, 6.2_

- [x] 2. Create chat service layer
  - [x] 2.1 Create `chat/service.py` with MongoDB connection setup
    - Connect using `MONGODB_URI` environment variable
    - Target database `chat_db`
    - Access `chats` collection
    - Create unique index on `thread_id`
    - _Requirements: 8.1, 8.2, 8.3, 1.2_

  - [x] 2.2 Implement `generate_title(user_message: str) -> str` function
    - Use OpenAI API (gpt-4o-mini) to generate 50-70 char title
    - Enforce 100 character hard limit via truncation
    - _Requirements: 4.2_

  - [x] 2.3 Implement `invoke_agent(message: str, thread_id: str) -> str` async function
    - Import compiled graph from `agent.py` (`from agent import app as graph`)
    - Call `await graph.ainvoke({"messages": [("human", message)]}, config={"configurable": {"thread_id": thread_id}})`
    - Extract and return `result["messages"][-1].content`
    - _Requirements: 7.1, 7.2, 7.3_

  - [x] 2.4 Implement `verify_thread_ownership(thread_id: str, user_id: int)` helper
    - Query `chats_collection` for the thread_id
    - Raise HTTP 404 if not found
    - Raise HTTP 403 if `user_id` does not match
    - Return the chat document if valid
    - _Requirements: 2.3, 2.4_

  - [x]* 2.5 Write property test for document schema invariant
    - **Property 1: Document Schema Invariant**
    - **Validates: Requirements 1.1, 1.3**

  - [x]* 2.6 Write property test for ownership isolation
    - **Property 2: Ownership Isolation**
    - **Validates: Requirements 2.3, 2.4**

- [x] 3. Create chat router endpoints
  - [x] 3.1 Create `chat/routes.py` with FastAPI APIRouter
    - Set up router with authentication dependency
    - _Requirements: 2.1_

  - [x] 3.2 Implement `GET /api/chats` endpoint
    - Protect with `Depends(get_current_user)`
    - Query MongoDB for user's chats (project thread_id, title, created_at only)
    - Sort by created_at descending
    - Return list of `ChatHistoryItem`
    - _Requirements: 3.1, 3.2, 3.3, 3.4_

  - [x] 3.3 Implement `POST /api/chat` endpoint
    - Protect with `Depends(get_current_user)`
    - Accept `ChatMessageRequest` body
    - Generate UUID thread_id
    - Call `generate_title` for title
    - Insert new document into MongoDB with empty messages array
    - Call `invoke_agent` with message and thread_id
    - Append user message and agent response to messages array via `$push`
    - Return `ChatCreateResponse`
    - _Requirements: 4.1, 4.2, 4.3, 4.4, 4.5, 4.6, 4.7_

  - [x] 3.4 Implement `POST /api/chat/{thread_id}` endpoint
    - Protect with `Depends(get_current_user)`
    - Call `verify_thread_ownership`
    - Accept `ChatMessageRequest` body
    - Call `invoke_agent` with message and thread_id
    - Append messages and update `updated_at` via `$push` + `$set`
    - Return `ChatContinueResponse`
    - _Requirements: 5.1, 5.2, 5.3, 5.4, 5.5_

  - [x] 3.5 Implement `GET /api/chat/{thread_id}` endpoint
    - Protect with `Depends(get_current_user)`
    - Call `verify_thread_ownership`
    - Return `ChatDetailResponse` containing thread_id, title, created_at, and messages array
    - _Requirements: 6.1, 6.2_

  - [x]* 3.6 Write property test for message append idempotence
    - **Property 3: Message Append Idempotence of Structure**
    - **Validates: Requirements 4.6, 5.3**

  - [x]* 3.7 Write property test for sort order consistency
    - **Property 5: Sort Order Consistency**
    - **Validates: Requirements 3.3**

  - [x]* 3.8 Write property test for title length constraint
    - **Property 6: Title Length Constraint**
    - **Validates: Requirements 4.2**

- [x] 4. Checkpoint - Ensure all tests pass
  - Ensure all tests pass, ask the user if questions arise.

- [x] 5. Integrate chat router into main application
  - [x] 5.1 Update `main.py` to import and include the chat router
    - Add `from chat.routes import router as chat_router`
    - Add `app.include_router(chat_router)`
    - _Requirements: 2.1, 3.1, 4.1, 5.1, 6.1_

  - [x]* 5.2 Write integration tests for end-to-end chat flows
    - Test create chat, continue chat, and fetch history flows
    - _Requirements: 4.7, 5.5, 3.2, 6.2_

- [x] 6. Final checkpoint - Ensure all tests pass
  - Ensure all tests pass, ask the user if questions arise.

## Task Dependency Graph

```json
{
  "waves": [
    { "id": 0, "tasks": ["1.1", "1.2"] },
    { "id": 1, "tasks": ["2.1"] },
    { "id": 2, "tasks": ["2.2", "2.3", "2.4"] },
    { "id": 3, "tasks": ["2.5", "2.6", "3.1"] },
    { "id": 4, "tasks": ["3.2", "3.3", "3.4", "3.5"] },
    { "id": 5, "tasks": ["3.6", "3.7", "3.8"] },
    { "id": 6, "tasks": ["5.1"] },
    { "id": 7, "tasks": ["5.2"] }
  ]
}
```

## Notes

- Tasks marked with `*` are optional and can be skipped for faster MVP
- Each task references specific requirements for traceability
- Checkpoints ensure incremental validation
- Property tests validate universal correctness properties from the design document
- The implementation uses Python with FastAPI, pymongo, and the OpenAI SDK
- The existing `agent.py` LangGraph graph and `auth/` module are dependencies
