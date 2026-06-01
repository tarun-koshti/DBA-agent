# Chat service layer: MongoDB operations, LangGraph invocation, and title generation.

import os
from pymongo import MongoClient
from dotenv import load_dotenv
from openai import OpenAI
from fastapi import HTTPException
from agent.agent_workflow import app as graph

load_dotenv()

# MongoDB connection setup
MONGODB_URI = os.getenv("MONGODB_URI", "mongodb://localhost:27017/")
mongo_client = MongoClient(MONGODB_URI)
db = mongo_client["chat_db"]
chats_collection = db["chats"]

# Ensure unique index on thread_id
chats_collection.create_index("thread_id", unique=True)

# OpenAI client for title generation
openai_client = OpenAI()


def generate_title(user_message: str) -> str:
    """Generate a descriptive 50-70 character title from the user's initial message using OpenAI."""
    response = openai_client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            {
                "role": "system",
                "content": "Generate a descriptive title (50-70 characters) for a chat that starts with the following message. Return ONLY the title, nothing else.",
            },
            {"role": "user", "content": user_message},
        ],
        max_tokens=50,
        temperature=0.7,
    )
    title = response.choices[0].message.content.strip()
    return title[:100]  # Hard limit enforcement


async def invoke_agent(message: str, thread_id: str) -> str:
    """Invoke the LangGraph engine with a user message and return the agent's response."""
    result = await graph.ainvoke(
        {"messages": [("human", message)]},
        config={"configurable": {"thread_id": thread_id}},
    )
    return result["messages"][-1].content


def verify_thread_ownership(thread_id: str, user_id: int) -> dict:
    """Verify that a chat thread exists and belongs to the given user.

    Raises:
        HTTPException(404): If the thread_id does not exist in the chats collection.
        HTTPException(403): If the thread belongs to a different user.

    Returns:
        The chat document dict if ownership is verified.
    """
    chat = chats_collection.find_one({"thread_id": thread_id, "is_active": True})
    if chat is None:
        raise HTTPException(status_code=404, detail="Chat not found")
    if chat["user_id"] != user_id:
        raise HTTPException(status_code=403, detail="Forbidden")
    return chat
