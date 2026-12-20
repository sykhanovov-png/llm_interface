"""
Streamlit-приложение «Список покупок по блюду».
Пользователь вводит название блюда, выбирает количество порций и формат —
получает сгенерированный список продуктов через GigaChat API.
"""

import streamlit as st

import llm  # локальный модуль с обработчиком API


# --- Настройка страницы ---

st.set_page_config(
    page_title="Список покупок по блюду",
    page_icon="🛒",
    layout="centered",
)

# --- Заголовок ---

st.title("🛒 Список покупок по блюду")
st.caption("Введите название блюда, укажите количество порций и получите готовый список продуктов.")

# --- Константы из обработчика ---

MAX_INPUT_LENGTH = llm.MAX_INPUT_LENGTH
ALLOWED_PEOPLE = llm.ALLOWED_PEOPLE
ALLOWED_FORMATS = llm.ALLOWED_FORMATS
ALLOWED_MODELS = llm.ALLOWED_MODELS

# --- Инициализация состояния ---

if "is_loading" not in st.session_state:
    st.session_state["is_loading"] = False
if "last_result" not in st.session_state:
    st.session_state["last_result"] = None
if "last_usage" not in st.session_state:
    st.session_state["last_usage"] = None

# --- Форма ---
# st.form объединяет поля ввода: перерисовка происходит только по кнопке.
# Это защищает от лишних перезапусков и случайной отправки по Enter.

with st.form("shopping_form"):
    # Поля хранятся в session_state (key), чтобы значения не терялись между перезапусками
    dish = st.text_area(
        "Что приготовить?",
        key="dish",
        height=100,
        help=f"Максимум {MAX_INPUT_LENGTH} символов",
    )

    # Два selectbox в двух колонках
    col1, col2 = st.columns(2)

    with col1:
        people = st.selectbox(
            "На сколько человек?",
            options=ALLOWED_PEOPLE,
            index=1,  # по умолчанию «2»
            key="people",
        )

    with col2:
        format_choice = st.selectbox(
            "Формат ответа",
            options=ALLOWED_FORMATS,
            index=0,
            key="format_choice",
        )

    # Настройка модели — необязательный параметр
    with st.expander("Дополнительно"):
        model = st.selectbox(
            "Модель",
            options=ALLOWED_MODELS,
            index=0,
            key="model",
        )

    submitted = st.form_submit_button(
        "Сгенерировать список покупок",
        type="primary",
        use_container_width=True,
        disabled=st.session_state["is_loading"],  # блокируем кнопку во время запроса
    )

# --- Обработка отправки ---

if submitted:
    # Защита от двойной отправки: если запрос уже выполняется — API не вызываем
    if st.session_state["is_loading"]:
        st.warning("Подождите, запрос уже выполняется...")
    else:
        st.session_state["is_loading"] = True
        try:
            with st.spinner("Генерируем список..."):
                text, usage = llm.call_llm_with_usage(
                    dish, people, format_choice, model=model
                )
            # Сохраняем результат в сессии
            st.session_state["last_result"] = text
            st.session_state["last_usage"] = usage
        finally:
            # Флаг снимаем в любом случае, чтобы кнопка не «залипла»
            st.session_state["is_loading"] = False

# --- Вывод результата ---

result = st.session_state.get("last_result")

if result:
    # Определяем, является ли результат сообщением об ошибке
    error_prefixes = (
        "Напишите",
        "Слишком длинный",
        "Не настроен",
        "Сервис временно",
        "Не удалось",
        "Пустой ответ",
        "Выберите",
    )

    if any(result.startswith(prefix) for prefix in error_prefixes):
        st.error(result)
    else:
        st.success("Готово!")
        # label обязателен у st.text_area — прячем его визуально
        st.text_area(
            "Результат",
            value=result,
            height=400,
            disabled=True,
            label_visibility="collapsed",
        )
        # Счётчик токенов (показываем только при наличии данных)
        usage = st.session_state.get("last_usage")
        if usage:
            st.caption(f"Использовано токенов: {usage.get('total_tokens', 0)}")
