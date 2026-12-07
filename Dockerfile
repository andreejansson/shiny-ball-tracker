FROM python:3.13-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .

ENV TRACKER_HOST=0.0.0.0 \
    TRACKER_PORT=5000 \
    PYTHONUNBUFFERED=1
EXPOSE 5000
# Your progress and the downloaded pictures live in volumes (see compose.yaml).
VOLUME ["/app/data", "/app/static/sprites/pokemon", "/app/static/sprites/cries", "/app/static/sprites/items", "/app/static/thumbs", "/app/static/anim"]
CMD ["python", "app.py"]
