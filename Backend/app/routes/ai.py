from fastapi import APIRouter, Depends, HTTPException
from app.services.ai_service import generate_tasks,web_search,classify_query,ai_chat as ai_chat_service,ai_generate_workflow
from app.services.auth import get_current_user
from app.db import get_db
from app.models import ProjectMember, Task, AuditLog, User,Project,AIChat,AIMainChat,Workflow
from pydantic import BaseModel
from sqlalchemy.orm import Session

router = APIRouter()

# ---- AI Task Generation ----

class AITaskRequest(BaseModel):
    context: str
    provider: str = "glm"  # default, can be "qwen"

@router.post("/projects/{project_id}/ai-generate-tasks")
def ai_generate_tasks(
    project_id: int,
    request: AITaskRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    # Check membership
    member = db.query(ProjectMember).filter_by(project_id=project_id, user_id=current_user.id).first()
    if not member:
        raise HTTPException(status_code=403, detail="Not a member of this project")

    # Try NVIDIA first, fallback to Ollama inside generate_tasks()
    try:
        generated_tasks = generate_tasks(request.context, provider=request.provider)
    except Exception as e:
        print("AI generation failed, falling back to Ollama:", e)
        from app.services.ai_service import ollama_fallback
        generated_tasks = ollama_fallback(request.context)

    created = []
    for t in generated_tasks:
        task = Task(
            project_id=project_id,
            title=t.get("title", "Untitled Task"),
            description=t.get("description", "")
        )
        db.add(task)
        db.commit()
        db.refresh(task)
        created.append(task)

        log = AuditLog(
            project_id=project_id,
            user_id=current_user.id,
            action="AI generated task",
            details=task.title
        )
        db.add(log)
        db.commit()

    return created

# --- AI Pitch Chat ---

@router.post("/projects/{project_id}/ai-chats")
def ai_chat_route(project_id: int, user_id: int, query: str, is_main_context: bool = False, db: Session = Depends(get_db)):
    # Step 1: classify
    classification = classify_query(query)
    if classification.startswith("UNSAFE"):
        return {"status": "blocked", "reason": classification}

    # Step 2: web search
    search_context = web_search(query)
    print("web search result:", search_context)

    # Step 3: AI answer
    answer = ai_chat_service(query, search_context)
    print("ai answer:", answer)
    # Step 4: store in ai_chats
    new_chat = AIChat(
        project_id=project_id,
        user_id=user_id,
        question=query,
        answer=answer,
        is_main_context=is_main_context
    )
    db.add(new_chat)
    db.commit()

    # Step 5: if owner + main context → update ai_main_chat
    project = db.query(Project).filter(Project.id == project_id).first()
    if project.owner_id == user_id and is_main_context:
        main_chat = AIMainChat(
            project_id=project_id,
            owner_id=user_id,
            context=answer
        )
        db.add(main_chat)
        db.commit()

    return {"status": "ok", "answer": answer}

#---AI workflow generation---

@router.post("/projects/{project_id}/workflows/ai-generate")
def generate_workflows(project_id: int, context: str, db: Session = Depends(get_db)):
    # Step 1: web search for supporting info
    search_context = web_search(context)

    # Step 2: AI generates workflow phases
    workflows = ai_generate_workflow(context, search_context)

    # Step 3: store in DB
    created = []
    for wf in workflows:
        new_wf = Workflow(
            project_id=project_id,
            title=wf.get("title"),
            description=wf.get("description")
        )
        db.add(new_wf)
        db.commit()
        db.refresh(new_wf)
        created.append({"id": new_wf.id, "title": new_wf.title})

    return {"status": "ok", "workflows": created}

#---Strategic and Fast mode---

@router.post("/projects/{project_id}/ai-plan")
def ai_plan(project_id: int, mode: str = "strategic", db: Session = Depends(get_db)):
    # Step 1: get latest main context
    main_chat = db.query(AIMainChat).filter_by(project_id=project_id).order_by(AIMainChat.created_at.desc()).first()
    if not main_chat:
        raise HTTPException(status_code=404, detail="No main context found for this project")
    context = main_chat.context

    # Step 2: web search for supporting info
    search_context = web_search(context)

    if mode == "fast":
        # Directly generate tasks from context
        tasks = generate_tasks(context)
        created_tasks = []
        for t in tasks:
            new_task = Task(project_id=project_id, title=t["title"], description=t["description"], status="todo")
            db.add(new_task)
            db.commit()
            db.refresh(new_task)
            created_tasks.append({"id": new_task.id, "title": new_task.title})
        return {"status": "ok", "mode": "fast", "tasks": created_tasks}

    elif mode == "strategic":
        # Generate workflows first
        workflows = ai_generate_workflow(context, search_context)
        created_workflows, created_tasks = [], []
        for wf in workflows:
            new_wf = Workflow(project_id=project_id, title=wf["title"], description=wf["description"])
            db.add(new_wf)
            db.commit()
            db.refresh(new_wf)
            created_workflows.append({"id": new_wf.id, "title": new_wf.title})

            # Generate tasks for each workflow
            tasks = generate_tasks(f"{wf['title']} - {wf['description']}")
            for t in tasks:
                new_task = Task(project_id=project_id, title=t["title"], description=t["description"], status="todo")
                db.add(new_task)
                db.commit()
                db.refresh(new_task)
                created_tasks.append({"id": new_task.id, "title": new_task.title})

        return {"status": "ok", "mode": "strategic", "workflows": created_workflows, "tasks": created_tasks}

#---AI Main chat refinement---
@router.post("/projects/{project_id}/ai-refine-context")
def ai_refine_context(project_id: int, selected_chat_ids: list[int] = [], db: Session = Depends(get_db)):
    chat_count = db.query(AIChat).filter_by(project_id=project_id).count()

    if chat_count <= 5:
        # Auto refinement
        latest_chat = db.query(AIChat).filter_by(project_id=project_id).order_by(AIChat.created_at.desc()).first()
        old_context = db.query(AIMainChat).filter_by(project_id=project_id).order_by(AIMainChat.created_at.desc()).first()
        refined_context = ai_chat_service(f"Refine:\n{old_context.context if old_context else ''}\n\nWith:\n{latest_chat.answer}", "")
    else:
        # Selective refinement
        if not selected_chat_ids:
            return {"status": "ok", "message": "No refinement performed"}
        selected_chats = db.query(AIChat).filter(AIChat.id.in_(selected_chat_ids)).all()
        combined_text = "\n".join([c.answer for c in selected_chats])
        old_context = db.query(AIMainChat).filter_by(project_id=project_id).order_by(AIMainChat.created_at.desc()).first()
        refined_context = ai_chat_service(f"Refine:\n{old_context.context if old_context else ''}\n\nWith:\n{combined_text}", "")

    new_main_chat = AIMainChat(project_id=project_id, context=refined_context)
    db.add(new_main_chat)
    db.commit()

    return {"status": "ok", "refined_context": refined_context}
