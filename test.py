import uuid
from langchain_core.messages import HumanMessage

# Import the compiled LangGraph application from agent.py
from agent.agent_workflow import app

def main():
    # Generate a UUIDv4 for the thread ID
    thread_id = str(uuid.uuid4())
    
    # Setup configuration with the thread ID for persistence
    config = {"configurable": {"thread_id": thread_id}}
    
    print(f"Please input your prompt, thread id: {thread_id}")
    
    # Simple interaction loop
    while True:
        try:
            user_input = input("\nUser: ")
            
            # Allow the user to exit the script
            if user_input.lower() in ['exit', 'quit', 'q']:
                print("Exiting...")
                break
                
            if not user_input.strip():
                continue
                
            inputs = {"messages": [HumanMessage(content=user_input)]}
            
            print("Agent:")
            # Stream the response back from the graph
            for event in app.stream(inputs, config=config, stream_mode="values"):
                if "messages" in event:
                    # Print the latest message appended to the state
                    event["messages"][-1].pretty_print()
                    
        except KeyboardInterrupt:
            print("\nExiting...")
            break
        except Exception as e:
            print(f"\nAn error occurred: {str(e)}")

if __name__ == "__main__":
    main()
