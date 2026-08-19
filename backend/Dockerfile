# Build context for this Dockerfile is backend/ itself (see docker-compose.yml).

FROM python:3.12-slim

WORKDIR /app

# Install dependencies first so this layer is cached unless requirements.txt changes.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# clients.json and fonts/ come along with this — fonts are required at
# runtime for Marathi PDF generation, clients.json seeds the initial
# client list (mount it as a volume in production to persist admin edits).
COPY . .

EXPOSE 8000

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
