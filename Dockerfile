# ==========================================
# Stage 1: Builder
# ==========================================
FROM python:3.11-slim AS builder

# Install necessary build tools and C-extensions for database drivers
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

# Setup python virtual environment
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

WORKDIR /build
COPY requirements.txt .

# Install packages into localized virtual environment, clearing cache
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# ==========================================
# Stage 2: Final Runner
# ==========================================
FROM python:3.11-slim

# Performance optimizations: Disable .pyc and enforce unbuffered streams
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:$PATH"

# Install strictly runtime dependencies for DB connectivity
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq5 \
    && rm -rf /var/lib/apt/lists/*

# Security: Create a dedicated non-root user and group
RUN groupadd -r appuser && useradd -r -g appuser appuser

WORKDIR /app

# Copy the pre-built virtual environment from Stage 1
COPY --from=builder --chown=appuser:appuser /opt/venv /opt/venv

# Explicitly copy required production application directories and files
COPY --chown=appuser:appuser agent/ ./agent/
COPY --chown=appuser:appuser auth/ ./auth/
COPY --chown=appuser:appuser chat/ ./chat/
COPY --chown=appuser:appuser prompt/ ./prompt/
COPY --chown=appuser:appuser main.py .

# Switch context to the non-root execution layer
USER appuser

# Expose production traffic port
EXPOSE 8000

# Launch uvicorn via multi-worker configuration string
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "4"]
