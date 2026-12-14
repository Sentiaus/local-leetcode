import time
import traceback

import brute_force
import db
from parse_examples import find_starter_shape

PRIORITY_OPENED = 1
PRIORITY_BACKGROUND = 0


def get_active_job(connection, question_id):
    row = connection.execute(
        "SELECT * FROM jobs WHERE question_id = ? AND status IN ('queued', 'running')",
        (question_id,),
    ).fetchone()
    return dict(row) if row else None


def get_latest_job(connection, question_id):
    row = connection.execute(
        "SELECT * FROM jobs WHERE question_id = ? ORDER BY id DESC LIMIT 1",
        (question_id,),
    ).fetchone()
    return dict(row) if row else None


def enqueue_job(connection, question_id, priority):
    """Queues brute force generation, or raises the priority of the question's queued job. Caller commits."""
    active = get_active_job(connection, question_id)
    if active is not None:
        if active["status"] == "queued" and priority > active["priority"]:
            connection.execute("UPDATE jobs SET priority = ? WHERE id = ?", (priority, active["id"]))
        return active["id"]
    cursor = connection.execute(
        "INSERT INTO jobs (question_id, status, priority) VALUES (?, 'queued', ?)",
        (question_id, priority),
    )
    return cursor.lastrowid


def claim_next_job(connection):
    row = connection.execute(
        "SELECT * FROM jobs WHERE status = 'queued' ORDER BY priority DESC, id ASC LIMIT 1"
    ).fetchone()
    if row is None:
        return None
    connection.execute(
        "UPDATE jobs SET status = 'running', started_at = CURRENT_TIMESTAMP WHERE id = ?",
        (row["id"],),
    )
    connection.commit()
    return dict(row)


def finish_job(connection, job_id, status, error):
    connection.execute(
        "UPDATE jobs SET status = ?, error = ?, finished_at = CURRENT_TIMESTAMP WHERE id = ?",
        (status, error, job_id),
    )
    connection.commit()


def process_job(connection, job):
    question = db.get_question_by_id(connection, job["question_id"])
    shape = find_starter_shape(question["python_starter"])
    if shape is None:
        raise brute_force.BruteForceFailed("This question's starter code shape is not supported")
    example_tests = db.get_test_cases(connection, question["id"], "example")

    result = brute_force.generate_brute_force(question, example_tests)
    inputs = brute_force.generate_inputs(question, shape, example_tests)
    generated_tests = brute_force.build_generated_tests(result["code"], shape, inputs)

    db.save_brute_force(connection, question["id"], result["code"], "llm", result["verified"])
    db.replace_generated_tests(connection, question["id"], generated_tests)
    connection.commit()


def run_worker():
    """Processes one job at a time, forever. The model runs on one GPU, so parallel jobs would only slow each other down."""
    connection = db.get_connection()
    # Jobs left 'running' by a previous shutdown never finished; put them back in the queue.
    connection.execute("UPDATE jobs SET status = 'queued', started_at = NULL WHERE status = 'running'")
    connection.commit()

    while True:
        job = claim_next_job(connection)
        if job is None:
            time.sleep(1)
            continue
        try:
            process_job(connection, job)
            finish_job(connection, job["id"], "done", None)
        except brute_force.BruteForceFailed as error:
            connection.rollback()
            finish_job(connection, job["id"], "failed", str(error))
        except Exception as error:
            connection.rollback()
            traceback.print_exc()
            finish_job(connection, job["id"], "failed", f"Unexpected error: {error}")
