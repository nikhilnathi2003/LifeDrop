# LifeDrop — container image (Week 10: Docker)
# Build:  docker build -t lifedrop .
# Run:    docker run -p 8000:8000 lifedrop      then open http://localhost:8000
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DJANGO_DEBUG=1 \
    DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1,0.0.0.0

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .
# WhiteNoise serves these collected files (gunicorn does not serve static files)
RUN python manage.py collectstatic --noinput

EXPOSE 8000
# Create the database, load the demo data, then start gunicorn (WSGI, 3 worker processes).
# ASGI alternative (Week 8):  uvicorn lifedrop.asgi:application --host 0.0.0.0 --port 8000
CMD ["sh", "-c", "python manage.py migrate --noinput && python manage.py loaddata initial_data && gunicorn lifedrop.wsgi:application --bind 0.0.0.0:8000 --workers 3"]
