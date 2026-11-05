FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONUTF8=1
WORKDIR /app
COPY requirements.txt /app/requirements.txt
RUN python -m pip install --no-cache-dir -r requirements.txt \
    && useradd --create-home --uid 10001 guanyao \
    && mkdir -p /app/data \
    && chown 10001:10001 /app/data
COPY --chown=10001:10001 app /app/app
COPY --chown=10001:10001 web /app/web
COPY --chown=10001:10001 knowledge /app/knowledge
COPY --chown=10001:10001 source/text /app/source/text
COPY LICENSE NOTICE.md VERSION /app/
USER 10001:10001
EXPOSE 8765
CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8765", "--no-access-log", "--log-level", "warning"]
