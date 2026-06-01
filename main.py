# main.py
# FastAPI application entry point.
# Creates the app, auto-creates database tables, and mounts the auth router.

from dotenv import load_dotenv

# Load environment variables before any other imports that depend on them
load_dotenv()

from fastapi import FastAPI, Request
from fastapi.exceptions import HTTPException
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from auth.models import Base, engine
from auth.routes import router as auth_router
from chat.routes import router as chat_router

app = FastAPI(title="DBA Agent API")

# CORS - allow all origins, methods, and headers
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(HTTPException)
async def custom_http_exception_handler(request: Request, exc: HTTPException):
    """Return error responses with 'message' key instead of 'detail'."""
    return JSONResponse(
        status_code=exc.status_code,
        content={"message": exc.detail},
    )

# Auto-create tables on startup
Base.metadata.create_all(bind=engine)

# Mount the auth router
app.include_router(auth_router)

# Mount the chat router
app.include_router(chat_router)


@app.get("/")
def root():
    """Root endpoint to verify the API is running."""
    return {"message": "DBA Agent API is running"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
