FROM python:3.12-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd --system --uid 10002 quasifanta

COPY bot.py CHANGELOG.md ./

# shared/ è montato in sola lettura in /app/shared (docker-compose.yml)
USER quasifanta
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=/app
CMD ["python", "bot.py"]
