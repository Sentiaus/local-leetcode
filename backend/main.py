import json
import mimetypes
import os
import threading
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

import attempts
import brute_force
import db
import jobs
import judge
import llm
import validate
from parse_examples import find_starter_shape


@asynccontextmanager
async def lifespan(app):
    connection = db.get_connection()
    db.create_tables(connection)
    db.run_migrations(connection)
    db.import_bank(connection)
    connection.close()
    threading.Thread(target=jobs.run_worker, daemon=True).start()
    yield


# The slim Python image doesn't know .webp, so it would be served as text/plain.
mimetypes.add_type("image/webp", ".webp")

app = FastAPI(title="local-leetcode", lifespan=lifespan)
app.mount("/bank-images", StaticFiles(directory="bank/images"), name="bank-images")


@app.get("/api/health")
def get_health():
    return {"status": "ok"}


@app.get("/api/questions")
def list_questions():
    connection = db.get_connection()
    rows = connection.execute(
        """
        SELECT q.slug, q.frontend_id, q.title, q.difficulty, q.topics, q.source, p.status
        FROM questions q
        LEFT JOIN progress p ON p.question_id = q.id
        WHERE q.python_starter IS NOT NULL
        ORDER BY q.id
        """
    ).fetchall()
    connection.close()
    questions = []
    for row in rows:
        question = dict(row)
        question["topics"] = json.loads(question["topics"])
        questions.append(question)
    return questions


@app.get("/api/questions/{slug}")
def get_question(slug: str):
    connection = db.get_connection()
    question = db.get_question_by_slug(connection, slug)
    if question is None:
        connection.close()
        raise HTTPException(status_code=404, detail="Question not found")
    question["test_cases"] = db.get_test_cases(connection, question["id"])
    question["status"] = db.get_progress_status(connection, question["id"])
    connection.close()
    return question


@app.post("/api/questions", status_code=201)
async def add_question(request: Request):
    try:
        question = json.loads(await request.body())
    except json.JSONDecodeError:
        raise HTTPException(status_code=400, detail={"errors": ["File is not valid JSON"]})

    errors = validate.validate_question(question)
    if errors:
        raise HTTPException(status_code=400, detail={"errors": errors})

    connection = db.get_connection()
    result = db.add_question(connection, question, "user")
    if result is None:
        connection.close()
        raise HTTPException(
            status_code=409,
            detail={"errors": [f"A question with slug '{question['problem_slug']}' already exists"]},
        )
    jobs.enqueue_job(connection, result["id"], jobs.PRIORITY_BACKGROUND)
    connection.commit()
    connection.close()
    return {
        "slug": question["problem_slug"],
        "tests_added": result["tests_added"],
        "skipped_examples": result["skipped_examples"],
    }


class CodeRequest(BaseModel):
    code: str


@app.post("/api/questions/{slug}/run")
def run_question_tests(slug: str, body: CodeRequest):
    connection = db.get_connection()
    question = db.get_question_by_slug(connection, slug)
    if question is None:
        connection.close()
        raise HTTPException(status_code=404, detail="Question not found")
    test_cases = db.get_test_cases(connection, question["id"])
    verdict = judge.run_tests(body.code, question["python_starter"], question["judging_tags"], test_cases)
    all_passed = verdict["total"] > 0 and verdict["passed"] == verdict["total"]
    db.save_draft(connection, question["id"], body.code)
    db.record_run(connection, question["id"], all_passed)
    attempts.save_run(connection, question["id"], body.code, verdict["passed"], verdict["total"])
    connection.commit()
    connection.close()
    return verdict


def get_question_or_404(connection, slug):
    question = db.get_question_by_slug(connection, slug)
    if question is None:
        connection.close()
        raise HTTPException(status_code=404, detail="Question not found")
    return question


@app.get("/api/questions/{slug}/draft")
def get_draft(slug: str):
    connection = db.get_connection()
    question = get_question_or_404(connection, slug)
    draft = db.get_draft(connection, question["id"])
    connection.close()
    return {"draft": draft}


@app.put("/api/questions/{slug}/draft", status_code=204)
def save_draft(slug: str, body: CodeRequest):
    connection = db.get_connection()
    question = get_question_or_404(connection, slug)
    db.save_draft(connection, question["id"], body.code)
    connection.commit()
    connection.close()


def describe_attempt(attempt):
    """The attempt with its elapsed time worked out now, so the UI can keep the clock ticking from there."""
    if attempt is None:
        return None
    described = dict(attempt)
    described["elapsed_seconds"] = attempts.elapsed_seconds(attempt, attempts.now())
    described["solved"] = bool(attempt["solved"])
    return described


