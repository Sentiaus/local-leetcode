FROM python:3.12-slim

RUN useradd --create-home --uid 10001 runner

WORKDIR /app
COPY server.py .

USER runner

CMD ["python", "-u", "server.py"]
