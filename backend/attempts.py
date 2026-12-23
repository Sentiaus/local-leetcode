"""Timed attempts at a question and the runs made during them.

An attempt starts on the first edit, can be paused, and ends when every test passes (solved) or the user
resets the timer. Each Run tests click is saved with a snapshot of the code. Runs made with no attempt in
progress (for example, running restored code without editing it) are saved with no attempt.
"""
import time

STOPWATCH = "stopwatch"
INTERVIEW = "interview"
TIMER_MODES = [STOPWATCH, INTERVIEW]
INTERVIEW_LIMIT_SECONDS = {"Easy": 15 * 60, "Medium": 30 * 60, "Hard": 45 * 60}


def now():
    return time.time()


def elapsed_seconds(attempt, at_time):
    if attempt["ended_at"] is not None:
        return attempt["elapsed_seconds"]
    stop = attempt["paused_at"] if attempt["paused_at"] is not None else at_time
    return stop - attempt["started_at"] - attempt["paused_seconds"]


def get_timer_mode(connection):
    row = connection.execute("SELECT value FROM settings WHERE key = 'timer_mode'").fetchone()
    return row["value"] if row else STOPWATCH


def set_timer_mode(connection, mode):
    connection.execute(
        "INSERT INTO settings (key, value) VALUES ('timer_mode', ?) ON CONFLICT (key) DO UPDATE SET value = excluded.value",
        (mode,),
    )


def get_active_attempt(connection, question_id):
    row = connection.execute(
        "SELECT * FROM attempts WHERE question_id = ? AND ended_at IS NULL ORDER BY id DESC LIMIT 1",
        (question_id,),
    ).fetchone()
    return dict(row) if row else None


def get_latest_attempt(connection, question_id):
    row = connection.execute(
        "SELECT * FROM attempts WHERE question_id = ? ORDER BY id DESC LIMIT 1",
        (question_id,),
    ).fetchone()
    return dict(row) if row else None


def start_attempt(connection, question_id, difficulty):
    """Starts an attempt, or returns the one already in progress."""
    active = get_active_attempt(connection, question_id)
    if active is not None:
        return active
    mode = get_timer_mode(connection)
    time_limit = INTERVIEW_LIMIT_SECONDS[difficulty] if mode == INTERVIEW else None
    connection.execute(
        "INSERT INTO attempts (question_id, mode, time_limit_seconds, started_at) VALUES (?, ?, ?, ?)",
        (question_id, mode, time_limit, now()),
    )
    return get_active_attempt(connection, question_id)


def pause_attempt(connection, attempt):
    if attempt["paused_at"] is None:
        connection.execute("UPDATE attempts SET paused_at = ? WHERE id = ?", (now(), attempt["id"]))


def resume_attempt(connection, attempt):
    if attempt["paused_at"] is not None:
        connection.execute(
            "UPDATE attempts SET paused_seconds = paused_seconds + ?, paused_at = NULL WHERE id = ?",
            (now() - attempt["paused_at"], attempt["id"]),
        )


def end_attempt(connection, attempt, solved):
    at_time = now()
    connection.execute(
        "UPDATE attempts SET ended_at = ?, solved = ?, elapsed_seconds = ? WHERE id = ?",
        (at_time, int(solved), elapsed_seconds(attempt, at_time), attempt["id"]),
    )


def save_run(connection, question_id, code, passed, total):
    """Saves a run under the attempt in progress, if any, and ends that attempt as solved when every test passed."""
    attempt = get_active_attempt(connection, question_id)
    at_time = now()
    attempt_id = attempt["id"] if attempt else None
    elapsed = elapsed_seconds(attempt, at_time) if attempt else None
    connection.execute(
        "INSERT INTO runs (question_id, attempt_id, code, passed, total, elapsed_seconds, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (question_id, attempt_id, code, passed, total, elapsed, at_time),
    )
    if attempt is not None and total > 0 and passed == total:
        end_attempt(connection, attempt, solved=True)


def get_history(connection, question_id):
    """Attempts newest first, each with its runs, plus runs made outside any attempt."""
    attempts = [dict(row) for row in connection.execute(
        "SELECT * FROM attempts WHERE question_id = ? ORDER BY id DESC", (question_id,)
    )]
    runs = [dict(row) for row in connection.execute(
        "SELECT * FROM runs WHERE question_id = ? ORDER BY id DESC", (question_id,)
    )]
    at_time = now()
    for attempt in attempts:
        attempt["elapsed_seconds"] = elapsed_seconds(attempt, at_time)
        attempt["runs"] = [run for run in runs if run["attempt_id"] == attempt["id"]]
    other_runs = [run for run in runs if run["attempt_id"] is None]
    return {"attempts": attempts, "other_runs": other_runs}
