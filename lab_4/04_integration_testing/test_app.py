import json

import pytest

from app import connect, create_app, export_tasks, init_db, load_exported_tasks


def read_db(db_path):
    with connect(db_path) as connection:
        return connection.execute("SELECT id, title FROM tasks ORDER BY id").fetchall()


def read_json(export_path):
    return json.loads(export_path.read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------
# Тестування файлів: SQLite -> export_tasks -> JSON у тимчасовій папці
# ---------------------------------------------------------------------------

def test_export_tasks_writes_json(tmp_path):
    db_path = tmp_path / "tasks.db"
    export_path = tmp_path / "tasks.json"
    init_db(db_path)
    with connect(db_path) as connection:
        connection.execute("INSERT INTO tasks (title) VALUES (?)", ("Купити хліб",))

    export_tasks(db_path, export_path)

    assert export_path.exists()
    assert read_json(export_path) == [{"id": 1, "title": "Купити хліб"}]


def test_export_empty_list(tmp_path):
    # ⭐ порожня таблиця експортується як порожній список, а не як відсутній файл
    db_path = tmp_path / "tasks.db"
    export_path = tmp_path / "tasks.json"
    init_db(db_path)

    export_tasks(db_path, export_path)

    assert export_path.read_text(encoding="utf-8") == "[]"
    assert load_exported_tasks(export_path) == []


def test_export_keeps_cyrillic(tmp_path):
    db_path = tmp_path / "tasks.db"
    export_path = tmp_path / "tasks.json"
    init_db(db_path)
    with connect(db_path) as connection:
        connection.execute("INSERT INTO tasks (title) VALUES (?)", ("Ґанок і їжак",))

    export_tasks(db_path, export_path)

    assert load_exported_tasks(export_path)[0]["title"] == "Ґанок і їжак"


def test_load_corrupted_json_raises(tmp_path):
    # ⭐ пошкоджений JSON-файл дає зрозумілу помилку
    export_path = tmp_path / "tasks.json"
    export_path.write_text('[{"id": 1, "title": "Обрізаний', encoding="utf-8")

    with pytest.raises(ValueError, match="Пошкоджений JSON"):
        load_exported_tasks(export_path)


def test_load_json_that_is_not_a_list_raises(tmp_path):
    export_path = tmp_path / "tasks.json"
    export_path.write_text('{"id": 1}', encoding="utf-8")

    with pytest.raises(ValueError, match="список"):
        load_exported_tasks(export_path)


def test_export_overwrites_corrupted_file(resources):
    # ⭐ після нового POST пошкоджений файл повністю перезаписується правильним JSON
    client, _, export_path = resources
    export_path.write_text("{ це не JSON", encoding="utf-8")

    client.post("/tasks", json={"title": "Відновити файл"})

    assert load_exported_tasks(export_path) == [{"id": 1, "title": "Відновити файл"}]


# ---------------------------------------------------------------------------
# Тестування бази даних SQLite
# ---------------------------------------------------------------------------

def test_init_db_creates_table(tmp_path):
    db_path = tmp_path / "tasks.db"

    init_db(db_path)

    with connect(db_path) as connection:
        tables = connection.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='tasks'"
        ).fetchall()
        columns = [row[1] for row in connection.execute("PRAGMA table_info(tasks)")]
    assert tables == [("tasks",)]
    assert columns == ["id", "title"]


def test_init_db_is_idempotent(tmp_path):
    # повторний виклик init_db (повторний старт застосунку) не видаляє дані
    db_path = tmp_path / "tasks.db"
    init_db(db_path)
    with connect(db_path) as connection:
        connection.execute("INSERT INTO tasks (title) VALUES (?)", ("Залишитись",))

    init_db(db_path)

    assert read_db(db_path) == [(1, "Залишитись")]


def test_create_task(resources):
    client, db_path, export_path = resources

    response = client.post("/tasks", json={"title": "Вивчити pytest"})

    assert response.status_code == 201
    assert response.get_json() == {"id": 1, "title": "Вивчити pytest"}
    assert read_db(db_path) == [(1, "Вивчити pytest")]
    assert read_json(export_path)[0]["title"] == "Вивчити pytest"


def test_two_tasks_order_in_db(resources):
    # ⭐ два завдання зберігаються в базі в порядку створення
    client, db_path, export_path = resources

    first = client.post("/tasks", json={"title": "Перше"}).get_json()
    second = client.post("/tasks", json={"title": "Друге"}).get_json()

    assert first["id"] < second["id"]
    assert read_db(db_path) == [(1, "Перше"), (2, "Друге")]
    assert [task["title"] for task in read_json(export_path)] == ["Перше", "Друге"]


