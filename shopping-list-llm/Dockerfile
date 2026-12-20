# Образ Streamlit-приложения «Список покупок по блюду».
# Alpine-база: минимум системных пакетов и, как следствие, минимум уязвимостей.
FROM python:3.12-alpine

# Не создавать .pyc, не буферизовать вывод, не кэшировать pip.
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# Обновляем системные пакеты Alpine, чтобы закрыть известные CVE,
# и сразу чистим кэш apk (уменьшаем размер образа).
RUN apk upgrade --no-cache

# Сначала зависимости — слой лучше кэшируется
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Затем код приложения
COPY . .

# Запускаем не от root: создаём пользователя и отдаём ему рабочий каталог,
# чтобы приложение могло писать лог shopping_list_llm.log.
RUN adduser -D -u 1000 appuser \
    && chown -R appuser:appuser /app
USER appuser

EXPOSE 8501

# Ключ передаётся во время запуска, например:
#   docker run -e GIGACHAT_CREDENTIALS="ваш_ключ" -p 8501:8501 shopping-list-llm
CMD ["streamlit", "run", "streamlit_app.py", "--server.address=0.0.0.0", "--server.port=8501"]
