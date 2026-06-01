#### Authentication Flow (MySQL)

- `POST /api/auth/signup`: Receives email, password, and name. Hashes password, sets `is_active=False`, and saves to MySQL.
- `POST /api/auth/verify-otp`: Receives email and OTP. If OTP is `123456`, updates user to `is_active=True`.
- `POST /api/auth/login`: Validates credentials against MySQL. If `is_active=True`, returns a stateless JWT token.

#### Agent Chat Flow (MongoDB & LangGraph)

- `GET /api/chats`: Extracts `user_id` from JWT. Queries MongoDB `chats` collection for all documents matching that `user_id`. Returns a clean array of threads containing just `thread_id`, `title`, and `created_at` (to populate the sidebar history).
- `POST /api/chat`: Extracts `user_id` from JWT. Generates a new UUID `thread_id`. Summarizes text for a `title`. Creates a new document row in MongoDB. Invokes LangGraph. Appends message data. Returns `thread_id`, `title`, and `agent_response`.
- `POST /api/chat/{thread_id}`: Extracts `user_id` from JWT. Verifies the user owns this `thread_id` document in MongoDB. Routes message straight to LangGraph using that `thread_id`. Appends the new turn to MongoDB. Returns the `agent_response`.
- `GET /api/chat/{thread_id}`: Extracts `user_id` from JWT. Verifies ownership. Queries MongoDB and returns the entire historical `messages` array for that specific thread (to populate the main chat pane).
