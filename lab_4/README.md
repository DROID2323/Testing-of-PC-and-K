# Звіт до роботи
## Тема: Інтеграційне тестування
### Мета роботи: Навчитися писати інтеграційні тести, які перевіряють спільну роботу кількох частин програми: вебмаршрутів Flask, бізнес-логіки, бази даних SQLite та файлової системи. Тести не замінюють базу й файли mock-об'єктами, а використовують тимчасові ресурси (`tmp_path`).

---
### Виконання роботи

Об'єкт тестування — невеликий Flask-застосунок зі списком завдань (`04_integration_testing/app.py`):
- `POST /tasks` зберігає завдання в SQLite і експортує весь список у JSON-файл;
- `GET /tasks` повертає список завдань із бази;
- `DELETE /tasks/<int:task_id>` (додано в роботі) видаляє завдання з бази й оновлює JSON-файл.

```text
HTTP-запит (Flask test client) → маршрут Flask → SQLite (tasks.db) → export_tasks → tasks.json
```

* **Завдання 1 — Підготовка та запуск прикладу**
    1. Встановили Flask, pytest і pytest-cov
    2. Ознайомилися з `app.py` і `test_app.py` з прикладу викладача
    3. Створення ресурсів винесли у fixture `resources` у файлі `conftest.py`: кожен тест отримує свою базу `tasks.db` і свій файл `tasks.json` у тимчасовій папці `tmp_path`
    4. Результат: 24 тести пройшли

```text
pip install flask pytest pytest-cov
# або
poetry add flask
poetry add --group dev pytest pytest-cov

cd lab_4/04_integration_testing
pytest -v
```

```python
@pytest.fixture
def resources(tmp_path):
    """Окрема тимчасова база й JSON-файл для кожного тесту."""
    db_path = tmp_path / "tasks.db"
    export_path = tmp_path / "tasks.json"
    app = create_app(db_path, export_path)
    return app.test_client(), db_path, export_path
```

![alt text](screenshots/01_pytest_v.png)

Запуск окремого тесту:

```text
pytest test_app.py::test_create_task -v
```

![alt text](screenshots/02_single_test.png)

* **Завдання 2 — Тестування файлів**
    1. `export_tasks` читає завдання з SQLite і записує їх у JSON-файл, тому тест перевіряє одразу базу та файлову систему
    2. Fixture `tmp_path` створює тимчасову папку, яку pytest автоматично видаляє після тесту
    3. ⭐ Додали перевірку порожнього списку: порожня таблиця експортується як `[]`, а не як відсутній файл
    4. ⭐ Додали перевірку пошкодженого JSON-файла. Для цього в `app.py` додали функцію `load_exported_tasks`, яка читає експорт і замість незрозумілого `JSONDecodeError` дає `ValueError` з поясненням
    5. Перевірили, що після нового `POST` пошкоджений файл повністю перезаписується правильним JSON

| Тест | Компоненти, що взаємодіють | Що перевіряється |
|---|---|---|
| `test_export_tasks_writes_json` | SQLite → `export_tasks` → файл | файл створено, вміст `[{"id": 1, "title": ...}]` |
| `test_export_empty_list` ⭐ | SQLite → `export_tasks` → файл | для порожньої таблиці записано `[]` |
| `test_export_keeps_cyrillic` | SQLite → файл (UTF-8) | кирилиця (`Ґанок і їжак`) не псується |
| `test_load_corrupted_json_raises` ⭐ | файл → `load_exported_tasks` | обрізаний JSON дає `ValueError` |
| `test_load_json_that_is_not_a_list_raises` | файл → `load_exported_tasks` | об'єкт замість списку дає `ValueError` |
| `test_export_overwrites_corrupted_file` ⭐ | HTTP → SQLite → файл | пошкоджений файл перезаписано коректним JSON |

```python
def test_load_corrupted_json_raises(tmp_path):
    export_path = tmp_path / "tasks.json"
    export_path.write_text('[{"id": 1, "title": "Обрізаний', encoding="utf-8")

    with pytest.raises(ValueError, match="Пошкоджений JSON"):
        load_exported_tasks(export_path)
```

