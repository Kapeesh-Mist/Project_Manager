from sqlalchemy import Column, Integer, String, Text, ForeignKey, TIMESTAMP
from sqlalchemy.orm import relationship, declarative_base
from datetime import datetime

Base = declarative_base()

# -------------------------
# Users
# -------------------------
class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(50), unique=True, nullable=False)
    email = Column(String(100), unique=True, nullable=False)
    hashed_password = Column(Text, nullable=False)
    created_at = Column(TIMESTAMP, default=datetime.utcnow)

    projects = relationship("Project", back_populates="owner")
    tasks = relationship("Task", back_populates="assignee")
    chat_messages = relationship("ChatMessage", back_populates="user")
    ai_chats = relationship("AIChat", back_populates="user")
    audit_logs = relationship("AuditLog", back_populates="user")
    memberships = relationship("ProjectMember", back_populates="user")


# -------------------------
# Projects
# -------------------------
class Project(Base):
    __tablename__ = "projects"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)
    description = Column(Text)
    owner_id = Column(Integer, ForeignKey("users.id"))
    created_at = Column(TIMESTAMP, default=datetime.utcnow)

    owner = relationship("User", back_populates="projects")
    tasks = relationship("Task", back_populates="project")
    workflows = relationship("Workflow", back_populates="project")
    ai_main_chat = relationship("AIMainChat", back_populates="project", uselist=False)
    ai_chats = relationship("AIChat", back_populates="project")
    chat_messages = relationship("ChatMessage", back_populates="project")
    audit_logs = relationship("AuditLog", back_populates="project")
    members = relationship("ProjectMember", back_populates="project")

class ProjectMember(Base):
    __tablename__ = "project_members"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("projects.id", ondelete="CASCADE"))
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"))
    role = Column(String(50), nullable=False)
    created_at = Column(TIMESTAMP, default=datetime.utcnow)

    project = relationship("Project", back_populates="members")
    user = relationship("User", back_populates="memberships")

# -------------------------
# Main AI Chat (Core Idea)
# -------------------------
class AIMainChat(Base):
    __tablename__ = "ai_main_chat"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("projects.id", ondelete="CASCADE"))
    owner_id = Column(Integer, ForeignKey("users.id"))
    context = Column(Text, nullable=False)
    created_at = Column(TIMESTAMP, default=datetime.utcnow)

    project = relationship("Project", back_populates="ai_main_chat")


# -------------------------
# AI Chats (Shared Q&A)
# -------------------------
class AIChat(Base):
    __tablename__ = "ai_chats"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("projects.id", ondelete="CASCADE"))
    user_id = Column(Integer, ForeignKey("users.id"))
    question = Column(Text, nullable=False)
    answer = Column(Text, nullable=False)
    created_at = Column(TIMESTAMP, default=datetime.utcnow)

    project = relationship("Project", back_populates="ai_chats")
    user = relationship("User", back_populates="ai_chats")


# -------------------------
# Workflows
# -------------------------
class Workflow(Base):
    __tablename__ = "workflows"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("projects.id", ondelete="CASCADE"))
    title = Column(String(100), nullable=False)
    description = Column(Text)
    created_at = Column(TIMESTAMP, default=datetime.utcnow)

    project = relationship("Project", back_populates="workflows")
    todos = relationship("Todo", back_populates="workflow")


# -------------------------
# Todos (Atomic Steps)
# -------------------------
class Todo(Base):
    __tablename__ = "todos"

    id = Column(Integer, primary_key=True, index=True)
    workflow_id = Column(Integer, ForeignKey("workflows.id", ondelete="CASCADE"))
    title = Column(String(100), nullable=False)
    status = Column(String(20), default="pending")
    created_at = Column(TIMESTAMP, default=datetime.utcnow)

    workflow = relationship("Workflow", back_populates="todos")


# -------------------------
# Tasks (Kanban Board)
# -------------------------
class Task(Base):
    __tablename__ = "tasks"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("projects.id", ondelete="CASCADE"))
    title = Column(String(100), nullable=False)
    description = Column(Text)
    status = Column(String(20), default="todo")
    assigned_to = Column(Integer, ForeignKey("users.id"))
    created_at = Column(TIMESTAMP, default=datetime.utcnow)
    updated_at = Column(TIMESTAMP, default=datetime.utcnow)

    project = relationship("Project", back_populates="tasks")
    assignee = relationship("User", back_populates="tasks")


# -------------------------
# Chat Messages (Human ↔ Human)
# -------------------------
class ChatMessage(Base):
    __tablename__ = "chat_messages"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("projects.id", ondelete="CASCADE"))
    user_id = Column(Integer, ForeignKey("users.id"))
    message = Column(Text, nullable=False)
    created_at = Column(TIMESTAMP, default=datetime.utcnow)

    project = relationship("Project", back_populates="chat_messages")
    user = relationship("User", back_populates="chat_messages")


# -------------------------
# Audit Logs
# -------------------------
class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("projects.id", ondelete="CASCADE"))
    user_id = Column(Integer, ForeignKey("users.id"))
    action = Column(String(100), nullable=False)
    details = Column(Text)
    created_at = Column(TIMESTAMP, default=datetime.utcnow)

    project = relationship("Project", back_populates="audit_logs")
    user = relationship("User", back_populates="audit_logs")


# -------------------------
# Agent Runs (Orchestration)
# -------------------------
class AgentRun(Base):
    __tablename__ = "agent_runs"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("projects.id", ondelete="CASCADE"))
    task_id = Column(Integer, ForeignKey("tasks.id", ondelete="CASCADE"), nullable=True)
    status = Column(String(50), default="active")  # active, paused, completed, failed, awaiting_approval
    created_at = Column(TIMESTAMP, default=datetime.utcnow)
    updated_at = Column(TIMESTAMP, default=datetime.utcnow)

    project = relationship("Project")
    task = relationship("Task")
    steps = relationship("AgentStep", back_populates="run", cascade="all, delete-orphan")


# -------------------------
# Agent Steps (Human-in-the-loop proposals)
# -------------------------
class AgentStep(Base):
    __tablename__ = "agent_steps"

    id = Column(Integer, primary_key=True, index=True)
    run_id = Column(Integer, ForeignKey("agent_runs.id", ondelete="CASCADE"))
    narration = Column(Text, nullable=False)
    action_type = Column(String(50), nullable=False)  # edit_file, run_command, git_commit, git_push
    file_path = Column(String(255), nullable=True)
    code_diff = Column(Text, nullable=True)
    proposed_code = Column(Text, nullable=True)
    status = Column(String(50), default="pending")  # pending, approved, rejected, completed, failed
    created_at = Column(TIMESTAMP, default=datetime.utcnow)

    run = relationship("AgentRun", back_populates="steps")


# -------------------------
# Commit History (Undo/Redo Stack)
# -------------------------
class CommitState(Base):
    __tablename__ = "commit_states"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("projects.id", ondelete="CASCADE"))
    commit_hash = Column(String(100), nullable=False)
    description = Column(Text, nullable=True)
    parent_hash = Column(String(100), nullable=True)
    order_index = Column(Integer, nullable=False)  # To keep track of sequence
    created_at = Column(TIMESTAMP, default=datetime.utcnow)

    project = relationship("Project")

