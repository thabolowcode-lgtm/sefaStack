FROM python:3.13-slim

WORKDIR /app

# Install exact pinned dependencies first (layer cache).
COPY requirements.lock.txt /app/requirements.lock.txt
RUN pip install --no-cache-dir -r requirements.lock.txt

# The pure ml pipeline as an editable package.
COPY ml /app/ml
RUN pip install --no-cache-dir -e /app/ml

# API + worker source.
COPY api /app/api
COPY worker /app/worker
COPY scripts /app/scripts
COPY supabase /app/supabase

ENV PYTHONPATH=/app/api
EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
