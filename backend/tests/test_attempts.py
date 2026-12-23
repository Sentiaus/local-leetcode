import pytest

import attempts
import db


class FakeClock:
    def __init__(self):
        self.time = 1000.0

    def __call__(self):
        return self.time


@pytest.fixture
def setup(monkeypatch, tmp_path):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "app.db"))
    connection = db.get_connection()
    db.create_tables(connection)
    db.run_migrations(connection)
    connection.execute(
        """
        INSERT INTO questions (slug, title, difficulty, topics, description, examples, constraints, hints, follow_ups, python_starter, source)
        VALUES ('two-sum', 'Two Sum', 'Easy', '[]', 'd', '[]', '[]', '[]', '[]', 'class Solution: ...', 'bank')
        """
    )
    clock = FakeClock()
    monkeypatch.setattr(attempts, "now", clock)
    return connection, clock


def test_stopwatch_is_the_default_mode(setup):
    connection, clock = setup
    attempt = attempts.start_attempt(connection, 1, "Easy")
    assert attempt["mode"] == "stopwatch"
    assert attempt["time_limit_seconds"] is None


def test_interview_mode_sets_a_limit_by_difficulty(setup):
    connection, clock = setup
    attempts.set_timer_mode(connection, "interview")
    attempt = attempts.start_attempt(connection, 1, "Medium")
    assert attempt["mode"] == "interview"
    assert attempt["time_limit_seconds"] == 30 * 60


def test_starting_twice_keeps_the_same_attempt(setup):
    connection, clock = setup
    first = attempts.start_attempt(connection, 1, "Easy")
    clock.time += 60
    second = attempts.start_attempt(connection, 1, "Easy")
    assert first["id"] == second["id"]
    assert second["started_at"] == 1000.0


def test_paused_time_is_not_counted(setup):
    connection, clock = setup
    attempt = attempts.start_attempt(connection, 1, "Easy")
    clock.time += 100
    attempts.pause_attempt(connection, attempt)
    clock.time += 500
    attempt = attempts.get_active_attempt(connection, 1)
    assert attempts.elapsed_seconds(attempt, clock.time) == 100
    attempts.resume_attempt(connection, attempt)
    clock.time += 20
    attempt = attempts.get_active_attempt(connection, 1)
    assert attempts.elapsed_seconds(attempt, clock.time) == 120


def test_passing_run_ends_the_attempt_as_solved(setup):
    connection, clock = setup
    attempts.start_attempt(connection, 1, "Easy")
    clock.time += 30
    attempts.save_run(connection, 1, "code v1", passed=1, total=3)
    assert attempts.get_active_attempt(connection, 1) is not None
    clock.time += 45
    attempts.save_run(connection, 1, "code v2", passed=3, total=3)
    assert attempts.get_active_attempt(connection, 1) is None
    latest = attempts.get_latest_attempt(connection, 1)
    assert latest["solved"] == 1
    assert latest["elapsed_seconds"] == 75


def test_run_without_an_attempt_is_saved_on_its_own(setup):
    connection, clock = setup
    attempts.save_run(connection, 1, "restored code", passed=3, total=3)
    history = attempts.get_history(connection, 1)
    assert history["attempts"] == []
    assert len(history["other_runs"]) == 1
    assert history["other_runs"][0]["elapsed_seconds"] is None


def test_history_groups_runs_under_their_attempt(setup):
    connection, clock = setup
    attempts.start_attempt(connection, 1, "Easy")
    clock.time += 10
    attempts.save_run(connection, 1, "first", passed=0, total=3)
    attempts.end_attempt(connection, attempts.get_active_attempt(connection, 1), solved=False)
    attempts.start_attempt(connection, 1, "Easy")
    clock.time += 10
    attempts.save_run(connection, 1, "second", passed=3, total=3)
    history = attempts.get_history(connection, 1)
    assert [attempt["solved"] for attempt in history["attempts"]] == [1, 0]
    assert [run["code"] for run in history["attempts"][1]["runs"]] == ["first"]
    assert [run["code"] for run in history["attempts"][0]["runs"]] == ["second"]