@app.get("/api/questions/{slug}/attempt")
def get_attempt(slug: str):
    """The attempt in progress, or the most recent one, so a solved question can show its solve time."""
    connection = db.get_connection()
    question = get_question_or_404(connection, slug)
    attempt = attempts.get_latest_attempt(connection, question["id"])
    connection.close()
    return {"attempt": describe_attempt(attempt)}


@app.post("/api/questions/{slug}/attempt/start")
def start_attempt(slug: str):
    connection = db.get_connection()
    question = get_question_or_404(connection, slug)
    attempt = attempts.start_attempt(connection, question["id"], question["difficulty"])
    connection.commit()
    connection.close()
    return {"attempt": describe_attempt(attempt)}


def change_active_attempt(slug, action):
    connection = db.get_connection()
    question = get_question_or_404(connection, slug)
    attempt = attempts.get_active_attempt(connection, question["id"])
    if attempt is None:
        connection.close()
        raise HTTPException(status_code=404, detail="No attempt in progress")
    action(connection, attempt)
    connection.commit()
    latest = attempts.get_latest_attempt(connection, question["id"])
    connection.close()
    return {"attempt": describe_attempt(latest)}


@app.post("/api/questions/{slug}/attempt/pause")
def pause_attempt(slug: str):
    return change_active_attempt(slug, attempts.pause_attempt)


@app.post("/api/questions/{slug}/attempt/resume")
def resume_attempt(slug: str):
    return change_active_attempt(slug, attempts.resume_attempt)


@app.post("/api/questions/{slug}/attempt/reset")
def reset_attempt(slug: str):
    """Ends the attempt unsolved. The next edit starts a new one."""
    return change_active_attempt(slug, lambda connection, attempt: attempts.end_attempt(connection, attempt, solved=False))


@app.get("/api/questions/{slug}/history")
def get_history(slug: str):
    connection = db.get_connection()
    question = get_question_or_404(connection, slug)
    history = attempts.get_history(connection, question["id"])
    connection.close()
    for attempt in history["attempts"]:
        attempt["solved"] = bool(attempt["solved"])
    return history


class SettingsRequest(BaseModel):
    timer_mode: str


@app.get("/api/settings")
def get_settings():
    connection = db.get_connection()
    mode = attempts.get_timer_mode(connection)
    connection.close()
    return {"timer_mode": mode, "interview_limit_seconds": attempts.INTERVIEW_LIMIT_SECONDS}


@app.put("/api/settings")
def save_settings(body: SettingsRequest):
    if body.timer_mode not in attempts.TIMER_MODES:
        raise HTTPException(status_code=400, detail={"errors": [f"timer_mode must be one of {', '.join(attempts.TIMER_MODES)}"]})
    connection = db.get_connection()
    attempts.set_timer_mode(connection, body.timer_mode)
    connection.commit()
    connection.close()
    return get_settings()


@app.get("/api/questions/{slug}/brute-force")
def get_brute_force(slug: str):
    connection = db.get_connection()
    question = get_question_or_404(connection, slug)
    result = {
        "brute_force": db.get_brute_force(connection, question["id"]),
        "job": jobs.get_latest_job(connection, question["id"]),
    }
    connection.close()
    return result


@app.post("/api/questions/{slug}/brute-force/generate", status_code=202)
def generate_brute_force(slug: str):
    """Called by the UI when a question is opened. Does nothing if a brute force already exists."""
    connection = db.get_connection()
    question = get_question_or_404(connection, slug)
    if db.get_brute_force(connection, question["id"]) is None:
        jobs.enqueue_job(connection, question["id"], jobs.PRIORITY_OPENED)
        connection.commit()
    result = {
        "brute_force": db.get_brute_force(connection, question["id"]),
        "job": jobs.get_latest_job(connection, question["id"]),
    }
    connection.close()
    return result


class BruteForceEditRequest(BaseModel):
    code: str
    confirm_changes: bool = False


