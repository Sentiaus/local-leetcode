import json
import os
import sqlite3

from parse_examples import parse_examples

DB_PATH = os.environ.get("DB_PATH", "/data/app.db")
BANK_PATH = os.environ.get("BANK_PATH", "/app/bank/merged_problems.json")


def get_connection():
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    return connection


def create_tables(connection):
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
    connection.commit()


def insert_question(connection, question, source):
    """Returns the new question's id, or None if the slug already exists."""
    cursor = connection.execute(
        """
        INSERT OR IGNORE INTO questions (
            slug, frontend_id, title, difficulty, topics, description, examples,
            constraints, hints, follow_ups, python_starter, source
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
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


def import_bank(connection):
    with open(BANK_PATH) as file:
        questions = json.load(file)["questions"]
    for question in questions:
        add_question(connection, question, "bank")
    connection.commit()
