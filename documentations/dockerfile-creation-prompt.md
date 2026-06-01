Please build a production-grade Dockerfile and a matching `.dockerignore` file for our FastAPI application. All files and module directories sit directly in the root of our repository workspace.

### Current Project Context & Layout:

- App Entrypoint: `main.py` sits directly in the workspace root.
- Python Version Requirement: Use `python:3.11-slim` as the foundational image base layer.
- Exact Repository Root Layout:
  ├── main.py
  ├── requirements.txt
  ├── docker-compose.yaml
  ├── agent/
  │ ├── **init**.py
  │ ├── agent_workflow.py
  │ └── db_tools.py
  ├── auth/
  │ ├── **init**.py
  │ ├── dependencies.py
  │ ├── models.py
  │ ├── routes.py
  │ └── schemas.py
  ├── chat/
  │ ├── **init**.py
  │ ├── routes.py
  │ ├── schemas.py
  │ └── service.py
  ├── prompt/
  │ └── initial_system_prompt.md
  └── documentations/ (Should be excluded from the runtime container)

---

### Docker Execution Requirements:

1. **Multi-Stage Build Pattern:**
   - **Stage 1 (Builder):** Use `python:3.11-slim`. Install necessary compiler utilities safely if required by our database modules (like `build-essential`), install packages from `requirements.txt` into a localized virtual environment layer, and clear pip caches to reduce storage.
   - **Stage 2 (Final Runner):** Use `python:3.11-slim`. Copy ONLY the compiled python dependencies from the builder stage, and copy our source code files/directories directly into the `/app` working directory (`agent/`, `auth/`, `chat/`, `prompt/`, and `main.py`). Do not copy test scripts or the documentation folder.

2. **Performance Configuration & Environment Variables:**
   Configure these optimal Python defaults directly in the Docker runtime layers:
   - `PYTHONDONTWRITEBYTECODE=1` (Prevents Python from writing .pyc files to disk)
   - `PYTHONUNBUFFERED=1` (Forces stdout/stderr streams to flush instantly so logs appear in real-time inside Docker engine console outputs)

3. **Security Best Practices (Non-Root User Group):**
   - Create a dedicated system user group and user named `appuser` with restricted permissions.
   - Set the working directory to `/app`. Ensure all copied files and folders are owned by `appuser`.
   - Run the execution layer strictly under `USER appuser` to avoid running with root privileges on the host system.

4. **Production Server Launch Optimization:**
   - Expose port `8000`.
   - Override any development reload configurations by launching uvicorn explicitly via a multi-worker production configuration string in the CMD array:
     `CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "4"]`

5. **Local File Discards (.dockerignore):**
   Generate a matching `.dockerignore` file in the root alongside the Dockerfile that automatically strips out standard development litter and build artifacts before shipping code context to the docker engine:
   - Discard `__pycache__/`, `*.pyc`, `.git/`, `.venv/`, `test.py`, `docker-compose.yaml`, `readme.md`, and the entire `documentations/` folder.
