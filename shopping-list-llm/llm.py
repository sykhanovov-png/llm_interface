"""
Обработчик API GigaChat: валидация входных данных, формирование промпта,
вызов модели и обработка ошибок.
"""

import logging
import os
from typing import Any, Dict, Optional, Tuple

import httpx
from gigachat import GigaChat
from gigachat.exceptions import (
    GigaChatException,
    LengthFinishReasonError,
    ModelNotSpecifiedError,
    ResponseError,
)


# --- Логирование ---
# Пишем ТОЛЬКО в файл и ТОЛЬКО тип исключения — без traceback, деталей и секретов.
# В UI и stdout ничего не выводим.

logger = logging.getLogger("shopping_list_llm")
if not logger.handlers:
    logger.setLevel(logging.WARNING)
    try:
        _handler = logging.FileHandler("shopping_list_llm.log", encoding="utf-8")
        _handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s: %(message)s"))
        logger.addHandler(_handler)
    except OSError:
        # Если файл лога недоступен — приложение продолжает работать без логов.
        logger.addHandler(logging.NullHandler())


# --- Константы ---

MAX_INPUT_LENGTH = 500  # максимальная длина названия блюда

ALLOWED_PEOPLE = ["1", "2", "4", "6"]  # допустимое количество порций

ALLOWED_FORMATS = [
    "Список продуктов",
    "Список + шаги",
]  # допустимые форматы ответа

# Допустимые модели GigaChat (переопределяется переменной GIGACHAT_MODEL)
ALLOWED_MODELS = ["GigaChat", "GigaChat-Pro", "GigaChat-Max"]

# Модель по умолчанию
DEFAULT_MODEL = ALLOWED_MODELS[0]

# Таймаут запроса к API, секунды
REQUEST_TIMEOUT = 30


# --- Формы слова для «человек» ---

def _decline_people(count: str) -> str:
    """
    Возвращает склонённую форму для указания количества порций.
    Примеры: «на 1 человека», «на 2 человек», «на 4 человек», «на 6 человек».
    """
    n = int(count)
    if n == 1:
        return "на 1 человека"
    return f"на {count} человек"


# --- Валидация ---

def validate_input(dish: str, people: str, format: str) -> Optional[str]:
    """
    Проверяет корректность входных данных.
    Возвращает текстовое сообщение об ошибке или None, если всё в порядке.
    """
    # Проверка: название блюда не пустое
    if not dish or not dish.strip():
        return "Напишите, что хотите приготовить."

    # Проверка: длина не превышает лимит
    if len(dish) > MAX_INPUT_LENGTH:
        return "Слишком длинный текст — сократите или разбейте на части."

    # Проверка: количество человек из разрешённого списка
    if people not in ALLOWED_PEOPLE:
        return "Выберите количество человек из списка."

    # Проверка: формат ответа из разрешённого списка
    if format not in ALLOWED_FORMATS:
        return "Выберите формат ответа из списка."

    return None


# --- Формирование промпта ---

def build_prompt(dish: str, people: str, format: str) -> str:
    """
    Формирует текстовый промпт для GigaChat на основе входных параметров.
    """
    people_phrase = _decline_people(people)
    dish_clean = dish.strip()

    if format == "Список продуктов":
        return (
            f"Ты — помощник для составления списка покупок. "
            f"Составь список продуктов для блюда «{dish_clean}» {people_phrase}. "
            f"Верни ТОЛЬКО список продуктов, по одному на строку, с указанием количества. "
            f"Без заголовков, без нумерации, без пояснений."
        )

    # Формат: «Список + шаги»
    return (
        f"Ты — помощник для составления списка покупок. "
        f"Составь список продуктов для блюда «{dish_clean}» {people_phrase}. "
        f"Сначала перечисли продукты по одному на строку с количеством (без заголовков и нумерации). "
        f"Затем добавь раздел «Шаги приготовления» с 5–8 короткими пунктами."
    )


# --- Вспомогательные функции ---

def _extract_usage(response: Any) -> Optional[Dict[str, int]]:
    """
    Извлекает статистику токенов из ответа модели, если она присутствует.
    Возвращает словарь вида {"prompt_tokens": ..., "total_tokens": ...} или None.
    """
    usage = getattr(response, "usage", None)
    if usage is None:
        return None

    data: Dict[str, int] = {}
    for field in ("prompt_tokens", "completion_tokens", "total_tokens"):
        value = getattr(usage, field, None)
        if isinstance(value, int):
            data[field] = value
    return data or None


