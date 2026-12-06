# syntax=docker/dockerfile:1

# Vienas image abiem paslaugoms: API (uvicorn) ir sąsaja (streamlit).
FROM python:3.14-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PROJECT_ENVIRONMENT=/app/.venv \
    PATH="/app/.venv/bin:$PATH"

# uv ta pačia versija, kuria kuriamas uv.lock – kad `--frozen` tikrai atitiktų.
COPY --from=ghcr.io/astral-sh/uv:0.13.10 /uv /uvx /bin/

WORKDIR /app

# Priklausomybės: šis sluoksnis keičiasi TIK pasikeitus `pyproject.toml` ar
# `uv.lock`. Kodas kopijuojamas vėliau, todėl `src/` pakeitimas nebetraukia
# visų paketų iš naujo (be `--no-install-project`, `uv sync` įdiegtų ir patį
# projektą, t. y. reikalautų `src/`).
COPY pyproject.toml uv.lock README.md ./
RUN uv sync --frozen --no-dev --no-install-project

# Pats paketas ir jo kodas.
COPY src ./src
RUN uv sync --frozen --no-dev

# Duomenys: kelionės laikų matrica, užsakymų biblioteka ir pavyzdiniai
# užsakymai. Šie failai tik skaitomi; duomenų bazė laikoma /db tome.
COPY data ./data
COPY tools ./tools

RUN mkdir -p /db

# Konfigūracija ateina iš aplinkos kintamųjų (docker-compose.yml / .env).
ENV KURSINIS_DATA=/app/data \
    KURSINIS_DB=/db/kursinis.db \
    KURSINIS_HOST=0.0.0.0 \
    KURSINIS_PORT=8000

EXPOSE 8000 8501

# Numatytasis procesas – API; sąsajos konteineris komandą pakeičia.
CMD ["uvicorn", "kursinis.api.app:app", \
     "--host", "0.0.0.0", "--port", "8000"]
