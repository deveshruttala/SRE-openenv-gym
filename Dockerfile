FROM python:3.11-slim

WORKDIR /app

ENV PYTHONUNBUFFERED=1
ENV PORT=7860

RUN pip install --no-cache-dir --upgrade pip

# Full tree: openenv validate expects server/app.py at repo root; editable install maps incidentgym.server → server/
COPY . .

RUN pip install --no-cache-dir -e .

EXPOSE 7860

CMD ["sh", "-c", "uvicorn incidentgym.server.app:app --host 0.0.0.0 --port ${PORT:-7860}"]
