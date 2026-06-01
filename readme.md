# Autonomous DBA Agent Platform

## 1. Project Description

The **Autonomous DBA Agent Platform** is an enterprise-grade, stateful AI copilot designed to automate database administration, schema engineering, performance diagnostics, and optimization tasks. Built for database administrators and backend engineers, the platform translates natural language instructions into precise, safe database execution workflows across mixed environments.

Rather than acting as a simple text-to-SQL translator, the platform uses an advanced **Agentic ReAct (Reasoning and Action) Loop** powered by LangGraph. This architecture enables the agent to autonomously inspect existing schemas, analyze execution logs, handle errors, and safely self-correct its SQL strategies in real time before returning a final outcome to the user.

### 🛠️ Core Capabilities

- **Multi-Dialect Autonomy:** Seamlessly manages and interacts with both **MySQL** and **PostgreSQL** database clusters using dynamic connection pooling.
- **Mandatory Schema Discovery:** Enforces a strict "look before you leap" guardrail. The agent automatically runs schema discovery tools to understand table structures and relationships before attempting any structural definitions or data modifications (`CREATE`, `ALTER`, `UPDATE`, `DROP`).
- **Intelligent Self-Correction:** Built-in loop handling allows the agent to read SQL execution error payloads directly, adjust its syntax or implementation logic, and safely retry the operation without failing the user session.
- **Dual-Registry State Architecture:** Uses **MySQL** as a relational user registry for secure, stateless JWT authentication and **MongoDB** as a multi-purpose document store tracking live frontend conversational histories alongside raw underlying LangGraph checkpoint states.
- **Developer-First Workspace UI:** A streamlined, responsive dark-themed Next.js dashboard featuring descriptive, auto-generated session titles (50–70 characters), syntax-highlighted SQL execution blocks, clean markdown tables, and synchronized smooth auto-scrolling chat windows.

### Why This Stack?

#### Backend: FastAPI & LangGraph

- **FastAPI:** Chosen for its high-performance asynchronous execution capabilities built on Starlette and Pydantic, which allow the system to handle concurrent database queries and API routing with minimal latency. It natively generates interactive OpenAPI documentation, ensuring flawless API contract alignment between our backend endpoints and the frontend layer.
- **LangGraph:** Selected because standard linear LLM chains fail when dealing with complex, multi-step database orchestration tasks. LangGraph introduces a cyclic, stateful graph architecture that allows our agent to execute true ReAct loops, maintain persistent memory across conversational threads, and autonomously self-correct its SQL execution path when encountering runtime database errors.

#### Frontend: Next.js (App Router)

- **Next.js:** Built on top of React, it leverages native features like Tailwind CSS integration and advanced App Routing to drastically accelerate full-stack development cycles. Its cutting-edge Client/Server Component architecture separates layout performance from interactive chat mechanics, while its optimized engine ensures seamless, production-ready rendering alongside our containerized backend.

---

## 2. Prerequisites & Cloning the Repositories

To get started, you will need to clone the split repository ecosystem and configure the required environment variables.

### Repositories to Clone

- **Backend Core Engine:**
  ```bash
  git clone https://github.com/tarun-Koshti/DBA-agent.git
  ```
- **Frontend Workspace UI:**
  ```bash
  git clone https://github.com/tarun-Koshti/dba-agent-frontend.git
  ```

### Environment Configuration Rule

You **must** create a `.env` file in the root of the backend project directory before running anything.

