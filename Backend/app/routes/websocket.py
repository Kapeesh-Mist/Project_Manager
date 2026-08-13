import json
from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from typing import Dict, List
from app.services.agent_service import get_agent_run_context

router = APIRouter()

# Keep track of active websocket connections: project_id -> list of WebSockets
project_connections: Dict[int, List[WebSocket]] = {}

@router.websocket("/projects/{project_id}/ws")
async def websocket_endpoint(websocket: WebSocket, project_id: int):
    await websocket.accept()
    
    # Register connection
    if project_id not in project_connections:
        project_connections[project_id] = []
    project_connections[project_id].append(websocket)
    
    print(f"WebSocket client connected to project {project_id}")

    try:
        while True:
            # Wait for messages from the client
            data = await websocket.receive_text()
            try:
                payload = json.loads(data)
                action = payload.get("action")  # APPROVE, REJECT, REPROMPT, UNDO, REDO
                run_id = payload.get("run_id")
                feedback = payload.get("feedback", "")

                print(f"WebSocket received action '{action}' for agent run {run_id}")

                if run_id:
                    # Retrieve the thread-safe context for the background runner
                    run_context = get_agent_run_context(int(run_id))
                    run_context["action"] = action
                    run_context["feedback"] = feedback
                    # Signal the waiting agent execution thread
                    run_context["event"].set()
                    
            except Exception as e:
                print(f"Error parsing websocket message: {e}")
                
    except WebSocketDisconnect:
        print(f"WebSocket client disconnected from project {project_id}")
    finally:
        if project_id in project_connections:
            project_connections[project_id].remove(websocket)
            if not project_connections[project_id]:
                del project_connections[project_id]

def broadcast_agent_update(project_id: int, message: dict):
    """Sync function to broadcast messages to all WebSockets of a project."""
    import asyncio
    
    connections = project_connections.get(project_id, [])
    if not connections:
        return
        
    loop = asyncio.get_event_loop()
    
    async def _send_to_all():
        for ws in list(connections):
            try:
                await ws.send_json(message)
            except Exception as e:
                print(f"Failed to send websocket message: {e}")
                # Clean up stale connection
                if ws in connections:
                    connections.remove(ws)
                    
    if loop.is_running():
        # Schedule the task on the running event loop
        asyncio.run_coroutine_threadsafe(_send_to_all(), loop)
    else:
        # Run synchronous loop
        loop.run_until_complete(_send_to_all())
