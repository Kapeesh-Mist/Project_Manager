import os
import shutil
import stat
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.models import Base, Project, Task, AgentRun, AgentStep, CommitState
from app.services.git_service import GitService

# Set up a local test sqlite database
TEST_DATABASE_URL = "sqlite:///./test.db"

def remove_readonly(func, path, excinfo):
    """Helper to clear read-only flag on Windows when rmtree fails."""
    try:
        os.chmod(path, stat.S_IWRITE)
        func(path)
    except Exception:
        pass

@pytest.fixture(scope="module")
def db_session():
    engine = create_engine(TEST_DATABASE_URL, connect_args={"check_same_thread": False})
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()  # Dispose pool to release file lock on Windows
        if os.path.exists("./test.db"):
            try:
                os.remove("./test.db")
            except Exception:
                pass

def test_db_models(db_session):
    # Test creation of Project
    project = Project(name="Test Project", description="Testing models")
    db_session.add(project)
    db_session.commit()
    assert project.id is not None
    assert project.name == "Test Project"

def test_git_service_mock_or_local():
    # Test git service init on a temp folder
    temp_dir = "./test_git_repo"
    if os.path.exists(temp_dir):
        shutil.rmtree(temp_dir, onerror=remove_readonly)
    os.makedirs(temp_dir)

    try:
        git = GitService(repo_path=temp_dir)
        assert not git.is_repo()
        
        status = git.init_repo()
        assert git.is_repo()
        assert "initialized" in status.lower()

        # Test branch creation
        branch_msg = git.create_branch("feature/test")
        assert "switched" in branch_msg.lower()
        assert git.get_current_branch() == "feature/test"
    finally:
        if os.path.exists(temp_dir):
            shutil.rmtree(temp_dir, onerror=remove_readonly)
