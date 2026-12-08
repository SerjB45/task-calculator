FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt .

RUN pip install --no-cache-dir -r requirements.txt


COPY . .

COPY docker-entrypoint.sh /app/docker-entrypoint.sh

CMD ["gunicorn", "--bind", "0.0.0.0:9000", "task_calculator.wsgi"]
