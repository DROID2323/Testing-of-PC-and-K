import pytest

from app import create_app


@pytest.fixture
def resources(tmp_path):
    """Окрема тимчасова база й JSON-файл для кожного тесту."""
    db_path = tmp_path / "tasks.db"
    export_path = tmp_path / "tasks.json"
    app = create_app(db_path, export_path)
    return app.test_client(), db_path, export_path