**Important Note for Email Verification:** You will need an active [Resend](https://resend.com) API key to successfully send OTP verification emails to new users. Without this, the signup process will fail.

Below is an absolute, copy-pasteable example configuration detailing exactly how the setup expects variables to be structured:

```env
# Core LLM Orchestration
OPENAI_API_KEY=your_openai_api_key_here

# Database Registries & Connections
MYSQL_URL=mysql+pymysql://root:your_mysql_password@localhost:3306/
POSTGRES_URL=postgresql+psycopg2://postgres:your_postgres_password@localhost:5432/
MONGODB_URI=mongodb://root:password@localhost:27017/

# Security Layers
JWT_SECRET=your_jwt_secret_key_here
JWT_ALGORITHM=HS256
JWT_EXPIRY_HOURS=24

# Email Delivery
RESEND_API_KEY=your_resend_api_key_here
```

### Database Initialization (Required)

While the FastAPI backend is configured to auto-create tables via SQLAlchemy upon startup, it **cannot** automatically create the physical database itself. Before booting the backend for the first time, you must manually create the `user_data` database in your MySQL instance.

You can run the following SQL script directly inside your MySQL client to instantiate the database and the full table schema, including the latest OTP and reset token fields:

```sql
-- 1. Create the database
CREATE DATABASE IF NOT EXISTS user_data;
USE user_data;

-- 2. Create the users table
CREATE TABLE IF NOT EXISTS users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    email VARCHAR(255) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    role VARCHAR(50) DEFAULT 'dba_operator',
    is_active BOOLEAN DEFAULT FALSE,
    otp_code VARCHAR(10) NULL,
    otp_expires_at DATETIME NULL,
    reset_token VARCHAR(255) NULL,
    reset_token_expires_at DATETIME NULL,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

-- 3. Create the employees allowlist table
CREATE TABLE IF NOT EXISTS employees (
    id INT AUTO_INCREMENT PRIMARY KEY,
    email VARCHAR(255) NOT NULL UNIQUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    is_active TINYINT DEFAULT 1
);

-- 4. Insert a whitelisted employee (Example)
INSERT INTO employees (email, is_active) VALUES ('admin@example.com', 1);
```

**Important Security Note**: The backend authentication system enforces a strict Employee Allowlist. Before anyone can sign up or log in, their email must be inserted into the `employees` table with `is_active = 1`. If an email is missing or set to `0`, the platform will actively reject their access with an HTTP 403 Forbidden error.

## 3. Quick Start (Docker Compose Deployment)

You can spin up the entire multi-container backend ecosystem instantly using Docker. Run the following command from the root of the backend project:

```bash
docker-compose up --build -d
```

Docker Compose automatically configures internal network bridging. This allows the backend application container to route traffic seamlessly using internal service names as hosts (e.g., connecting directly to a database container using its service name instead of `localhost`).

## 4. Project Cleanup

When you are finished testing or need to tear down the Docker containers cleanly, you can easily stop and remove the active ecosystem.

### Stopping Containers

To stop and remove all containers running under the compose architecture:

```bash
docker-compose down
```

### Deep System Reset (Volume & Image Purging)

For developers who want a completely fresh state reset (wiping out the active MongoDB chat histories, persistent tracking logs, and caching volumes), run the following advanced command:

```bash
docker-compose down -v --rmi all
```

- The `-v` flag deletes the persistent Docker network volumes, ensuring local database tracking collections are completely reset.
- The `--rmi all` flag clears the cached local images to free up system disk space.

## 5. Running the Frontend Application (Next.js)

To get the web user interface active, follow these steps:

1. Navigate into the cloned frontend workspace directory.
2. Run `npm install` to compile local node modules and required dependencies (like `axios` and `react-markdown`).
3. Set up the local environment variable inside a `.env.local` file:
   ```env
   NEXT_PUBLIC_API_URL=http://127.0.0.1:8000
   ```
4. Spin up the development server using:
   ```bash
   npm run dev
   ```
5. The application will be accessible in your browser at `http://localhost:3000`.

## 6. Manual Setup Guide (Local Machine Bare-Metal Execution)

For developers who want to run the FastAPI backend layer natively without container virtualization:

### Python Virtual Environment

Initialize a clean Python 3.11 sandbox environment using the following commands:

```bash
python3.11 -m venv .venv
source .venv/bin/activate  # On Windows use: .venv\Scripts\activate
pip install -r requirements.txt
```

_Note: Ensure your local instances of MySQL and MongoDB are online and matching the connection keys specified in your root `.env` file before launching the backend._

## 7. Troubleshooting Guide

Below is a concise triage matrix detailing common local setup issues and solutions.

| Issue                                                                 | Fix                                                                                                                                                                                 |
| --------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `ModuleNotFoundError` or internal imports failing.                    | Ensure you are running executions directly from the workspace project root and that the `agent/`, `auth/`, and `chat/` subpackage directories contain an active `__init__.py` file. |
| Backend drops database connections on initial Docker container boots. | Verify your database hostnames inside the `.env` file use the Docker internal compose service names rather than `localhost` or `127.0.0.1` when running inside containers.          |
| Conversation state fails to advance or repeats errors.                | Verify your custom MongoDB instance is active and accessible by checking backend runtime logging.                                                                                   |
