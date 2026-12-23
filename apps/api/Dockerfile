FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY apps/api/requirements.lock .
RUN pip install --no-cache-dir -r requirements.lock && groupadd --gid 10001 scanner && useradd --uid 10001 --gid 10001 --create-home scanner
COPY apps/api/et ./et
COPY apps/api/rules ./rules
USER scanner
EXPOSE 8000
CMD ["uvicorn","et.main:app","--host","0.0.0.0","--port","8000","--no-proxy-headers"]
