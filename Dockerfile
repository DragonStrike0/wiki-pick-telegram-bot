FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 DATA_DIR=/app/data
WORKDIR /app

# tzdata : pour que les heures des logs suivent la variable TZ (Europe/Paris par défaut)
RUN apt-get update && apt-get install -y --no-install-recommends tzdata \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY wikipick_bot ./wikipick_bot

CMD ["python", "-m", "wikipick_bot"]
