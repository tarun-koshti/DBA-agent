# Requirements Document

## Introduction

This feature adds Chat Orchestration endpoints to the existing DBA Agent FastAPI application. The endpoints connect authenticated user sessions to a custom MongoDB `chats` collection and invoke the underlying LangGraph engine for conversational AI interactions. Users can create new chat sessions, continue existing conversations, and retrieve chat history through a protected REST API.

## Glossary

- **Chat_Router**: The FastAPI router module responsible for handling all chat orchestration HTTP endpoints
- **Chat_Service**: The service layer that coordinates MongoDB operations, LangGraph invocations, and title generation for chat sessions
- **MongoDB_Client**: The pymongo client instance connected to the local MongoDB server using the MONGODB_URI environment variable
- **Chats_Collection**: The MongoDB collection named `chats` that stores all chat session documents with thread metadata and message history
- **LangGraph_Engine**: The compiled LangGraph state graph (imported from agent.py as `graph`) that processes user messages and produces agent responses
- **Title_Generator**: The OpenAI utility that generates a 50-70 character descriptive title from a user's initial message
- **Thread_ID**: A UUIDv4 string identifier (maximum 100 characters) that uniquely identifies a chat session
- **Authenticated_User**: A user object returned by the `get_current_user` JWT dependency containing the user's id, email, and role

## Requirements

### Requirement 1: Chat Session Document Storage

**User Story:** As a developer, I want chat sessions stored in MongoDB with a consistent schema, so that the application can reliably persist and retrieve conversation data.

#### Acceptance Criteria

1. THE Chats_Collection SHALL enforce documents containing the fields: thread_id (string, UUIDv4, max 100 characters), user_id (integer), title (string, max 100 characters), created_at (datetime), updated_at (datetime), and messages (array of message sub-documents)
2. THE Chats_Collection SHALL have a unique index on the thread_id field
3. WHEN a message sub-document is stored, THE Chat_Service SHALL include exactly three fields: sender (string with value "user" or "agent"), text (string), and timestamp (datetime)

### Requirement 2: Endpoint Authentication and Authorization

**User Story:** As a system administrator, I want all chat endpoints protected by JWT authentication, so that only authorized users can access their own chat data.

#### Acceptance Criteria

1. THE Chat_Router SHALL protect all endpoints using the get_current_user JWT dependency
2. WHEN a request is received, THE Chat_Router SHALL extract the user_id from the authenticated user object returned by get_current_user
3. WHEN a user attempts to access a thread_id belonging to a different user_id, THE Chat_Router SHALL return an HTTP 403 Forbidden response
4. WHEN a user requests a thread_id that does not exist in the Chats_Collection, THE Chat_Router SHALL return an HTTP 404 Not Found response

### Requirement 3: Fetch Chat History List

**User Story:** As a user, I want to see a list of my previous chat sessions in a sidebar, so that I can quickly navigate to past conversations.

#### Acceptance Criteria

1. WHEN a GET request is received at /api/chats, THE Chat_Router SHALL query the Chats_Collection for all documents matching the authenticated user's id
2. THE Chat_Router SHALL return only the thread_id, title, and created_at fields for each document
3. THE Chat_Router SHALL sort the results by created_at in descending order (newest first)
4. THE Chat_Router SHALL exclude the messages array from the response payload

### Requirement 4: Create New Chat Session

**User Story:** As a user, I want to start a new conversation with the DBA agent, so that I can get help with database tasks.

#### Acceptance Criteria

1. WHEN a POST request is received at /api/chat with a JSON body containing a "message" field, THE Chat_Service SHALL generate a unique thread_id using uuid4
2. WHEN a new chat is created, THE Title_Generator SHALL produce a descriptive title between 50 and 70 characters from the user's initial message using the OpenAI API
3. WHEN a new chat is created, THE Chat_Service SHALL insert a document into the Chats_Collection containing thread_id, user_id, title, created_at, updated_at, and an initially empty messages array
4. WHEN a new chat is created, THE Chat_Service SHALL invoke the LangGraph_Engine with the user message and the generated thread_id as configuration
5. WHEN the LangGraph_Engine returns a result, THE Chat_Service SHALL extract the final agent response text from the terminal message
6. WHEN the LangGraph invocation completes, THE Chat_Service SHALL append both the user message and the agent response as message sub-documents to the messages array in the Chats_Collection
7. THE Chat_Router SHALL return a JSON response containing thread_id, title, and agent_response

### Requirement 5: Continue Existing Chat Session

**User Story:** As a user, I want to send follow-up messages in an existing conversation, so that I can have multi-turn interactions with the DBA agent.

#### Acceptance Criteria

1. WHEN a POST request is received at /api/chat/{thread_id} with a JSON body containing a "message" field, THE Chat_Service SHALL verify that the thread_id exists and belongs to the authenticated user
2. WHEN ownership is verified, THE Chat_Service SHALL invoke the LangGraph_Engine with the user message and the existing thread_id as configuration
3. WHEN the LangGraph invocation completes, THE Chat_Service SHALL append both the user message and the agent response as message sub-documents to the messages array in the Chats_Collection
4. WHEN messages are appended, THE Chat_Service SHALL update the updated_at timestamp on the chat document
5. THE Chat_Router SHALL return a JSON response containing agent_response

### Requirement 6: Load Conversation History

**User Story:** As a user, I want to reload a previous conversation, so that I can review past interactions and continue where I left off.

#### Acceptance Criteria

1. WHEN a GET request is received at /api/chat/{thread_id}, THE Chat_Service SHALL verify that the thread_id exists and belongs to the authenticated user
2. WHEN ownership is verified, THE Chat_Router SHALL return a JSON response containing thread_id, title, created_at, and the complete messages array from the matching chat document

### Requirement 7: LangGraph Integration

**User Story:** As a developer, I want the chat endpoints to invoke the LangGraph compiled graph correctly, so that the DBA agent processes messages with full state and tool access.

#### Acceptance Criteria

1. THE Chat_Service SHALL import the compiled graph from agent.py (variable named `app`) and reference it as `graph`
2. WHEN invoking the LangGraph_Engine, THE Chat_Service SHALL call `await graph.ainvoke({"messages": [message]}, config={"configurable": {"thread_id": thread_id}})`
3. WHEN the LangGraph_Engine returns a result, THE Chat_Service SHALL extract the content from the last message in the result's messages list as the agent response

### Requirement 8: MongoDB Connection Management

**User Story:** As a developer, I want a reliable MongoDB connection for chat operations, so that the application can persist data without connection failures.

#### Acceptance Criteria

1. THE MongoDB_Client SHALL connect using the MONGODB_URI environment variable
2. THE MongoDB_Client SHALL target the database named "chat_db" for the Chats_Collection
3. THE Chat_Service SHALL use pymongo (synchronous driver) for all MongoDB operations
