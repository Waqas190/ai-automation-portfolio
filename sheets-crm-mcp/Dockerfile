FROM python:3.12-slim

WORKDIR /app

RUN useradd --create-home --uid 10001 appuser

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY src ./src
COPY sample ./sample
COPY run.py .

# The image defaults to mock mode so `docker run` works with no secrets.
# Set CRM_MODE=sheets and the Google variables on the host when you deploy.
ENV PYTHONPATH=/app/src \
    CRM_MODE=mock \
    PORT=8000 \
    PYTHONUNBUFFERED=1

RUN chown -R appuser:appuser /app
USER appuser

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD python -c "import os,urllib.request; urllib.request.urlopen('http://127.0.0.1:' + os.environ.get('PORT', '8000') + '/health')"

CMD ["python", "run.py"]
