import os
from typing import Annotated, Sequence, TypedDict
from langchain_core.messages import BaseMessage, SystemMessage, HumanMessage
from langchain_openai import ChatOpenAI
from langgraph.graph.message import add_messages
from langgraph.graph import StateGraph, START, END
from langgraph.prebuilt import ToolNode, tools_condition
from dotenv import load_dotenv

from pymongo import MongoClient
from langgraph.checkpoint.mongodb import MongoDBSaver

# Import db tools
from agent.db_tools import (
    connect_to_database, 
    check_database_health, 
    fetch_database_schema,
    execute_read_query, 
    execute_write_query,
    execute_admin_command
)

load_dotenv()

# 1. Define the State
class AgentState(TypedDict):
    messages: Annotated[Sequence[BaseMessage], add_messages]
    db_type: str
    database_name: str

# 2. Define the Brain (LLM Node)
tools = [
    connect_to_database,
    check_database_health,
    fetch_database_schema,
    execute_read_query,
    execute_write_query,
    execute_admin_command
]

# Ensure OPENAI_API_KEY is available in the environment for ChatOpenAI
llm = ChatOpenAI(model="gpt-4o", temperature=0)
llm_with_tools = llm.bind_tools(tools)

# Load system prompt dynamically from file
prompt_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "prompt", "initial_system_prompt.md")
with open(prompt_path, "r", encoding="utf-8") as f:
    SYSTEM_PROMPT = f.read()

def call_model(state: AgentState):
    messages = state["messages"]
    
    # Prepend the system prompt dynamically if we haven't already explicitly handled it.
    # To keep it robust, we construct the input messages with the SystemMessage first.
    # However, `messages` may already contain a history of human/ai messages.
    full_messages = [SystemMessage(content=SYSTEM_PROMPT)] + list(messages)
    
    response = llm_with_tools.invoke(full_messages)
    return {"messages": [response]}

# 3. Define the Tool Node
tool_node = ToolNode(tools)

# 4. Build and Compile the Graph
workflow = StateGraph(AgentState)

workflow.add_node("agent", call_model)
workflow.add_node("tools", tool_node)

workflow.add_edge(START, "agent")
# Route to tools if tool call is present, otherwise END
workflow.add_conditional_edges("agent", tools_condition)
workflow.add_edge("tools", "agent")

# 5. Integrate MongoDB Checkpointer
MONGODB_URI = os.getenv("MONGODB_URI", "mongodb://root:rootpassword@localhost:27017/")
client = MongoClient(MONGODB_URI)
checkpointer = MongoDBSaver(client, db_name="dba_agent_test")

app = workflow.compile(checkpointer=checkpointer)

# 6. Create a Test Block
if __name__ == "__main__":
    print("Testing MongoDB Thread Persistence...")
    config = {"configurable": {"thread_id": "test_session_1"}}
    
    print("\n--- First Interaction ---")
    inputs = {"messages": [HumanMessage(content="Hi! I need help managing a database. My name is Alex.")]}
    for event in app.stream(inputs, config=config, stream_mode="values"):
        if "messages" in event:
            event["messages"][-1].pretty_print()
            
    print("\n--- Second Interaction (Testing Memory) ---")
    inputs2 = {"messages": [HumanMessage(content="What did I just say my name was?")]}
    for event in app.stream(inputs2, config=config, stream_mode="values"):
        if "messages" in event:
            event["messages"][-1].pretty_print()
