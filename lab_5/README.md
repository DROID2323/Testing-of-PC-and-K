[![Lab 5 - Python application](https://github.com/DROID2323/Testing-of-PC-and-K/actions/workflows/python-app.yml/badge.svg)](https://github.com/DROID2323/Testing-of-PC-and-K/actions/workflows/python-app.yml)
[![Lab 5 - Tests (multiple jobs)](https://github.com/DROID2323/Testing-of-PC-and-K/actions/workflows/tests.yml/badge.svg)](https://github.com/DROID2323/Testing-of-PC-and-K/actions/workflows/tests.yml)
[![Lab 5 - Manual workflow](https://github.com/DROID2323/Testing-of-PC-and-K/actions/workflows/manual.yml/badge.svg)](https://github.com/DROID2323/Testing-of-PC-and-K/actions/workflows/manual.yml)
[![Lab 5 - Cron workflow](https://github.com/DROID2323/Testing-of-PC-and-K/actions/workflows/cron.yml/badge.svg)](https://github.com/DROID2323/Testing-of-PC-and-K/actions/workflows/cron.yml)
[![lab3-coverage](https://github.com/DROID2323/Testing-of-PC-and-K/actions/workflows/lab3-coverage.yml/badge.svg)](https://github.com/DROID2323/Testing-of-PC-and-K/actions/workflows/lab3-coverage.yml)

# Звіт до роботи
## Тема: Автоматизація запуску тестів через GitHub Actions
### Мета роботи: Навчитися автоматизувати запуск програм і тестів у репозиторії за допомогою GitHub Actions: створювати workflow з шаблону, редагувати кроки, запускати workflow вручну з параметрами, за розкладом (cron), використовувати кілька завдань (jobs), умови `if` та бейджі статусу.

---
### Виконання роботи

Усі workflow лежать у папці `.github/workflows/` кореня репозиторію, бо лише звідти GitHub Actions їх читає. Файли саме цієї роботи мають назви з префіксом `Lab 5 -`.

| Файл | Назва workflow | Тригери | Завдання (jobs) |
|---|---|---|---|
| [`python-app.yml`](../.github/workflows/python-app.yml) | Lab 5 - Python application | `push`, `pull_request`, `workflow_dispatch` | `build` |
| [`manual.yml`](../.github/workflows/manual.yml) | Lab 5 - Manual workflow | `workflow_dispatch` + `inputs` | `greet` → `tests`, `goodbye` |
| [`cron.yml`](../.github/workflows/cron.yml) | Lab 5 - Cron workflow | `schedule` (cron), `workflow_dispatch` | `setuppython` |
| [`tests.yml`](../.github/workflows/tests.yml) | Lab 5 - Tests (multiple jobs) | `push` (зміни в lab_4/lab_5), `workflow_dispatch` | `lint`, `integration` ×3, `coverage`, `summary` |
| `lab3-coverage.yml` | lab3-coverage | `push`, `pull_request` | `test` (з попередньої роботи) |

* **Завдання 1 — Workflow з шаблону через графічний інтерфейс**
    1. Відкрили вкладку **Actions → New workflow**, знайшли шаблон **Python application** і натиснули **Configure**
    2. У шаблоні змінили лише назву: `name: Lab 5 - Python application`
    3. Зберегли через **Commit changes...** у гілку `main`, після чого workflow одразу запустився
    4. Перший запуск **впав** на кроці `Test with pytest`. Шаблон запускає `pytest` з кореня репозиторію, а в кожній лабораторній є свій `app.py` і `test_app.py`. pytest бачить кілька модулів з однаковими назвами і не може їх імпортувати (`ImportError: cannot import name 'create_app' from 'app'`)

![alt text](screenshots/01_template_failed.png)

* **Завдання 2 — Редагування workflow**
    1. Додали крок, який запускає Python-файл, як у методичці:
    ```yaml
    - name: Run Python
      run: |
        python ./lab_5/lab.py "GitHub Actions"
    ```
    2. ⭐ Додали крок, який запускає програму з попередньої лабораторної роботи (`lab_3`, класи фігур):
    ```yaml
    - name: Run program from lab_3
      working-directory: lab_3/03_coverage
      run: |
        python app.py
    ```
    3. Виправили помилку з першого запуску: pytest тепер запускається з папки конкретної роботи через `working-directory`, а залежності беруться з `lab_4/04_integration_testing/requirements.txt`
    ```yaml
    - name: Test with pytest (lab_4 integration tests)
      working-directory: lab_4/04_integration_testing
      run: |
        pytest -v
    ```
    4. Оновили `actions/setup-python` до `v5` і Python до `3.12`, а також додали тригер `workflow_dispatch`, щоб workflow можна було запустити вручну
    5. Після редагування всі кроки пройшли: `lab.py` вивів `Привіт, GitHub Actions!`, програма з lab_3 — `трикутник зі стороною 3: кутів - 3`, а 24 інтеграційні тести з lab_4 пройшли

![alt text](screenshots/07_python_app_success.png)

* **Завдання 3 — Ручний запуск і вхідні параметри**
    1. Створили файл `manual.yml` з тригером `workflow_dispatch`
    2. ⭐ Додали два вхідні параметри: текстовий `name` (за замовчуванням `Executer`) і список `lab` з варіантами `lab_4`, `lab_3`, `none`
    3. Запускали через **Actions → Lab 5 - Manual workflow → Run workflow**

```yaml
on:
  workflow_dispatch:
    inputs:
      name:
        description: 'Person to greet'
        default: 'Executer'
        required: true
        type: string
      lab:
        description: 'Which lab tests to run'
        default: 'lab_4'
        type: choice
        options: [lab_4, lab_3, none]
```

![alt text](screenshots/03_manual_inputs.png)

* **Завдання 4 — Кілька завдань (jobs) в одному workflow**
    1. У `manual.yml` три завдання. `greet` виконується першим, а `tests` і `goodbye` чекають на нього (`needs: greet`) і далі виконуються паралельно
    2. Перший запуск з параметрами `name = Dmytro`, `lab = lab_4`: виконались усі три завдання, у `tests` пройшли інтеграційні тести lab_4

![alt text](screenshots/04_manual_run.png)

Окремий workflow `tests.yml` демонструє складнішу схему:
- `lint` перевіряє код lab_4 і lab_5 через flake8;
- `integration` запускає тести на трьох версіях Python (3.11, 3.12, 3.13) через `strategy.matrix`, і кожне `ResourceWarning` вважається помилкою;
- `coverage` виконується лише після успіху `integration` (`needs`), виводить підсумок покриття (Lines: 100%, Branches: 100%) у Job Summary і зберігає `coverage.xml` як артефакт;
- `summary` виконується завжди (`if: always()`) і падає, якщо будь-яке завдання впало.

![alt text](screenshots/06_multiple_jobs.png)

* **Завдання 5 — Умови `if`**
    ⭐ Використали умови на рівні кроків і на рівні завдань:
    ```yaml
    - name: Set-up Python
      if: github.event.inputs.name != 'Executer'     # крок виконується лише для іншого імені
    ...
    tests:
      if: github.event.inputs.lab != 'none'          # завдання пропускається цілком
    ```
    Другий запуск з параметрами за замовчуванням (`name = Executer`, `lab = none`):
    - у `greet` виконано лише привітання, кроки `Set-up Python`, `Get Python Version` і `Run lab_5/lab.py` пропущено;
    - завдання `tests` пропущено повністю. Для пропущеного завдання GitHub не підставляє вираз у назву, тому в інтерфейсі видно `Run tests of ${{ github.event.inputs.lab }}`;
    - у `goodbye` виконано `Say goodbye`, а `Say goodbye by name` пропущено.

![alt text](screenshots/05_manual_skipped.png)

* **Завдання 6 — Запуск за розкладом (cron)**
    1. ⭐ Створили `cron.yml` з розкладом на **середу о 07:30 UTC** (09:30 за київським часом узимку). Вираз перевірили на [crontab.guru](https://crontab.guru/#30_7_*_*_3)
    ```yaml
    on:
      schedule:
        - cron: '30 7 * * 3'
      workflow_dispatch:
    ```
    2. Щоб не чекати середи і не витрачати зайві хвилини, workflow один раз запустили вручну. Крок `Show trigger` виводить, що саме його запустило (`workflow_dispatch` або `schedule`)
    3. Workflow за розкладом можна вимкнути на сторінці workflow: **⋯ → Disable workflow**

* **Завдання 7 — Кілька workflow з різними назвами**
    На вкладці Actions видно всі workflow репозиторію з різними назвами та їхні запуски: з шаблону (спершу червоний, після редагування зелений), ручні, за розкладом і `lab3-coverage` з попередньої роботи.

![alt text](screenshots/02_all_workflows.png)

* **Завдання 8 — Бейджі статусу**
    ⭐ На початку цього файла додали бейджі всіх workflow. Бейдж показує результат останнього запуску і веде на сторінку workflow:
    ```markdown
    [![Lab 5 - Python application](https://github.com/DROID2323/Testing-of-PC-and-K/actions/workflows/python-app.yml/badge.svg)](https://github.com/DROID2323/Testing-of-PC-and-K/actions/workflows/python-app.yml)
    ```

* **Додаткове завдання — звіт про покриття**
    Сервіс Codecov вимагає входу через обліковий запис GitHub і підключення репозиторію на codecov.io, тому замість нього звіт формує сам GitHub Actions. Завдання `coverage` у `tests.yml`:
    - падає, якщо покриття нижче 90% (`--cov-fail-under=90`);
    - показує відсоток покриття в Job Summary запуску;
    - зберігає `coverage.xml` як артефакт `coverage-lab4`, який можна завантажити зі сторінки запуску.

* **Результати запусків**

| Workflow | Подія | Результат |
|---|---|---|
| Lab 5 - Python application (шаблон без змін) | push | ❌ `Test with pytest`: конфлікт однойменних модулів |
| Lab 5 - Python application (після редагування) | push | ✅ усі 7 кроків |
| Lab 5 - Tests (multiple jobs) | push | ✅ lint, integration ×3, coverage, summary |
| Lab 5 - Manual workflow #1 (`Dmytro`, `lab_4`) | workflow_dispatch | ✅ greet, tests, goodbye |
| Lab 5 - Manual workflow #2 (`Executer`, `none`) | workflow_dispatch | ✅ кроки й завдання `tests` пропущені умовою `if` |
| Lab 5 - Cron workflow | workflow_dispatch | ✅ |

* **Структура роботи:**
```text
.github/workflows/
├── python-app.yml     ← з шаблону Python application, відредагований
├── manual.yml         ← ручний запуск, inputs, if, кілька jobs
├── cron.yml           ← розклад (cron) + ручний запуск
├── tests.yml          ← lint, matrix з 3 версій Python, coverage, summary
└── lab3-coverage.yml  ← з попередньої роботи
lab_5/
├── lab.py             ← програма для кроку Run Python
├── README.md
└── screenshots/
```

---
### Висновок:

- В роботі налаштовано автоматичний запуск програм і тестів через GitHub Actions: створено 4 нових workflow (з шаблону, ручний з параметрами, за розкладом і з кількома завданнями) і додано бейджі статусу
- Мету роботи досягнуто: тести lab_4 автоматично запускаються після кожного push у трьох версіях Python, а програми з lab_3 і lab_5 виконуються окремими кроками
- Отримано знання про структуру workflow (`on`, `jobs`, `steps`), тригери `push`, `pull_request`, `workflow_dispatch` і `schedule`, вхідні параметри, умови `if`, залежності `needs`, матрицю версій, артефакти та Job Summary
- На всі питання роботи вдалося відповісти; виконано всі завдання з ⭐. Додаткове завдання з Codecov замінено звітом покриття всередині GitHub Actions, бо Codecov потребує окремої авторизації
- Складність: шаблонний workflow не працював без змін, бо pytest із кореня репозиторію плутав однакові модулі різних лабораторних. Проблему вирішили, запускаючи тести з папки конкретної роботи (`working-directory`)
- Формат здачі через GitHub зручний: результати запусків і їхні логи видно прямо на вкладці Actions