* **Завдання 3 — Тестування бази даних**
    1. `init_db` створює таблицю `tasks`. Тест перевіряє не лише відсутність помилок, а й саму таблицю в `sqlite_master` та її колонки `id` і `title`
    2. Кожен тест працює з окремою тимчасовою базою, тому не змінює дані користувача. Це окремо перевіряє `test_tests_use_separate_databases`: завдання, створене в одному застосунку, не видно в іншому
    3. Перевіряємо не тільки HTTP-відповідь, а й фактичний запис у таблиці SQLite
    4. ⭐ Додали тест, який створює два завдання й перевіряє їх порядок у базі та в JSON-файлі

| Тест | Компоненти, що взаємодіють | Що перевіряється |
|---|---|---|
| `test_init_db_creates_table` | `init_db` → SQLite | таблиця `tasks` з колонками `id`, `title` |
| `test_init_db_is_idempotent` | `init_db` → SQLite | повторний виклик не видаляє дані |
| `test_create_task` | HTTP → SQLite → файл | 201, рядок `(1, "Вивчити pytest")` у базі, запис у JSON |
| `test_two_tasks_order_in_db` ⭐ | HTTP → SQLite → файл | у базі `[(1, "Перше"), (2, "Друге")]`, у файлі той самий порядок |
| `test_title_is_stripped_before_saving` | HTTP → SQLite | у базу записано `"Пробіли"` без пробілів по краях |
| `test_tests_use_separate_databases` | два застосунки → дві бази | дані ізольовані |

```python
def test_two_tasks_order_in_db(resources):
    client, db_path, export_path = resources

    first = client.post("/tasks", json={"title": "Перше"}).get_json()
    second = client.post("/tasks", json={"title": "Друге"}).get_json()

    assert first["id"] < second["id"]
    assert read_db(db_path) == [(1, "Перше"), (2, "Друге")]
    assert [task["title"] for task in read_json(export_path)] == ["Перше", "Друге"]
```

* **Завдання 4 — Тестування вебзастосунку**
    1. Flask надає тестовий клієнт `app.test_client()`, тому запити виконуються без запуску справжнього сервера
    2. Перевірили статуси `200`, `201`, `400`, а також `204` і `404` для нового маршруту, і вміст JSON-відповідей
    3. ⭐ Додали тест для POST-запиту без поля `title`: відповідь 400, у базі нічого немає, JSON-файл не створено. Параметризованим тестом перевірили також порожній рядок, рядок із пробілів і неправильну назву поля
    4. 🔥 Додали маршрут `DELETE /tasks/<int:task_id>` та інтеграційні тести, які перевіряють видалення запису і з бази, і з JSON-файла

```python
@app.delete("/tasks/<int:task_id>")
def delete_task(task_id: int):
    with connect(db_path) as connection:
        cursor = connection.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
        deleted = cursor.rowcount
    if deleted == 0:
        return jsonify({"error": f"Завдання {task_id} не знайдено"}), 404
    export_tasks(db_path, export_path)
    return "", 204
```

```python
def test_delete_task(resources):
    client, db_path, export_path = resources
    client.post("/tasks", json={"title": "Залишити"})
    client.post("/tasks", json={"title": "Видалити"})

    response = client.delete("/tasks/2")

    assert response.status_code == 204                              # HTTP-відповідь
    assert read_db(db_path) == [(1, "Залишити")]                   # SQLite
    assert read_json(export_path) == [{"id": 1, "title": "Залишити"}]  # JSON-файл
```

| Тест | Статус | Перевірка HTTP | Перевірка SQLite | Перевірка JSON |
|---|---|---|---|---|
| `test_get_tasks_empty` | 200 | `[]` | — | — |
| `test_get_tasks` | 200 | порядок назв | — | — |
| `test_create_task_requires_title` ⭐ | 400 | текст помилки | таблиця порожня | файл не створено |
| `test_create_task_invalid_title[...]` | 400 | — | таблиця порожня | файл не створено |
| `test_create_task_without_json_body` | 400 | — | таблиця порожня | — |
| `test_delete_task` 🔥 | 204 | порожнє тіло | залишився один рядок | у файлі один запис |
| `test_delete_last_task_leaves_empty_json` 🔥 | 204 | — | таблиця порожня | `[]` |
| `test_delete_missing_task_returns_404` 🔥 | 404 | текст помилки | без змін | файл не змінився |
| `test_delete_route_accepts_only_integer_id` | 404 | `/tasks/abc` не збігається з маршрутом | — | — |
| `test_full_scenario` | 201/200/204 | — | `[(1,"A"), (3,"C"), (4,"D")]` | id `[1, 3, 4]` |

