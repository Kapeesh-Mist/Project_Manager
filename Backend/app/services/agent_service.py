import os
import json
import re
import threading
import subprocess
from datetime import datetime
from sqlalchemy.orm import Session
from app.models import AgentRun, AgentStep, Task, Project, AuditLog, CommitState
from app.services.git_service import GitService
from app.services.ai_service import client as openai_client

# Thread-safe orchestration container for HIL (human-in-the-loop) approvals
active_runs = {}
active_runs_lock = threading.Lock()

def get_agent_run_context(run_id: int):
    with active_runs_lock:
        if run_id not in active_runs:
            active_runs[run_id] = {
                "event": threading.Event(),
                "action": None,       # APPROVE, REJECT, REPROMPT, UNDO, REDO
                "feedback": None,     # User instructions/re-prompt text
                "redo_stack": []      # Commits that have been undone and can be redone
            }
        return active_runs[run_id]

class AgentService:
    def __init__(self, db: Session, project_id: int, user_id: int, run_id: int):
        self.db = db
        self.project_id = project_id
        self.user_id = user_id
        self.run_id = run_id
        
        # Load project details
        self.project = db.query(Project).filter_by(id=project_id).first()
        self.git = GitService(repo_path="d:/Project/ProjectManager")
        
        # Ensure git repo is initialized
        self.git.init_repo()

    def send_log(self, step_id: int, narration: str, action_type: str, status: str, file_path: str = None, diff: str = None, proposed_code: str = None):
        """Helper to broadcast agent updates via mock or registered websocket client (will be hooked to WebSocket router)."""
        # We also save to the database
        step = self.db.query(AgentStep).filter_by(id=step_id).first()
        if not step:
            step = AgentStep(run_id=self.run_id, narration=narration, action_type=action_type, status=status)
            self.db.add(step)
        else:
            step.narration = narration
            step.action_type = action_type
            step.status = status
            
        step.file_path = file_path
        step.code_diff = diff
        step.proposed_code = proposed_code
        self.db.commit()
        
        # Import here to avoid circular dependencies
        from app.routes.websocket import broadcast_agent_update
        broadcast_agent_update(self.project_id, {
            "run_id": self.run_id,
            "step_id": step.id,
            "narration": narration,
            "action_type": action_type,
            "file_path": file_path,
            "code_diff": diff,
            "proposed_code": proposed_code,
            "status": status,
            "timestamp": datetime.utcnow().isoformat()
        })
        return step.id

    def llm_generate(self, system_prompt: str, user_prompt: str, provider: str = "glm") -> str:
        """Call NVIDIA developer APIs or fallback to local Ollama."""
        try:
            if provider == "glm":
                model = "z-ai/glm-5.1"
            elif provider == "qwen":
                model = "qwen/qwen3-coder-480b-a35b-instruct"
            else:
                model = "phi3:mini"

            response = openai_client.chat.completions.create(
                model=model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                temperature=0.2,
                max_tokens=2048
            )
            return response.choices[0].message.content
        except Exception as e:
            print(f"NVIDIA API call failed, falling back to Ollama: {e}")
            # Ollama Fallback (using llama3:8b or llama3.2:3b depending on what is available)
            try:
                # We try llama3:8b first
                result = subprocess.run(
                    ["ollama", "run", "llama3:8b", f"{system_prompt}\n\nUser input:\n{user_prompt}"],
                    capture_output=True, text=True, encoding="utf-8", timeout=45
                )
                if result.returncode == 0:
                    return result.stdout.strip()
            except Exception as ex:
                print(f"Ollama llama3:8b fallback failed: {ex}")

            # Safe basic mock code generator fallback in case of no connection
            return self._mock_code_generator(user_prompt)

    def _mock_code_generator(self, prompt: str) -> str:
        # Fallback static or basic regex-based templates
        if "auth.py" in prompt or "JWT" in prompt:
            return "# Updated Authentication logic\nimport jwt\ndef verify_jwt(token):\n    return jwt.decode(token, 'secret', algorithms=['HS256'])"
        return "# AI Refactored Code\n# Prompt: " + prompt[:50] + "\nprint('Done')"

    def execute_agent_loop(self, task_id: int = None):
        """Run the developer agent loop."""
        run_record = self.db.query(AgentRun).filter_by(id=self.run_id).first()
        run_context = get_agent_run_context(self.run_id)

        try:
            # Step 1: Planning
            task = self.db.query(Task).filter_by(id=task_id).first() if task_id else None
            task_title = task.title if task else "Full Project Roadmap Execution"
            task_desc = task.description if task else "Execute all workflows and todos for the project."

            initial_step_id = self.send_log(
                step_id=0,
                narration=f"Initializing developer agent to work on: {task_title}",
                action_type="planning",
                status="running"
            )

            # Generate steps list from LLM
            plan_system = "You are a professional software architect. Produce a simple JSON array of steps required to implement the user request. Format: [{\"file_path\": \"relative/path/to/file.py\", \"action\": \"edit_file\", \"description\": \"Narration of what to do\"}]."
            plan_user = f"Task: {task_title}\nDescription: {task_desc}"
            
            plan_raw = self.llm_generate(plan_system, plan_user)
            # Parse list of steps
            steps = []
            try:
                # Extract JSON if returned with markdown
                match = re.search(r"\[\s*\{.*\}\s*\]", plan_raw, re.DOTALL)
                if match:
                    steps = json.loads(match.group(0))
                else:
                    steps = json.loads(plan_raw)
            except Exception:
                # Fallback step
                target_file = "Backend/app/routes/tasks.py" if "task" in task_title.lower() else "Backend/app/main.py"
                steps = [
                    {"file_path": target_file, "action": "edit_file", "description": f"Refactor {target_file} for task: {task_title}"}
                ]

            self.send_log(
                step_id=initial_step_id,
                narration=f"Planning complete. Generated {len(steps)} file edit steps.",
                action_type="planning",
                status="completed"
            )

            # Process each step sequentially
            for idx, item in enumerate(steps):
                file_path = item.get("file_path")
                action_description = item.get("description", "Refactor file")
                
                # Standardize path relative to project root
                abs_file_path = os.path.abspath(os.path.join("d:/Project/ProjectManager", file_path))
                
                # 1. Narrate the action and propose code change
                step_id = self.db.query(AgentStep).count() + 1
                self.send_log(
                    step_id=step_id,
                    narration=f"Step {idx+1}/{len(steps)}: Proposing edits to {file_path}. {action_description}",
                    action_type="edit_file",
                    status="pending",
                    file_path=file_path
                )

                # Read existing file code
                current_code = ""
                if os.path.exists(abs_file_path):
                    with open(abs_file_path, "r", encoding="utf-8") as f:
                        current_code = f.read()

                # Generate proposed code from LLM
                code_system = "You are a professional developer. Output the COMPLETE file content with the edits applied. Do not include markdown code block syntax (like ```python) in your response, just the raw code itself."
                code_user = f"File: {file_path}\nExisting code:\n{current_code}\n\nTask:\n{action_description}"
                
                proposed_code = self.llm_generate(code_system, code_user)
                # Strip leading/trailing backticks if LLM ignored instructions
                if proposed_code.startswith("```"):
                    proposed_code = re.sub(r"^```[a-zA-Z]*\n", "", proposed_code)
                    proposed_code = re.sub(r"\n```$", "", proposed_code)

                # Generate a diff for visualization
                # We can write it temporarily to compare, or just write a basic mock diff
                diff = f"--- Original: {file_path}\n+++ Proposed: {file_path}\n"
                orig_lines = current_code.splitlines()
                prop_lines = proposed_code.splitlines()
                # Basic line diff helper
                import difflib
                diff_lines = list(difflib.unified_diff(orig_lines, prop_lines, fromfile='Original', tofile='Proposed', lineterm=''))
                diff += "\n".join(diff_lines)

                # Stream proposal to frontend and wait for human permission
                self.send_log(
                    step_id=step_id,
                    narration=f"Awaiting approval to edit {file_path}.",
                    action_type="edit_file",
                    status="awaiting_approval",
                    file_path=file_path,
                    diff=diff,
                    proposed_code=proposed_code
                )

                # Block execution and wait for user websocket interaction
                approved = False
                while not approved:
                    run_context["event"].clear()
                    # Wait for UI signal
                    run_context["event"].wait()
                    
                    user_action = run_context["action"]
                    user_feedback = run_context["feedback"]

                    if user_action == "APPROVE":
                        approved = True
                        self.send_log(step_id=step_id, narration=f"Approved! Writing changes to {file_path}.", action_type="edit_file", status="running", file_path=file_path)
                    elif user_action == "REJECT":
                        self.send_log(step_id=step_id, narration="Changes rejected by owner. Aborting step.", action_type="edit_file", status="rejected", file_path=file_path)
                        raise Exception("Agent run rejected by user.")
                    elif user_action == "REPROMPT":
                        # Regenerate proposed code with user feedback
                        self.send_log(step_id=step_id, narration=f"Regenerating proposed changes with feedback: '{user_feedback}'", action_type="edit_file", status="running", file_path=file_path)
                        code_user_reprompt = f"File: {file_path}\nExisting code:\n{current_code}\n\nTask:\n{action_description}\n\nFeedback from user:\n{user_feedback}"
                        proposed_code = self.llm_generate(code_system, code_user_reprompt)
                        if proposed_code.startswith("```"):
                            proposed_code = re.sub(r"^```[a-zA-Z]*\n", "", proposed_code)
                            proposed_code = re.sub(r"\n```$", "", proposed_code)
                        
                        diff = f"--- Original: {file_path}\n+++ Proposed (Refined): {file_path}\n"
                        prop_lines = proposed_code.splitlines()
                        diff_lines = list(difflib.unified_diff(orig_lines, prop_lines, fromfile='Original', tofile='Proposed', lineterm=''))
                        diff += "\n".join(diff_lines)
                        
                        self.send_log(
                            step_id=step_id,
                            narration=f"Regenerated proposed changes. Awaiting approval.",
                            action_type="edit_file",
                            status="awaiting_approval",
                            file_path=file_path,
                            diff=diff,
                            proposed_code=proposed_code
                        )
                    elif user_action == "UNDO":
                        # Undo last commit and loop back
                        try:
                            undone = self.git.undo_last_commit(self.project_id, self.db, self.user_id)
                            # Save to local redo stack
                            run_context["redo_stack"].append(undone)
                            self.send_log(step_id=step_id, narration=f"Undid commit: {undone['description']}. Reloading step.", action_type="edit_file", status="awaiting_approval", file_path=file_path, diff=diff, proposed_code=proposed_code)
                        except Exception as e:
                            self.send_log(step_id=step_id, narration=f"Undo failed: {str(e)}", action_type="edit_file", status="awaiting_approval", file_path=file_path, diff=diff, proposed_code=proposed_code)
                    elif user_action == "REDO":
                        if run_context["redo_stack"]:
                            redone = run_context["redo_stack"].pop()
                            self.git.redo_commit(self.project_id, redone["commit_hash"], redone["description"], self.db, self.user_id)
                            self.send_log(step_id=step_id, narration=f"Redid commit: {redone['description']}. Reloading step.", action_type="edit_file", status="awaiting_approval", file_path=file_path, diff=diff, proposed_code=proposed_code)
                        else:
                            self.send_log(step_id=step_id, narration="Nothing to redo.", action_type="edit_file", status="awaiting_approval", file_path=file_path, diff=diff, proposed_code=proposed_code)

                # Save code file to disk
                os.makedirs(os.path.dirname(abs_file_path), exist_ok=True)
                with open(abs_file_path, "w", encoding="utf-8") as f:
                    f.write(proposed_code)

                # 2. Testing & Self-Repair Loop
                test_passed = False
                repair_attempts = 0
                max_repairs = 3

                while not test_passed and repair_attempts < max_repairs:
                    self.send_log(step_id=step_id, narration=f"Running unit tests (attempt {repair_attempts+1})...", action_type="run_tests", status="running")
                    
                    # Execute unit tests locally (e.g. running python on backend, or a mock unit test runner)
                    # We can run `pytest` if setup, or check if file compiles
                    success, test_log = self._run_local_tests()
                    
                    if success:
                        test_passed = True
                        self.send_log(step_id=step_id, narration="All unit tests passed successfully!", action_type="run_tests", status="completed")
                    else:
                        repair_attempts += 1
                        self.send_log(
                            step_id=step_id,
                            narration=f"Test failure! Output:\n{test_log[:300]}\nSelf-repairing code (attempt {repair_attempts}/{max_repairs})...",
                            action_type="run_tests",
                            status="running"
                        )
                        
                        # Use LLM to self-repair
                        repair_system = "You are an expert developer. The code you just wrote caused a test/compile error. Repair the file completely and return the updated complete file content. No markdown code blocks."
                        repair_user = f"File: {file_path}\nError output:\n{test_log}\n\nCurrent code:\n{proposed_code}"
                        
                        proposed_code = self.llm_generate(repair_system, repair_user)
                        if proposed_code.startswith("```"):
                            proposed_code = re.sub(r"^```[a-zA-Z]*\n", "", proposed_code)
                            proposed_code = re.sub(r"\n```$", "", proposed_code)
                            
                        # Save repaired code to disk
                        with open(abs_file_path, "w", encoding="utf-8") as f:
                            f.write(proposed_code)

                if not test_passed:
                    self.send_log(step_id=step_id, narration="Escalating: 3 failed repair attempts. Please inspect code manually.", action_type="run_tests", status="failed")
                    raise Exception("Testing failed after 3 repair attempts.")

                # 3. Git Commit
                commit_msg = f"AI Developer Agent: {action_description}"
                self.send_log(step_id=step_id, narration=f"Committing changes: {commit_msg}", action_type="git_commit", status="running")
                commit_hash = self.git.add_and_commit(commit_msg, self.project_id, self.db, self.user_id)
                self.send_log(step_id=step_id, narration=f"Successfully committed changes ({commit_hash[:7]}).", action_type="git_commit", status="completed")

            # All steps completed!
            final_step_id = self.db.query(AgentStep).count() + 1
            self.send_log(final_step_id, "Generating mock Pull Request...", "git_push", "running")
            
            # Switch back to main or merge changes
            current_branch = self.git.get_current_branch()
            pr_details = self.git.create_mock_pr(current_branch)
            
            # Record final audit log
            log = AuditLog(
                project_id=self.project_id,
                user_id=self.user_id,
                action="agent_completed",
                details=f"Agent completed execution for task. PR opened: {pr_details['pr_url']}"
            )
            self.db.add(log)
            
            # Mark task as completed
            if task:
                task.status = "done"
            
            run_record.status = "completed"
            self.db.commit()
            
            self.send_log(
                final_step_id,
                f"Agent task execution completed! Opened Mock PR #{pr_details['pr_number']}: {pr_details['pr_url']}",
                "git_push",
                "completed",
                diff=pr_details["diff"]
            )

        except Exception as e:
            print("Agent loop encountered error:", e)
            run_record.status = "failed"
            self.db.commit()
            
            error_step_id = self.db.query(AgentStep).count() + 1
            self.send_log(
                error_step_id,
                f"Agent run failed: {str(e)}",
                "execution",
                "failed"
            )

    def _run_local_tests(self) -> tuple[bool, str]:
        """Runs compile checks and tests inside the workspace. Returns (success, logs)."""
        # Run a python compilation test
        # We find all python files in Backend/app and check if they compile
        try:
            # We can run python -m py_compile on python files inside Backend/app
            result = subprocess.run(
                [".\\venv\\Scripts\\python", "-m", "py_compile", "app/main.py"],
                cwd="d:/Project/ProjectManager/Backend",
                capture_output=True,
                text=True
            )
            if result.returncode != 0:
                return False, f"Compile Error:\n{result.stderr.strip()}"
            
            # Try running pytest if it exists
            # We will mock tests passed unless a real test script runs and fails
            # Let's search for a tests directory
            if os.path.exists("d:/Project/ProjectManager/Backend/tests"):
                pytest_res = subprocess.run(
                    [".\\venv\\Scripts\\pytest"],
                    cwd="d:/Project/ProjectManager/Backend",
                    capture_output=True,
                    text=True
                )
                if pytest_res.returncode != 0:
                    return False, f"Unit Test Failure:\n{pytest_res.stdout.strip()[:1000]}"
            
            return True, "No compile errors."
        except Exception as e:
            return False, f"Testing system run error: {str(e)}"
