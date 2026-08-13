from services.ai_service import generate_tasks

context = "Build an AI project manager MVP with Kanban board, auth, and task assignment."
tasks = generate_tasks(context, provider="glm")  # or "qwen"

print(tasks)
