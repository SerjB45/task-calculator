FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt /app/requirements.txt

RUN pip install --no-cache-dir -r requirements.txt

COPY task_calculator/ /app/task_calculator/
COPY docker-entrypoint.sh /app/docker-entrypoint.sh

RUN useradd --create-home --shell /usr/sbin/nologin app \
    && chown -R app:app /app

USER app
WORKDIR /app/task_calculator

EXPOSE 9000

ENTRYPOINT ["sh", "/app/docker-entrypoint.sh"]
CMD ["gunicorn", "--bind", "0.0.0.0:9000", "--workers", "3", "task_calculator.wsgi:application"]