def test_title_is_stripped_before_saving(resources):
    client, db_path, _ = resources

    response = client.post("/tasks", json={"title": "   Пробіли   "})

    assert response.status_code == 201
    assert read_db(db_path) == [(1, "Пробіли")]


def test_tests_use_separate_databases(tmp_path):
    # кожен тест має свою базу: дані одного застосунку не видно в іншому
    first = create_app(tmp_path / "a.db", tmp_path / "a.json").test_client()
    second = create_app(tmp_path / "b.db", tmp_path / "b.json").test_client()

    first.post("/tasks", json={"title": "Тільки в A"})

    assert second.get("/tasks").get_json() == []


# ---------------------------------------------------------------------------
# Тестування вебзастосунку (Flask test client)
# ---------------------------------------------------------------------------

def test_get_tasks_empty(resources):
    client, _, _ = resources

    response = client.get("/tasks")

    assert response.status_code == 200
    assert response.get_json() == []


def test_get_tasks(resources):
    client, _, _ = resources
    client.post("/tasks", json={"title": "Перше завдання"})
    client.post("/tasks", json={"title": "Друге завдання"})

    response = client.get("/tasks")

    assert response.status_code == 200
    assert [task["title"] for task in response.get_json()] == [
        "Перше завдання",
        "Друге завдання",
    ]


def test_create_task_requires_title(resources):
    # ⭐ POST без поля title
    client, db_path, export_path = resources

    response = client.post("/tasks", json={})

    assert response.status_code == 400
    assert response.get_json() == {"error": "Поле title є обов'язковим"}
    assert read_db(db_path) == []
    assert not export_path.exists()


@pytest.mark.parametrize(
    "payload",
    [{"title": ""}, {"title": "   "}, {"name": "Не те поле"}],
    ids=["empty", "spaces", "wrong-field"],
)
def test_create_task_invalid_title(resources, payload):
    client, db_path, export_path = resources

    response = client.post("/tasks", json=payload)

    assert response.status_code == 400
    assert read_db(db_path) == []
    assert not export_path.exists()


def test_create_task_without_json_body(resources):
    client, db_path, _ = resources

    response = client.post("/tasks", data="title=Текст", content_type="text/plain")

    assert response.status_code == 400
    assert read_db(db_path) == []


def test_delete_task(resources):
    # 🔥 DELETE видаляє запис і з SQLite, і з JSON-файла
    client, db_path, export_path = resources
    client.post("/tasks", json={"title": "Залишити"})
    client.post("/tasks", json={"title": "Видалити"})

    response = client.delete("/tasks/2")

    assert response.status_code == 204
    assert response.data == b""
    assert read_db(db_path) == [(1, "Залишити")]
    assert read_json(export_path) == [{"id": 1, "title": "Залишити"}]
    assert [task["title"] for task in client.get("/tasks").get_json()] == ["Залишити"]


def test_delete_last_task_leaves_empty_json(resources):
    client, db_path, export_path = resources
    client.post("/tasks", json={"title": "Єдине"})

    response = client.delete("/tasks/1")

    assert response.status_code == 204
    assert read_db(db_path) == []
    assert read_json(export_path) == []


def test_delete_missing_task_returns_404(resources):
    client, db_path, export_path = resources
    client.post("/tasks", json={"title": "Існує"})
    before = export_path.read_text(encoding="utf-8")

    response = client.delete("/tasks/99")

    assert response.status_code == 404
    assert response.get_json() == {"error": "Завдання 99 не знайдено"}
    assert read_db(db_path) == [(1, "Існує")]
    assert export_path.read_text(encoding="utf-8") == before


def test_delete_route_accepts_only_integer_id(resources):
    client, _, _ = resources

    response = client.delete("/tasks/abc")

    assert response.status_code == 404


def test_full_scenario(resources):
    # повний сценарій: створити -> прочитати -> видалити -> перевірити БД і файл
    client, db_path, export_path = resources

    ids = [client.post("/tasks", json={"title": t}).get_json()["id"] for t in ("A", "B", "C")]
    assert client.get("/tasks").status_code == 200
    assert client.delete(f"/tasks/{ids[1]}").status_code == 204
    created = client.post("/tasks", json={"title": "D"}).get_json()

    assert created["id"] == 4  # AUTOINCREMENT не перевикористовує видалений id
    assert read_db(db_path) == [(1, "A"), (3, "C"), (4, "D")]
    assert [task["id"] for task in read_json(export_path)] == [1, 3, 4]
