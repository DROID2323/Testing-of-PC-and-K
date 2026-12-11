import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path

from flask import Flask, jsonify, request


@contextmanager
def connect(db_path: Path):
    """З'єднання з SQLite, яке комітить зміни і завжди закривається.

    `with sqlite3.connect(...)` лише керує транзакцією, але не закриває
    з'єднання (Python 3.13 показує ResourceWarning: unclosed database).
    """
    connection = sqlite3.connect(db_path)
    try:
        with connection:
            yield connection
    finally:
        connection.close()


def init_db(db_path: Path) -> None:
    with connect(db_path) as connection:
        connection.execute(
            "CREATE TABLE IF NOT EXISTS tasks "
            "(id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL)"
        )


def export_tasks(db_path: Path, export_path: Path) -> None:
    with connect(db_path) as connection:
        rows = connection.execute(
            "SELECT id, title FROM tasks ORDER BY id"
        ).fetchall()
    export_path.write_text(
        json.dumps([{"id": task_id, "title": title} for task_id, title in rows]),
        encoding="utf-8",
    )


def load_exported_tasks(export_path: Path) -> list:
    """Читає JSON-файл експорту. Пошкоджений або неправильний файл дає ValueError."""
    try:
        data = json.loads(export_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise ValueError(f"Пошкоджений JSON-файл: {export_path.name}") from error
    if not isinstance(data, list):
        raise ValueError("JSON-файл має містити список завдань")
    return data


def create_app(db_path: Path, export_path: Path) -> Flask:
    init_db(db_path)
    app = Flask(__name__)

    @app.get("/tasks")
    def get_tasks():
        with connect(db_path) as connection:
            rows = connection.execute(
                "SELECT id, title FROM tasks ORDER BY id"
            ).fetchall()
        return jsonify([{"id": task_id, "title": title} for task_id, title in rows])

    @app.post("/tasks")
    def create_task():
        data = request.get_json(silent=True) or {}
        title = data.get("title", "").strip()
        if not title:
            return jsonify({"error": "Поле title є обов'язковим"}), 400

        with connect(db_path) as connection:
            cursor = connection.execute("INSERT INTO tasks (title) VALUES (?)", (title,))
            task_id = cursor.lastrowid
        export_tasks(db_path, export_path)
        return jsonify({"id": task_id, "title": title}), 201

    # 🔥 Нове завдання: видалення запису з бази та оновлення JSON-файла
    @app.delete("/tasks/<int:task_id>")
    def delete_task(task_id: int):
        with connect(db_path) as connection:
            cursor = connection.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
            deleted = cursor.rowcount
        if deleted == 0:
            return jsonify({"error": f"Завдання {task_id} не знайдено"}), 404
        export_tasks(db_path, export_path)
        return "", 204

    return app