# --- Вызов LLM ---

def call_llm_with_usage(
    dish: str, people: str, format: str, model: Optional[str] = None
) -> Tuple[str, Optional[Dict[str, int]]]:
    """
    Полная цепочка: валидация → промпт → вызов GigaChat.
    Возвращает кортеж (текст, статистика_токенов).
    При ошибке второй элемент равен None, а первый — короткое сообщение.
    """
    # Шаг 1: валидация
    error = validate_input(dish, people, format)
    if error is not None:
        return error, None

    # Шаг 2: формируем промпт
    prompt = build_prompt(dish, people, format)

    # Шаг 3: читаем ключ из окружения (никогда не храним в коде)
    credentials = os.environ.get("GIGACHAT_CREDENTIALS")
    if not credentials:
        return "Не настроен доступ к сервису.", None

    # Шаг 4: определяем модель (аргумент → переменная окружения → по умолчанию)
    resolved_model = model or os.environ.get("GIGACHAT_MODEL", DEFAULT_MODEL)

    # Шаг 5: вызываем API GigaChat
    try:
        with GigaChat(
            credentials=credentials,
            model=resolved_model,
            base_url="https://gigachat.devices.sberbank.ru/api/v1",
            verify_ssl_certs=False,
            timeout=REQUEST_TIMEOUT,
        ) as chat:
            response = chat.chat(prompt)

        # Извлекаем текст: chat.chat() возвращает ChatCompletion,
        # где текст лежит в choices[0].message.content (атрибута .content нет).
        choices = getattr(response, "choices", None)
        if choices:
            text = (choices[0].message.content or "").strip()
            if text:
                return text, _extract_usage(response)
        return "Пустой ответ модели. Попробуйте переформулировать вопрос.", None

    except ResponseError as exc:
        # Все HTTP-ошибки со статусом: 400/401/403/404/413/422/429 и 5xx.
        status = getattr(exc, "status_code", None)
        logger.warning("GigaChat HTTP status=%s", status)
        if status and 400 <= status < 500:
            return "Не настроен доступ к сервису.", None
        if status and status >= 500:
            return "Сервис временно недоступен. Попробуйте позже.", None
        return "Не удалось получить ответ. Попробуйте ещё раз.", None

    except ModelNotSpecifiedError:
        # Модель не задана — это ошибка конфигурации, а не пользователя.
        logger.warning("GigaChat: модель не задана")
        return "Не настроен доступ к сервису.", None

    except LengthFinishReasonError:
        # Ответ обрезан по лимиту длины.
        logger.warning("GigaChat: ответ обрезан по лимиту длины")
        return "Не удалось получить ответ. Попробуйте ещё раз.", None

    except (httpx.TimeoutException, TimeoutError):
        # Транспортный таймаут (httpx) или встроенный TimeoutError.
        logger.warning("GigaChat: таймаут запроса")
        return "Не удалось получить ответ. Попробуйте ещё раз.", None

    except httpx.HTTPError as exc:
        # Прочие ошибки транспорта (сеть, SSL и т.п.).
        logger.warning("GigaChat transport error: %s", type(exc).__name__)
        return "Не удалось получить ответ. Попробуйте ещё раз.", None

    except GigaChatException as exc:
        # Любая прочая ошибка библиотеки.
        logger.warning("GigaChatException: %s", type(exc).__name__)
        return "Не удалось получить ответ. Попробуйте ещё раз.", None

    except Exception as exc:
        # Последний рубеж: в UI — короткое сообщение,
        # в лог — только тип ошибки (без деталей и секретов).
        logger.warning("Unexpected error: %s", type(exc).__name__)
        return "Не удалось получить ответ. Попробуйте ещё раз.", None


def call_llm(dish: str, people: str, format: str, model: Optional[str] = None) -> str:
    """
    Совместимая обёртка над call_llm_with_usage.
    Возвращает только текст ответа или короткое сообщение об ошибке.
    """
    return call_llm_with_usage(dish, people, format, model=model)[0]
