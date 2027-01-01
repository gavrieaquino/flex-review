# Two images from one file: `app` runs the code and its tests, `mlflow` keeps the test results to browse.
FROM python:3.13-slim AS app
ENV PYTHONUTF8=1 PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=2
WORKDIR /app
COPY requirements.txt ./
# The CPU build of PyTorch. The normal Linux one brings several GB for graphics cards.
RUN pip install --no-cache-dir --extra-index-url https://download.pytorch.org/whl/cpu $(tr -d '\r' < requirements.txt | sed 's/^\(torch==.*\)$/\1+cpu/')
# Some tests run the page's own script, which needs Node.
COPY --from=node:24-slim /usr/local/bin/node /usr/local/bin/node
COPY . .
RUN useradd --create-home app && mkdir -p data reports/private && chown -R app data reports
USER app
CMD ["python", "-m", "pytest", "-q", "-p", "no:cacheprovider", "tests"]

FROM python:3.13-slim AS mlflow
ENV PYTHONUTF8=1 PYTHONDONTWRITEBYTECODE=1 MLFLOW_DISABLE_TELEMETRY=true DO_NOT_TRACK=true GIT_PYTHON_REFRESH=quiet
RUN pip install --no-cache-dir mlflow==3.18.0
RUN useradd --create-home app && mkdir /mlflow && chown app /mlflow
USER app
WORKDIR /app
EXPOSE 5000
CMD ["mlflow", "server", "--host", "0.0.0.0", "--port", "5000", "--workers", "1", "--backend-store-uri", "sqlite:////mlflow/mlflow.db", "--artifacts-destination", "/mlflow/artifacts"]
