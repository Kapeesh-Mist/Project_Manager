import os
import subprocess
import shutil
from sqlalchemy.orm import Session
from app.models import CommitState, AuditLog

class GitService:
    def __init__(self, repo_path: str):
        self.repo_path = os.path.abspath(repo_path)

    def _run(self, cmd: list[str]) -> str:
        """Run a git command in the repository directory."""
        result = subprocess.run(
            cmd,
            cwd=self.repo_path,
            capture_output=True,
            text=True,
            encoding="utf-8"
        )
        if result.returncode != 0:
            raise Exception(f"Git command failed: {' '.join(cmd)}\nError: {result.stderr.strip()}")
        return result.stdout.strip()

    def is_repo(self) -> bool:
        """Check if the directory is a git repository."""
        return os.path.isdir(os.path.join(self.repo_path, ".git"))

    def init_repo(self) -> str:
        """Initialize git repo, write standard .gitignore, and make initial commit."""
        if self.is_repo():
            return "Already a git repository."

        # Run init
        subprocess.run(["git", "init"], cwd=self.repo_path, capture_output=True)

        # Write standard .gitignore
        gitignore_path = os.path.join(self.repo_path, ".gitignore")
        if not os.path.exists(gitignore_path):
            with open(gitignore_path, "w", encoding="utf-8") as f:
                f.write(
                    "__pycache__/\n"
                    "*.py[cod]\n"
                    "venv/\n"
                    ".venv/\n"
                    "node_modules/\n"
                    ".env\n"
                    "dist/\n"
                    "build/\n"
                )

        # Initial commit
        self._run(["git", "add", "."])
        try:
            self._run(["git", "commit", "-m", "Initial commit from AI Project Manager"])
        except Exception:
            # If nothing to commit (e.g. empty dir), commit empty
            self._run(["git", "commit", "--allow-empty", "-m", "Initial empty commit from AI Project Manager"])
        
        # Ensure we are on 'main' branch
        try:
            self._run(["git", "checkout", "-b", "main"])
        except Exception:
            # Main might already exist or be checked out
            pass

        return "Repository initialized."

    def create_branch(self, branch_name: str) -> str:
        """Create and switch to a new branch."""
        try:
            self._run(["git", "checkout", "-b", branch_name])
        except Exception:
            # Branch might already exist, try checking it out
            self._run(["git", "checkout", branch_name])
        return f"Switched to branch {branch_name}"

    def get_current_branch(self) -> str:
        """Get current branch name."""
        return self._run(["git", "rev-parse", "--abbrev-ref", "HEAD"])

    def get_diff(self) -> str:
        """Get unified diff of current working directory changes."""
        # Check diff of staged & unstaged changes
        unstaged = self._run(["git", "diff"])
        staged = self._run(["git", "diff", "--cached"])
        
        diffs = []
        if unstaged:
            diffs.append(unstaged)
        if staged:
            diffs.append(staged)
            
        return "\n".join(diffs) if diffs else ""

    def get_commit_diff(self, commit_hash: str) -> str:
        """Get diff of a specific commit."""
        return self._run(["git", "show", commit_hash])

    def add_and_commit(self, message: str, project_id: int, db: Session, user_id: int) -> str:
        """Stage all changes, create a git commit, and save to CommitState stack."""
        self._run(["git", "add", "."])
        
        # Check if there are changes staged
        status = self._run(["git", "status", "--porcelain"])
        if not status:
            raise Exception("No changes to commit.")

        stdout = self._run(["git", "commit", "-m", message])
        commit_hash = self._run(["git", "rev-parse", "HEAD"])

        # Find the latest order index in CommitState for this project
        latest = db.query(CommitState).filter_by(project_id=project_id).order_by(CommitState.order_index.desc()).first()
        order_index = (latest.order_index + 1) if latest else 0

        # Save to database
        state = CommitState(
            project_id=project_id,
            commit_hash=commit_hash,
            description=message,
            parent_hash=latest.commit_hash if latest else None,
            order_index=order_index
        )
        db.add(state)
        db.commit()

        # Audit log
        log = AuditLog(
            project_id=project_id,
            user_id=user_id,
            action="git_commit",
            details=f"Committed changes: {message} ({commit_hash[:7]})"
        )
        db.add(log)
        db.commit()

        return commit_hash

    def undo_last_commit(self, project_id: int, db: Session, user_id: int) -> dict:
        """Undo last commit by resetting HEAD hard to the previous commit."""
        # Find current commit state in the database
        latest = db.query(CommitState).filter_by(project_id=project_id).order_by(CommitState.order_index.desc()).first()
        if not latest:
            raise Exception("No commits available to undo in history.")

        # Determine the parent commit we need to reset to
        parent_hash = latest.parent_hash
        if not parent_hash:
            # If no parent, reset to initial repo state or create a fresh empty state
            # Let's find git log first commit
            try:
                first_commit = self._run(["git", "rev-list", "--max-parents=0", "HEAD"])
                parent_hash = first_commit
            except Exception:
                raise Exception("Cannot undo the first commit of the repository.")

        # Reset hard to target commit
        self._run(["git", "reset", "--hard", parent_hash])

        # Delete from CommitState (but we can mark it or keep it for Redo! Wait, to support Redo,
        # we shouldn't delete it completely, or we can mark it as undone, or just delete it from active stack
        # but keep it in a session variable. Better: we can leave it in db but just keep a pointer,
        # or delete it from the CommitState stack and return its details so that the frontend/agent
        # knows what was undone. Actually, if we keep the record but store a flag like 'is_undone=True',
        # we can easily query it. But we didn't add an `is_undone` column in models.py.
        # Can we just query database records with an order_index higher than the current git HEAD?
        # Yes! Or we can delete it from the database table but keep a temporary redo stack,
        # OR we can keep it in the table and the "active head" is determined by current git HEAD.
        # Let's just delete the record from database CommitState table and return it in the response,
        # and store it in a local memory stack or return it to the caller to push to a redo stack.
        # Let's delete it so the CommitState table represents the exact git history, and return the undone record details.)
        
        undone_info = {
            "commit_hash": latest.commit_hash,
            "description": latest.description,
            "parent_hash": latest.parent_hash,
            "order_index": latest.order_index
        }

        db.delete(latest)
        db.commit()

        # Log audit
        log = AuditLog(
            project_id=project_id,
            user_id=user_id,
            action="git_undo",
            details=f"Undid commit: {latest.description} ({latest.commit_hash[:7]})"
        )
        db.add(log)
        db.commit()

        return undone_info

    def redo_commit(self, project_id: int, commit_hash: str, description: str, db: Session, user_id: int) -> str:
        """Redo by hard resetting to the previously undone commit hash."""
        # Reset hard to the target commit hash (which git still knows)
        self._run(["git", "reset", "--hard", commit_hash])

        # Restore database record
        latest = db.query(CommitState).filter_by(project_id=project_id).order_by(CommitState.order_index.desc()).first()
        order_index = (latest.order_index + 1) if latest else 0

        state = CommitState(
            project_id=project_id,
            commit_hash=commit_hash,
            description=description,
            parent_hash=latest.commit_hash if latest else None,
            order_index=order_index
        )
        db.add(state)
        db.commit()

        # Log audit
        log = AuditLog(
            project_id=project_id,
            user_id=user_id,
            action="git_redo",
            details=f"Redid commit: {description} ({commit_hash[:7]})"
        )
        db.add(log)
        db.commit()

        return commit_hash

    def create_mock_pr(self, branch_name: str, base_branch: str = "main") -> dict:
        """Create a mock PR log details and explain diff."""
        diff = self._run(["git", "diff", f"{base_branch}...{branch_name}"])
        pr_number = 1
        return {
            "pr_number": pr_number,
            "pr_url": f"https://github.com/mock-owner/mock-repo/pull/{pr_number}",
            "title": f"Merge {branch_name} into {base_branch}",
            "diff_summary": f"Unified diff length: {len(diff)} characters",
            "diff": diff
        }
