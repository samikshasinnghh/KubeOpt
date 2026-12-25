FROM python:3.14-slim
WORKDIR /app
COPY pyproject.toml ./
COPY backend ./backend
RUN pip install --no-cache-dir . && useradd --uid 10001 --no-create-home app
USER 10001
EXPOSE 8000
CMD ["uvicorn", "kubeopt.main:app", "--app-dir", "backend", "--host", "0.0.0.0", "--port", "8000"]
