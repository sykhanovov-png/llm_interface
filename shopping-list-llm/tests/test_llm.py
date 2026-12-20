"""
Автотесты обработчика llm.py (pytest).

Запуск из каталога shopping-list-llm:
    pytest -q
"""

from types import SimpleNamespace

import pytest

import llm
from gigachat.exceptions import ResponseError, ServerError


# --- Вспомогательные объекты ---

def _make_completion(content: str) -> SimpleNamespace:
    """Лёгкая заглушка ответа, повторяющая структуру ChatCompletion."""
    # Отдельные объекты вместо pydantic-модели: тесты не зависят от внутренних
    # типов библиотеки и не вызывают замечаний статических анализаторов.
    return SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content=content))],
        usage=SimpleNamespace(prompt_tokens=1, completion_tokens=1, total_tokens=2),
    )


class _FakeChat:
    """Заглушка GigaChat: либо отдаёт ответ, либо бросает исключение."""

    def __init__(self, response=None, error=None):
        self._response = response
        self._error = error

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def chat(self, prompt):
        if self._error is not None:
            raise self._error
        return self._response


def _patch_gigachat(monkeypatch, fake):
    """Подменяет класс GigaChat в модуле llm на заглушку."""
    monkeypatch.setattr(llm, "GigaChat", lambda *a, **k: fake)


# --- Валидация ---

def test_validate_empty():
    assert llm.validate_input("", "2", "Список продуктов") == "Напишите, что хотите приготовить."
    assert llm.validate_input("   ", "2", "Список продуктов") == "Напишите, что хотите приготовить."


def test_validate_too_long():
    msg = llm.validate_input("x" * (llm.MAX_INPUT_LENGTH + 1), "2", "Список продуктов")
    assert msg == "Слишком длинный текст — сократите или разбейте на части."


def test_validate_people():
    assert llm.validate_input("борщ", "3", "Список продуктов") == "Выберите количество человек из списка."


def test_validate_format():
    assert llm.validate_input("борщ", "2", "bad") == "Выберите формат ответа из списка."


def test_validate_ok():
    assert llm.validate_input("борщ", "2", "Список продуктов") is None


# --- Промпт ---

def test_prompt_people_forms():
    p1 = llm.build_prompt("паста", "2", "Список продуктов")
    p2 = llm.build_prompt("суп", "1", "Список + шаги")
    assert "на 2 человек" in p1
    assert "ТОЛЬКО список" in p1
    assert "на 1 человека" in p2
    assert "Шаги приготовления" in p2


# --- Вызов API ---

def test_call_llm_without_credentials(monkeypatch):
    monkeypatch.delenv("GIGACHAT_CREDENTIALS", raising=False)
    assert llm.call_llm("борщ", "2", "Список продуктов") == "Не настроен доступ к сервису."


def test_call_llm_returns_content_and_usage(monkeypatch):
    monkeypatch.setenv("GIGACHAT_CREDENTIALS", "dummy")
    _patch_gigachat(monkeypatch, _FakeChat(response=_make_completion("Помидоры 3 шт")))
    text, usage = llm.call_llm_with_usage("салат", "2", "Список продуктов")
    assert text == "Помидоры 3 шт"
    assert usage == {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}


def test_call_llm_empty_response(monkeypatch):
    monkeypatch.setenv("GIGACHAT_CREDENTIALS", "dummy")
    _patch_gigachat(monkeypatch, _FakeChat(response=_make_completion("")))
    assert llm.call_llm("салат", "2", "Список продуктов") == (
        "Пустой ответ модели. Попробуйте переформулировать вопрос."
    )


def test_call_llm_4xx(monkeypatch):
    monkeypatch.setenv("GIGACHAT_CREDENTIALS", "dummy")
    err = ResponseError(url="u", status_code=401, content=b"", headers=None)
    _patch_gigachat(monkeypatch, _FakeChat(error=err))
    assert llm.call_llm("салат", "2", "Список продуктов") == "Не настроен доступ к сервису."


def test_call_llm_5xx(monkeypatch):
    monkeypatch.setenv("GIGACHAT_CREDENTIALS", "dummy")
    err = ServerError(url="u", status_code=503, content=b"", headers=None)
    _patch_gigachat(monkeypatch, _FakeChat(error=err))
    assert llm.call_llm("салат", "2", "Список продуктов") == (
        "Сервис временно недоступен. Попробуйте позже."
    )


def test_call_llm_unexpected_error_hides_details(monkeypatch):
    monkeypatch.setenv("GIGACHAT_CREDENTIALS", "dummy")
    _patch_gigachat(monkeypatch, _FakeChat(error=RuntimeError("boom secret")))
    result = llm.call_llm("салат", "2", "Список продуктов")
    assert result == "Не удалось получить ответ. Попробуйте ещё раз."
    # Детали исключения не должны попадать в пользовательское сообщение
    assert "secret" not in result
