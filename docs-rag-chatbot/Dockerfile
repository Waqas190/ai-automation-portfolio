FROM python:3.12-slim

WORKDIR /app

RUN useradd --create-home --uid 10001 appuser

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app
COPY scripts ./scripts
COPY sample_docs ./sample_docs
COPY static ./static
COPY eval ./eval
COPY docker-entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh \
    && mkdir -p /app/data \
    && chown -R appuser:appuser /app

ENV LLM_PROVIDER=stub \
    EMBEDDINGS_PROVIDER=local \
    DOCS_DIR=/app/sample_docs \
    INDEX_DIR=/app/data/index \
    FOLLOWUPS_PATH=/app/data/followups.jsonl \
    PORT=8080 \
    PYTHONUNBUFFERED=1

EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD python -c "import os,urllib.request; urllib.request.urlopen('http://127.0.0.1:' + os.environ.get('PORT', '8080') + '/health')"

ENTRYPOINT ["/entrypoint.sh"]
