# 🛒 llm_interface — Список покупок по блюду

Streamlit-приложение, которое генерирует список продуктов для выбранного блюда
с помощью GigaChat API.

Код проекта находится в каталоге [`shopping-list-llm/`](shopping-list-llm/).

## Структура репозитория

```
llm_interface/
├── README.md                 # этот файл (главная страница репозитория)
├── .gitignore
├── .vscode/
│   └── settings.json         # интерпретатор и пути для Pylance
└── shopping-list-llm/
    ├── llm.py                # обработчик API: валидация, промпт, вызов, ошибки
    ├── streamlit_app.py      # UI: ввод → кнопка → вывод
    ├── requirements.txt      # зависимости
    ├── README.md             # подробная документация
    ├── Dockerfile            # образ приложения
    ├── .dockerignore
    ├── .gitignore
    ├── conftest.py
    └── tests/
        └── test_llm.py       # автотесты обработчика
```

## Быстрый старт

```bash
cd shopping-list-llm

# 1. Виртуальное окружение
python -m venv .venv
source .venv/bin/activate          # Windows PowerShell: .venv\Scripts\Activate.ps1

# 2. Зависимости
pip install -r requirements.txt

# 3. Ключ доступа GigaChat (только в окружении)
export GIGACHAT_CREDENTIALS="ваш_ключ"   # Windows: $env:GIGACHAT_CREDENTIALS="ваш_ключ"

# 4. Запуск
streamlit run streamlit_app.py
```

Приложение откроется по адресу `http://localhost:8501`.

## Автотесты

```bash
cd shopping-list-llm
pytest -q
```

## Docker

```bash
cd shopping-list-llm
docker build -t shopping-list-llm .
docker run -e GIGACHAT_CREDENTIALS="ваш_ключ" -p 8501:8501 shopping-list-llm
```

## Документация

Подробная документация — в [`shopping-list-llm/README.md`](shopping-list-llm/README.md):
установка, настройка, тест-кейсы, автотесты, Docker, воспроизведение ошибки API,
безопасность и пошаговый запуск.

## Безопасность

- Ключ доступа GigaChat хранится **только** в переменной окружения `GIGACHAT_CREDENTIALS`.
- Ключ никогда не попадает в код, логи или UI.
- Пользователь видит только короткие сообщения об ошибках, без traceback.