Тести видалення:

```text
pytest -v -k delete
```

![alt text](screenshots/03_delete_tests.png)

* **Завдання 5 — Чи ловлять тести помилку**
    1. У маршруті `DELETE` тимчасово прибрали виклик `export_tasks`: запис зникав із бази, але залишався в JSON-файлі
    2. HTTP-відповідь при цьому все одно `204`, тож тест, який перевіряв би лише статус, помилки б не помітив
    3. Інтеграційні тести впали, бо перевіряють ще й вміст файла. Після повернення рядка знову проходять усі 24 тести

![alt text](screenshots/04_mutation.png)

* **Завдання 6 — Знайдена проблема: незакриті з'єднання з SQLite**
    1. Під час запуску тестів на Python 3.13 з'являлися попередження `ResourceWarning: unclosed database`. Вони є вже в прикладі викладача, а розширений набір тестів показав їх 75
    2. Причина: `with sqlite3.connect(...) as connection` лише комітить або відкочує транзакцію, але не закриває з'єднання
    3. Додали допоміжну функцію `connect`, яка і комітить зміни, і гарантовано закриває з'єднання, та використали її в `app.py` і тестах
    4. Перевірили запуском із `-W error::ResourceWarning`, тобто кожне попередження вважається помилкою: усі тести пройшли

```python
@contextmanager
def connect(db_path: Path):
    connection = sqlite3.connect(db_path)
    try:
        with connection:        # commit або rollback
            yield connection
    finally:
        connection.close()      # з'єднання закривається завжди
```

![alt text](screenshots/05_resource_warning.png)

* **Завдання 7 — Покриття коду**
    1. Виміряли покриття розширеного набору тестів через `pytest-cov`
    2. Результат: 100% за рядками й розгалуженнями

```text
pytest --cov=app --cov-branch --cov-report=term-missing
```

![alt text](screenshots/06_coverage.png)

* **Юніт-тест та інтеграційний тест**
    - юніт-тест перевіряє одну функцію ізольовано, а базу й файли замінює mock-об'єктами;
    - інтеграційний тест перевіряє спільну роботу кількох компонентів зі справжньою SQLite і справжніми файлами, але в тимчасовій папці;
    - системний тест перевіряє програму майже так, як її використовує кінцевий користувач (запущений сервер, реальні HTTP-запити).

    Приклад з роботи: тест, який перевіряє лише `response.status_code == 204`, не помітив би помилки із завдання 5. Інтеграційний тест знайшов її, бо після запиту ще читає базу та JSON-файл.

* **Що не комітиться** (файл `.gitignore`):
```text
__pycache__/
.pytest_cache/
.coverage
htmlcov/
coverage.xml
*.db
tasks.json
```

* **Структура роботи:**
```text
lab_4/
├── pyproject.toml
├── README.md
├── screenshots/
└── 04_integration_testing/
    ├── app.py            ← Flask + SQLite + JSON, маршрут DELETE
    ├── conftest.py       ← fixture resources (tmp_path)
    ├── test_app.py       ← 24 інтеграційні тести
    ├── requirements.txt
    └── .gitignore
```

---
### Висновок:

- В роботі протестовано Flask-застосунок, у якому HTTP-маршрути, SQLite і JSON-файл працюють разом. Написано 24 інтеграційні тести, додано маршрут `DELETE /tasks/<int:task_id>`
- Мету роботи досягнуто: тести перевіряють повні сценарії від HTTP-запиту до збережених даних, не замінюючи базу й файли mock-об'єктами. Покриття `app.py` 100% за рядками й гілками
- Отримано знання про Flask test client, fixture `tmp_path` і `conftest.py`, перевірку стану SQLite (`sqlite_master`, `PRAGMA table_info`), тестування файлового експорту та параметризацію тестів
- На всі питання роботи вдалося відповісти; виконано всі завдання, зокрема ⭐ і 🔥
- Складність: на Python 3.13 тести показували `ResourceWarning: unclosed database`. Проблему знайшли й виправили функцією `connect`, яка закриває з'єднання. Це добрий приклад того, що інтеграційні тести знаходять проблеми, яких не видно в юніт-тестах
- Формат здачі через GitHub зручний і наочний
