#!/bin/sh
# Starts the public demo in one container, because Render's free plan has no workers
# and no way to run the migrations separately. compose.yaml doesn't use this file.
set -eu

alembic upgrade head
python -m app.prepare_demo

# Nobody restarts the worker here if it crashes, so do that ourselves.
(while true; do python -m app.worker || true; sleep 5; done) &

exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8000}"
