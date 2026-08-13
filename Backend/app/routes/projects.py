from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.db import get_db
from app.models import Project, ProjectMember,User
from app.services.auth import get_current_user
from pydantic import BaseModel

router = APIRouter()

class ProjectCreate(BaseModel):
    name: str
    description: str = ""

@router.post("/createProjects")
def create_project(request: ProjectCreate,db: Session=Depends(get_db),current_user: User = Depends(get_current_user)):
    project = Project(
        name=request.name,
        description=request.description,
        owner_id=current_user.id
    )
    db.add(project)
    db.commit()
    db.refresh(project)

    member= ProjectMember(
        project_id=project.id,
        user_id=current_user.id,
        role="owner"
    )
    db.add(member)
    db.commit()
    db.refresh(member)

    return project

@router.get("/ListProjects")
def list_projects(db:Session=Depends(get_db),current_user: User = Depends(get_current_user)):
    projects=db.query(Project).join(ProjectMember).filter(ProjectMember.user_id==current_user.id).all()
    if not projects:
        raise HTTPException(status_code=404, detail="No projects found")
    return projects

@router.get("/{project_id}/audits")
def list_audits(project_id: int, db: Session = Depends(get_db)):
    from app.models import AuditLog
    return db.query(AuditLog).filter(AuditLog.project_id == project_id).order_by(AuditLog.created_at.desc()).all()

 