import json
import os
import sqlite3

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
            source TEXT NOT NULL
        )
        """
    )
    connection.commit()


def insert_question(connection, question, source):
    connection.execute(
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


def import_bank(connection):
    with open(BANK_PATH) as file:
        questions = json.load(file)["questions"]
    for question in questions:
        insert_question(connection, question, "bank")
    connection.commit()
