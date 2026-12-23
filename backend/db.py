import json
import os
import sqlite3

from judging_tags import detect_judging_tags
from parse_examples import parse_examples
from superscripts import restore_bank_question, restore_constraint, restore_description

DB_PATH = os.environ.get("DB_PATH", "/data/app.db")
BANK_PATH = os.environ.get("BANK_PATH", "/app/bank/merged_problems.json")
IMAGE_MAP_PATH = os.environ.get("IMAGE_MAP_PATH", "/app/bank/images/image_map.json")
IMAGE_URL_PREFIX = "/bank-images/"


def get_connection():
    connection = sqlite3.connect(DB_PATH, timeout=30)
    connection.row_factory = sqlite3.Row
    return connection


def create_tables(connection):
    # WAL lets the background worker write while API requests read.
    connection.execute("PRAGMA journal_mode=WAL")
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS questions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            slug TEXT NOT NULL UNIQUE,
            frontend_id TEXT,
            title TEXT NOT NULL,
            difficulty TEXT NOT NULL,
            topics TEXT NOT NULL,
            description TEXT NOT NULL,
            examples TEXT NOT NULL,
            constraints TEXT NOT NULL,
            hints TEXT NOT NULL,
            follow_ups TEXT NOT NULL,
            python_starter TEXT,
            source TEXT NOT NULL,
            skipped_examples TEXT NOT NULL DEFAULT '[]'
        )
        """
    )
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS test_cases (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            question_id INTEGER NOT NULL REFERENCES questions(id),
            kind TEXT NOT NULL,
            input TEXT NOT NULL,
            expected TEXT NOT NULL,
            source TEXT NOT NULL
        )
        """
    )
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS brute_forces (
            question_id INTEGER PRIMARY KEY REFERENCES questions(id),
            code TEXT NOT NULL,
            source TEXT NOT NULL,
            verified INTEGER NOT NULL,
            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS drafts (
            question_id INTEGER PRIMARY KEY REFERENCES questions(id),
            code TEXT NOT NULL,
            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS progress (
            question_id INTEGER PRIMARY KEY REFERENCES questions(id),
            status TEXT NOT NULL,
            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS jobs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            question_id INTEGER NOT NULL REFERENCES questions(id),
            status TEXT NOT NULL,
            priority INTEGER NOT NULL DEFAULT 0,
            error TEXT,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            started_at TEXT,
            finished_at TEXT
        )
        """
    )
    connection.commit()


def add_judging_tags_column(connection):
    connection.execute("ALTER TABLE questions ADD COLUMN judging_tags TEXT NOT NULL DEFAULT '[]'")
    rows = connection.execute("SELECT id, description, examples FROM questions").fetchall()
    for row in rows:
        tags = detect_judging_tags(row["description"], json.loads(row["examples"]))
        connection.execute("UPDATE questions SET judging_tags = ? WHERE id = ?", (json.dumps(tags), row["id"]))


def restore_bank_superscripts(connection):
    rows = connection.execute("SELECT id, description, constraints FROM questions WHERE source = 'bank'").fetchall()
    for row in rows:
        constraints = [restore_constraint(constraint) for constraint in json.loads(row["constraints"])]
        connection.execute(
            "UPDATE questions SET description = ?, constraints = ? WHERE id = ?",
            (restore_description(row["description"]), json.dumps(constraints), row["id"]),
        )


def add_attempt_tables(connection):
    # Times are Unix timestamps (seconds), so elapsed time is simple subtraction.
    connection.execute(
        """
        CREATE TABLE attempts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            question_id INTEGER NOT NULL REFERENCES questions(id),
            mode TEXT NOT NULL,
            time_limit_seconds INTEGER,
            started_at REAL NOT NULL,
            paused_at REAL,
            paused_seconds REAL NOT NULL DEFAULT 0,
            ended_at REAL,
            solved INTEGER NOT NULL DEFAULT 0,
            elapsed_seconds REAL
        )
        """
    )
    connection.execute(
        """
        CREATE TABLE runs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            question_id INTEGER NOT NULL REFERENCES questions(id),
            attempt_id INTEGER REFERENCES attempts(id),
            code TEXT NOT NULL,
            passed INTEGER NOT NULL,
            total INTEGER NOT NULL,
            elapsed_seconds REAL,
            created_at REAL NOT NULL
        )
        """
    )
    connection.execute("CREATE TABLE settings (key TEXT PRIMARY KEY, value TEXT NOT NULL)")


# Each migration changes an existing database's structure or fixes its stored data. They run in order, once each, on startup.
# SQLite's user_version records how many have run. Never edit or reorder one that has shipped; add a new one.
MIGRATIONS = [
    add_judging_tags_column,
    restore_bank_superscripts,
    add_attempt_tables,
]


def run_migrations(connection):
    version = connection.execute("PRAGMA user_version").fetchone()[0]
    if version >= len(MIGRATIONS):
        return
    has_questions = connection.execute("SELECT COUNT(*) FROM questions").fetchone()[0] > 0
    if has_questions:
        backup_path = f"{DB_PATH}.backup-v{version}"
        backup = sqlite3.connect(backup_path)
        connection.backup(backup)
        backup.close()
        print(f"Backed up the database to {backup_path} before migrating", flush=True)
    for number in range(version, len(MIGRATIONS)):
        MIGRATIONS[number](connection)
        # PRAGMA can't take a ? parameter; number is an int we control.
        connection.execute(f"PRAGMA user_version = {number + 1}")
        connection.commit()
        print(f"Applied migration {number + 1}: {MIGRATIONS[number].__name__}", flush=True)


def insert_question(connection, question, source):
    """Returns the new question's id, or None if the slug already exists."""
    if "judging_tags" in question:
        tags = question["judging_tags"]
    else:
        tags = detect_judging_tags(question["description"], question.get("examples", []))
    cursor = connection.execute(
        """
        INSERT OR IGNORE INTO questions (
            slug, frontend_id, title, difficulty, topics, description, examples,
            constraints, hints, follow_ups, python_starter, source, judging_tags
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            question["problem_slug"],
            question.get("frontend_id"),
            question["title"],
            question["difficulty"],
            json.dumps(question.get("topics", [])),
            question["description"],
            json.dumps(question.get("examples", [])),
            json.dumps(question.get("constraints", [])),
            json.dumps(question.get("hints", [])),
            json.dumps(question.get("follow_ups", [])),
            question.get("code_snippets", {}).get("python3"),
            source,
            json.dumps(tags),
        ),
    )
    if cursor.rowcount == 0:
        return None
    return cursor.lastrowid


def add_question(connection, question, source):
    """Inserts the question and its example test cases. Returns None if the slug already exists."""
    question_id = insert_question(connection, question, source)
    if question_id is None:
        return None

    starter = question.get("code_snippets", {}).get("python3")
    test_cases = []
    skipped = []
    if starter is not None:
        test_cases, skipped = parse_examples(question.get("examples", []), starter)

    for test_case in test_cases:
        connection.execute(
            "INSERT INTO test_cases (question_id, kind, input, expected, source) VALUES (?, ?, ?, ?, 'example')",
            (question_id, test_case["kind"], json.dumps(test_case["input"]), json.dumps(test_case["expected"])),
        )
    connection.execute(
        "UPDATE questions SET skipped_examples = ? WHERE id = ?",
        (json.dumps(skipped), question_id),
    )
    return {"id": question_id, "tests_added": len(test_cases), "skipped_examples": skipped}


def use_local_images(question, image_map):
    """Points example images at the copies packaged into the image. Images that couldn't be packaged are dropped."""
    for example in question.get("examples", []):
        local_images = []
        for url in example.get("images") or []:
            if url in image_map:
                local_images.append(IMAGE_URL_PREFIX + image_map[url])
        example["images"] = local_images


def import_bank(connection):
    with open(BANK_PATH) as file:
        questions = json.load(file)["questions"]
    with open(IMAGE_MAP_PATH) as file:
        image_map = json.load(file)
    for question in questions:
        use_local_images(question, image_map)
        restore_bank_question(question)
        add_question(connection, question, "bank")
    connection.commit()


def get_question_by_slug(connection, slug):
    """Returns a visible (Python) question with its JSON fields decoded, or None."""
    row = connection.execute(
        "SELECT * FROM questions WHERE slug = ? AND python_starter IS NOT NULL",
        (slug,),
    ).fetchone()
    if row is None:
        return None
    question = dict(row)
    for field in ["topics", "examples", "constraints", "hints", "follow_ups", "skipped_examples", "judging_tags"]:
        question[field] = json.loads(question[field])
    return question


def get_question_by_id(connection, question_id):
    row = connection.execute("SELECT slug FROM questions WHERE id = ?", (question_id,)).fetchone()
    return get_question_by_slug(connection, row["slug"])


def get_test_cases(connection, question_id, source=None):
    if source is None:
        rows = connection.execute(
            "SELECT * FROM test_cases WHERE question_id = ? ORDER BY id", (question_id,)
        ).fetchall()
    else:
        rows = connection.execute(
            "SELECT * FROM test_cases WHERE question_id = ? AND source = ? ORDER BY id", (question_id, source)
        ).fetchall()
    test_cases = []
    for row in rows:
        test_case = dict(row)
        test_case["input"] = json.loads(test_case["input"])
        test_case["expected"] = json.loads(test_case["expected"])
        test_cases.append(test_case)
    return test_cases


def replace_generated_tests(connection, question_id, test_cases):
    connection.execute("DELETE FROM test_cases WHERE question_id = ? AND source = 'generated'", (question_id,))
    for test_case in test_cases:
        connection.execute(
            "INSERT INTO test_cases (question_id, kind, input, expected, source) VALUES (?, ?, ?, ?, 'generated')",
            (question_id, test_case["kind"], json.dumps(test_case["input"]), json.dumps(test_case["expected"])),
        )


def get_brute_force(connection, question_id):
    row = connection.execute("SELECT * FROM brute_forces WHERE question_id = ?", (question_id,)).fetchone()
    if row is None:
        return None
    brute_force = dict(row)
    brute_force["verified"] = bool(brute_force["verified"])
    return brute_force


def save_brute_force(connection, question_id, code, source, verified):
    connection.execute(
        """
        INSERT INTO brute_forces (question_id, code, source, verified, updated_at)
        VALUES (?, ?, ?, ?, CURRENT_TIMESTAMP)
        ON CONFLICT (question_id) DO UPDATE SET
            code = excluded.code, source = excluded.source,
            verified = excluded.verified, updated_at = excluded.updated_at
        """,
        (question_id, code, source, int(verified)),
    )


def get_draft(connection, question_id):
    row = connection.execute("SELECT code, updated_at FROM drafts WHERE question_id = ?", (question_id,)).fetchone()
    return dict(row) if row else None


def save_draft(connection, question_id, code):
    connection.execute(
        """
        INSERT INTO drafts (question_id, code, updated_at) VALUES (?, ?, CURRENT_TIMESTAMP)
        ON CONFLICT (question_id) DO UPDATE SET code = excluded.code, updated_at = excluded.updated_at
        """,
        (question_id, code),
    )


def record_run(connection, question_id, all_passed):
    """Marks the question solved when every test passes. A solved question stays solved."""
    if all_passed:
        status = "solved"
    else:
        status = "attempted"
    connection.execute(
        """
        INSERT INTO progress (question_id, status, updated_at) VALUES (?, ?, CURRENT_TIMESTAMP)
        ON CONFLICT (question_id) DO UPDATE SET
            status = CASE WHEN progress.status = 'solved' THEN 'solved' ELSE excluded.status END,
            updated_at = excluded.updated_at
        """,
        (question_id, status),
    )


def get_progress_status(connection, question_id):
    row = connection.execute("SELECT status FROM progress WHERE question_id = ?", (question_id,)).fetchone()
    return row["status"] if row else None
