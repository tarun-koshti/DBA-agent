Let's refactor our project structure to use a dedicated directory named `agent`.

Because we currently have a file named `agent.py` in the root, we must rename it during the move to avoid Python import path collisions. Please execute the following migration steps precisely:

1. Create a new subfolder in the root directory named `agent`.
2. Inside the `agent/` folder, create an empty `__init__.py` file to mark it as a Python package.
3. Move `db_tools.py` into the `agent/` folder.
4. Move our root `agent.py` file into the `agent/` folder and rename it to `agent_workflow.py`.
5. Update internal imports inside `agent/agent_workflow.py`:
   - Change `from db_tools import ...` to `from agent.db_tools import ...`
6. Update our FastAPI route files (like `chat_routes.py`):
   - Change `from agent import graph` to `from agent.agent_workflow import graph`

Ensure the FastAPI application initializes and compiles without any ModuleNotFoundError crashes after the files are moved.

When you move `agent.py` to `agent/workflow.py`, update the dynamic file reading code for our system prompt to step up one level out of the subfolder before looking for the "prompt" directory. Use this updated path calculation:

prompt_path = os.path.join(os.path.dirname(os.path.dirname(**file**)), "prompt", "initial_system_prompt.md")