@app.put("/api/questions/{slug}/brute-force")
def edit_brute_force(slug: str, body: BruteForceEditRequest):
    connection = db.get_connection()
    question = get_question_or_404(connection, slug)
    if jobs.get_active_job(connection, question["id"]) is not None:
        connection.close()
        raise HTTPException(status_code=409, detail={"errors": ["A brute force is being generated for this question. Try again when it finishes."]})
    shape = find_starter_shape(question["python_starter"])
    if shape is None:
        connection.close()
        raise HTTPException(status_code=400, detail={"errors": ["This question's starter code shape is not supported"]})

    example_tests = db.get_test_cases(connection, question["id"], "example")
    if example_tests:
        passed, verdict = brute_force.check_against_examples(body.code, question, example_tests)
        if not passed:
            connection.close()
            raise HTTPException(
                status_code=400,
                detail={"errors": ["The brute force must pass every example test"], "results": verdict},
            )

    # Generated tests keep their inputs, but their expected outputs come from the new brute force.
    # Examples are often too few to catch a wrong edit, so changed outputs must be confirmed first.
    old_generated_tests = db.get_test_cases(connection, question["id"], "generated")
    new_generated_tests, changes = brute_force.recompute_generated_tests(
        body.code, shape, question["judging_tags"], old_generated_tests
    )
    if changes and not body.confirm_changes:
        connection.close()
        raise HTTPException(
            status_code=409,
            detail={
                "errors": [f"{len(changes)} of {len(old_generated_tests)} generated tests would change"],
                "changes": changes,
            },
        )

    db.save_brute_force(connection, question["id"], body.code, "user", bool(example_tests))
    db.replace_generated_tests(connection, question["id"], new_generated_tests)
    connection.commit()
    connection.close()
    return {
        "verified": bool(example_tests),
        "generated_tests_kept": len(new_generated_tests),
        "generated_tests_dropped": len(old_generated_tests) - len(new_generated_tests),
        "generated_tests_changed": len(changes),
    }


@app.delete("/api/test-cases/{test_case_id}", status_code=204)
def delete_generated_test(test_case_id: int):
    connection = db.get_connection()
    row = connection.execute("SELECT source FROM test_cases WHERE id = ?", (test_case_id,)).fetchone()
    if row is None:
        connection.close()
        raise HTTPException(status_code=404, detail="Test case not found")
    if row["source"] != "generated":
        connection.close()
        raise HTTPException(status_code=400, detail={"errors": ["Only generated tests can be deleted"]})
    connection.execute("DELETE FROM test_cases WHERE id = ?", (test_case_id,))
    connection.commit()
    connection.close()


@app.post("/api/brute-forces/generate-all", status_code=202)
def generate_all_brute_forces():
    """Queues every visible question that has no brute force yet. Not run by default; the whole bank takes hours."""
    connection = db.get_connection()
    rows = connection.execute(
        """
        SELECT id FROM questions
        WHERE python_starter IS NOT NULL
        AND id NOT IN (SELECT question_id FROM brute_forces)
        AND id NOT IN (SELECT question_id FROM jobs WHERE status IN ('queued', 'running'))
        ORDER BY id
        """
    ).fetchall()
    for row in rows:
        jobs.enqueue_job(connection, row["id"], jobs.PRIORITY_BACKGROUND)
    connection.commit()
    connection.close()
    return {"queued": len(rows)}


@app.get("/api/jobs")
def get_job_summary():
    connection = db.get_connection()
    counts = {"queued": 0, "running": 0, "done": 0, "failed": 0, "cancelled": 0}
    for row in connection.execute("SELECT status, COUNT(*) AS count FROM jobs GROUP BY status"):
        counts[row["status"]] = row["count"]
    running = connection.execute(
        """
        SELECT q.slug, j.started_at FROM jobs j JOIN questions q ON q.id = j.question_id
        WHERE j.status = 'running'
        """
    ).fetchone()
    connection.close()
    return {"counts": counts, "running": dict(running) if running else None}


@app.post("/api/jobs/cancel-queued")
def cancel_queued_jobs():
    """Stops a generate-all run. The job currently running is allowed to finish."""
    connection = db.get_connection()
    cursor = connection.execute(
        "UPDATE jobs SET status = 'cancelled', finished_at = CURRENT_TIMESTAMP WHERE status = 'queued'"
    )
    connection.commit()
    connection.close()
    return {"cancelled": cursor.rowcount}


@app.get("/api/llm/ping")
def ping_llm():
    reply = llm.ask_llm([{"role": "user", "content": "Reply with the single word: pong"}], 0, 10)
    return {"model": os.environ["LLM_MODEL"], "reply": reply}


# The built UI. Any path that isn't an API route or a real file gets index.html, so the
# browser-side router can handle URLs like /questions/two-sum on refresh.
if os.path.isdir("static"):
    app.mount("/assets", StaticFiles(directory="static/assets"), name="assets")

    @app.get("/{path:path}")
    def serve_ui(path: str):
        if path.startswith("api/"):
            raise HTTPException(status_code=404, detail="Not found")
        file_path = os.path.join("static", path)
        if path and os.path.isfile(file_path):
            return FileResponse(file_path)
        return FileResponse("static/index.html")
