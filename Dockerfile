FROM python:3.14-slim AS production
LABEL maintainer="agosset15 <ag15@ag15.ru>" \
      description="AntiSpam Telegram Bot"

ENV PYTHONPATH="${PYTHONPATH}:/app"
ENV PATH="/opt/venv/bin:/app/scripts:${PATH}"
ENV TZ="Europe/Moscow"
ENV UV_PROJECT_ENVIRONMENT=/opt/venv \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never

WORKDIR /app

# Install uv
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /usr/local/bin/

# Add code & install dependencies
COPY pyproject.toml uv.lock .python-version /app/
RUN uv sync --locked --no-dev

ADD . /app/

# Trust and strike counters (ANTISPAM_DB) survive restarts here.
VOLUME /app/data

# Webhook server (WEBHOOK_PORT).
EXPOSE 8080

# run app
CMD ["python", "__main__.py"]
