FROM python:3.12-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 DATA_DIR=/app/datos ALLOW_DATA_IMPORT=false
RUN apt-get update && apt-get install -y --no-install-recommends curl ca-certificates unixodbc && curl -fsSLo /tmp/packages-microsoft-prod.deb https://packages.microsoft.com/config/debian/12/packages-microsoft-prod.deb && dpkg -i /tmp/packages-microsoft-prod.deb && rm /tmp/packages-microsoft-prod.deb && apt-get update && ACCEPT_EULA=Y apt-get install -y --no-install-recommends msodbcsql18 && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY backend/requirements.lock.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/app ./app
COPY backend/evidencia ./evidencia
COPY deploy/elite_original.sqlite.gz /app/seed/elite_original.sqlite.gz
COPY deploy/elite_resumen.json /app/seed/elite_resumen.json
COPY deploy/olist_dw.sqlite.gz /app/seed/olist_dw.sqlite.gz
COPY deploy/start.py ./start.py
RUN mkdir -p /app/datos && useradd --uid 10001 --create-home appuser && chown -R appuser:appuser /app
USER appuser
CMD ["python", "start.py"]

