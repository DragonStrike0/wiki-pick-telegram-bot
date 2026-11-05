FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 DATA_DIR=/app/data
WORKDIR /app

# tzdata : heures des logs selon TZ (Europe/Paris par défaut) ; fonts-dejavu-core : accents dans les images
RUN apt-get update && apt-get install -y --no-install-recommends tzdata fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY wikipick_bot ./wikipick_bot

CMD ["python", "-m", "wikipick_bot"]
