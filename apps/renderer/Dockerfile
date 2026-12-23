FROM python:3.12-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PLAYWRIGHT_BROWSERS_PATH=/opt/playwright HOME=/tmp
WORKDIR /app
COPY apps/renderer/requirements.lock .
RUN pip install --no-cache-dir -r requirements.lock \
    && python -m playwright install --with-deps chromium --only-shell \
    && groupadd --gid 10001 renderer \
    && useradd --uid 10001 --gid 10001 --no-create-home renderer \
    && install -d -m 0700 -o renderer -g renderer /run/et-render \
    && mkdir -p /app/et
COPY apps/api/et/__init__.py apps/api/et/render_protocol.py /app/et/
COPY apps/renderer/renderer /app/renderer
USER 10001:10001
CMD ["python", "-m", "renderer.server"]
