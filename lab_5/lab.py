"""Лабораторна робота — Автоматизація запуску тестів через GitHub Actions.

Невелика програма, яку workflow запускає окремим кроком:
    python lab_5/lab.py [ім'я]
"""
import datetime
import platform
import sys


def greet(name: str) -> str:
    name = name.strip() or "Executer"
    return f"Привіт, {name}!"


def runtime_info() -> dict:
    return {
        "python": platform.python_version(),
        "system": platform.system(),
        "started": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }


def main(argv: list) -> int:
    name = argv[1] if len(argv) > 1 else "Executer"
    print(greet(name))
    for key, value in runtime_info().items():
        print(f"{key:>8}: {value}")
    squares = [n * n for n in range(1, 6)]
    print(f" squares: {squares}")
    # невелика самоперевірка: якщо результат неправильний, крок workflow впаде
    if sum(squares) != 55:
        print("Помилка обчислення", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
