from fastapi import FastAPI,WebSocket
from fastapi.middleware.cors import CORSMiddleware
from app.routes import auth,projects,tasks,ai,websocket
app= FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

#mount routes
app.include_router(auth.router, prefix="/auth", tags=["auth"])
app.include_router(projects.router, prefix="/projects", tags=["projects"])
app.include_router(tasks.router, prefix="/projects", tags=["tasks"])
app.include_router(ai.router, prefix="/projects", tags=["ai"])
app.include_router(websocket.router, tags=["websocket"])

@app.get("/")
def read_root():
    return {"message": "Welcome to Project Management System"}


