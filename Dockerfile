FROM python:3.15-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app

COPY pyproject.toml README.md /app/
COPY src /app/src

RUN pip install --no-cache-dir -U pip \
  && pip install --no-cache-dir -e .

EXPOSE 8000

FROM base AS example
CMD ["python", "-m", "feide_login_full.app"]

FROM base AS simple
CMD ["python", "-m", "feide_login_simple.app"]

FROM base AS datasource
CMD ["python", "-m", "feide_data_source_api.app"]
