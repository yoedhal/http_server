FROM python:3.11-slim

WORKDIR /app

COPY . .

RUN pip install --no-cache-dir flask

ENV PYTHONUNBUFFERED=1

EXPOSE 8496

CMD ["python", "http_server.py"]
