# The API, the worker and the migrations all use this image, with different commands.
FROM python:3.14-slim

# Show log lines at once, and don't write .pyc files.
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /srv

# Docker reuses finished steps until something in them changes. Packages change
# rarely, so they come before the code. Then most builds take seconds.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Someone who breaks into the app must not become the container's administrator.
RUN useradd --system app && mkdir outbox && chown app outbox
USER app

# 0.0.0.0 means "reachable from other containers". compose.yaml opens no port for
# it, so nobody outside can connect directly.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
