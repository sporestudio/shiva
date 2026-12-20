# One image for every process of the backend: the command says which one (see
# docker-compose.yml). It runs as any user, on a read-only file system; only
# /tmp, media and /quarantine need to be writable.
FROM python:3.12.16-slim-trixie AS build
RUN pip install --no-cache-dir poetry==2.4.1
WORKDIR /app
COPY pyproject.toml poetry.lock poetry.toml ./
RUN poetry install --only main --no-interaction --compile

FROM python:3.12.16-slim-trixie
# rsync reads the mirror of Project Gutenberg.
RUN apt-get update \
  && apt-get install --yes --no-install-recommends rsync \
  && rm -rf /var/lib/apt/lists/*
WORKDIR /app
ENV PATH=/app/.venv/bin:$PATH HOME=/tmp PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
COPY --from=build /app/.venv .venv
COPY . .
# The files of the admin site. Debug mode, only here: no secret is needed yet.
RUN DJANGO_DEBUG=true python manage.py collectstatic --noinput \
  && python -m compileall -q -x '\.venv' . \
  && install --directory --owner=10001 --group=10001 media \
  && install --directory --mode=1777 /quarantine /quarantine/jobs /quarantine/reports
USER 10001:10001
EXPOSE 8000
CMD ["gunicorn", "--config", "python:config.gunicorn", "config.wsgi"]
