We have our `db_tools.py` ready. Now, write a Python module named `agent.py` to create a stateful, single-agent LangGraph workflow with thread ID support using MongoDB for persistence.

Please use the official `langgraph-checkpoint-mongodb` extension package.

### Implementation Requirements:

1. **Define the State:**
   Create a TypedDict graph state that tracks:
   - `messages`: Must use the `add_messages` reducer function (`from langgraph.graph.message import add_messages`) so history is appended natively.
   - `db_type`: A string tracking the active database target ("mysql" or "postgresql").
   - `database_name`: A string tracking the active database schema/name.

2. **Define the Brain (LLM Node):**
   - Use `ChatOpenAI` from `langchain_openai` (default to 'gpt-4o' or similar model).
   - Bind all tools from `db_tools.py` to this model.
   - Write a clear system prompt defining the agent as an elite DBA assistant capable of managing both MySQL and Postgres. Emphasize that it must deduce or ask for the `db_type` and `database_name` if missing, and always run `fetch_database_schema` before attempting data/structure alterations.

3. **Define the Tool Node:**
   - Use LangGraph's prebuilt `ToolNode` to handle the execution of the tools automatically when the LLM issues a tool call.

4. **Build and Compile the Graph:**
   - Define a `StateGraph`.
   - Add the LLM node and Tool node.
   - Use `tools_condition` from `langgraph.prebuilt` as a conditional edge from the LLM node. If the LLM requests a tool call, route to the Tool node, which should automatically loop back to the LLM node upon completion. If no tool is called, end the graph execution.

5. **Integrate MongoDB Checkpointer:**
   - Use `pymongo.MongoClient` to connect to a local MongoDB URI (read from an environment variable `MONGODB_URI`).
   - Instantiate `MongoDBSaver(client, db_name="dba_agent_test")`.
   - Compile the workflow passing the `MongoDBSaver` instance into the `checkpointer` parameter.

6. **Create a Test Block:**
   - Add an `if __name__ == "__main__":` block at the bottom to test thread persistence. 
   - Run a multi-turn conversation loop using the exact same `config = {"configurable": {"thread_id": "test_session_1"}}` to prove the agent retains context between separate `graph.stream()` invocations.