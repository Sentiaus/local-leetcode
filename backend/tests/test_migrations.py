import json
import os

import db


def make_old_database(monkeypatch, tmp_path):
    """A database as it was before migrations existed: version 0, no judging_tags column."""
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "app.db"))
    connection = db.get_connection()
    db.create_tables(connection)
    examples = [{"example_text": "Explanation: Notice that the order of the output and the order of the triplets does not matter."}]
    connection.execute(
        """
        INSERT INTO questions (slug, title, difficulty, topics, description, examples, constraints, hints, follow_ups, python_starter, source)
        VALUES ('3sum', '3Sum', 'Medium', '[]', 'Return all the triplets.', ?, '[]', '[]', '[]', 'class Solution: ...', 'bank')
        """,
        (json.dumps(examples),),
    )
    connection.commit()
    return connection


def test_migration_adds_and_fills_judging_tags(monkeypatch, tmp_path):
    connection = make_old_database(monkeypatch, tmp_path)
    db.run_migrations(connection)
    row = connection.execute("SELECT judging_tags FROM questions WHERE slug = '3sum'").fetchone()
    assert json.loads(row["judging_tags"]) == ["any-order", "inner-any-order"]
    assert connection.execute("PRAGMA user_version").fetchone()[0] == len(db.MIGRATIONS)


def test_migration_backs_up_a_database_that_has_data(monkeypatch, tmp_path):
    connection = make_old_database(monkeypatch, tmp_path)
    db.run_migrations(connection)
    assert os.path.exists(tmp_path / "app.db.backup-v0")


def test_running_migrations_twice_changes_nothing(monkeypatch, tmp_path):
    connection = make_old_database(monkeypatch, tmp_path)
    db.run_migrations(connection)
    db.run_migrations(connection)
    assert connection.execute("PRAGMA user_version").fetchone()[0] == len(db.MIGRATIONS)


def test_fresh_database_gets_the_same_structure(monkeypatch, tmp_path):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "fresh.db"))
    connection = db.get_connection()
    db.create_tables(connection)
    db.run_migrations(connection)
    columns = [row["name"] for row in connection.execute("PRAGMA table_info(questions)")]
    assert "judging_tags" in columns
    assert not os.path.exists(tmp_path / "fresh.db.backup-v0")
