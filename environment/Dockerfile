FROM python:3.12-slim@sha256:df5f432ededef71dda688441d1e57f631b2427541ac6cce5cf65da41745d3f76
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 TZ=UTC LC_ALL=C.UTF-8
WORKDIR /workspace
COPY requirements.txt ./
COPY app/ ./app/
COPY tests_baseline/ ./tests_baseline/
RUN python -c "import sys,sqlite3; assert sys.version_info[:2]==(3,12); print(sys.version,sqlite3.sqlite_version)" && python -m unittest discover -s tests_baseline
