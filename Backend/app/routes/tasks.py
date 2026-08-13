

# !!! THESE GUYS NEED TO BE CHECKED !!!


from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from sqlalchemy.orm import Session
from app.db import get_db
from app.models import Task, ProjectMember,AuditLog,User,AgentRun
from app.services.auth import get_current_user
from pydantic import BaseModel

router = APIRouter()

#--- Manual Task Creation---
class TaskCreate(BaseModel):
    title:str
    description:str
    assigned_to:int

@router.post("/projects/{project_id}/tasks")
def create_task(project_id: int,request:TaskCreate ,db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    member=db.query(ProjectMember).filter_by(project_id=project_id,user_id=current_user.id).first()
    if not member:
        raise HTTPException(status_code=403,detail="You are not authorized to create tasks in this project")
    task=Task(
        project_id=project_id,
        title=request.title,
        description=request.description,
        assigned_to=request.assigned_to,
        status="To Do"
    )
    db.add(task)
    db.commit()
    db.refresh(task)

    log=AuditLog(project_id=project_id,user_id=current_user.id,action=f"Task {task.id} created",details=task.title)
    db.add(log)
    db.commit()
    return task

@router.get("/projects/{project_id}/tasks")
def list_tasks(project_id:int,db:Session=Depends(get_db),current_user: User = Depends(get_current_user)):
    member=db.query(ProjectMember).filter_by(project_id=project_id,user_id=current_user.id).first()
    if not member:
        raise HTTPException(status_code=403,detail="You are not authorized to view tasks in this project")

    tasks=db.query(Task).filter_by(project_id=project_id).all()
    return tasks

#---Update Tasks---

class TaskUpdate(BaseModel):
    status: str

@router.put("/tasks/{task_id}")
def update_task_status(task_id:int,request:TaskUpdate,db:Session=Depends(get_db),current_user: User = Depends(get_current_user)):
    task=db.query(Task).filter(Task.id==task_id).first()
    if not task:
        raise HTTPException(status_code=404,detail="Task not found")

    task.status = request.status
    db.commit()
    db.refresh(task)

    log = AuditLog(
        project_id=task.project_id,
        user_id=current_user.id,
        action=f"Task {task.id} status updated to {task.status}",
        details=task.title
    )
    db.add(log)
    db.commit()

    return task

# --- Assign task ---
class TaskAssign(BaseModel):
    assigned_to: int

@router.put("/tasks/{task_id}/assign")
def assign_task(task_id: int, request: TaskAssign, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    task = db.query(Task).filter(Task.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    task.assigned_to = request.assigned_to
    db.commit()
    db.refresh(task)

    log = AuditLog(project_id=task.project_id, user_id=current_user.id, action="assigned task", details=f"{task.title} → user {task.assigned_to}")
    db.add(log)
    db.commit()

    return task


# --- Trigger Developer Agent on Task ---
@router.post("/projects/{project_id}/tasks/{task_id}/run-agent")
def trigger_task_agent(
    project_id: int,
    task_id: int,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    from app.services.agent_service import AgentService

    # Verify user is project member
    member = db.query(ProjectMember).filter_by(project_id=project_id, user_id=current_user.id).first()
    if not member:
        raise HTTPException(status_code=403, detail="Not authorized to run agent in this project")
    
    # Check if task exists
    task = db.query(Task).filter_by(id=task_id, project_id=project_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    # Create AgentRun record
    run = AgentRun(project_id=project_id, task_id=task_id, status="active")
    db.add(run)
    db.commit()
    db.refresh(run)

    # Initialize the AgentService
    agent = AgentService(db, project_id, current_user.id, run.id)

    # Execute agent in background task
    background_tasks.add_task(agent.execute_agent_loop, task_id)

    # Audit log
    log = AuditLog(
        project_id=project_id,
        user_id=current_user.id,
        action="Triggered AI Developer Agent",
        details=f"Agent Run {run.id} started for task: {task.title}"
    )
    db.add(log)
    db.commit()

    return {"status": "ok", "run_id": run.id, "message": "Agent execution started in background"}