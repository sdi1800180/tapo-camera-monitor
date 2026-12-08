FROM node:22-bookworm-slim AS frontend
WORKDIR /app/frontend
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
ENV TORCH_HOME=/opt/tapo-models
COPY requirements-person.txt ./
RUN pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu -r requirements-person.txt
RUN python -c "from torchvision.models.detection import SSDLite320_MobileNet_V3_Large_Weights as W; W.COCO_V1.get_state_dict(check_hash=True)" && chmod -R a+rX /opt/tapo-models
COPY pyproject.toml requirements-dev.lock ./
COPY tapo_monitor/ ./tapo_monitor/
RUN pip install --no-cache-dir -c requirements-dev.lock . && useradd --uid 10001 --create-home monitor
COPY --from=frontend /app/frontend/dist/ ./frontend/dist/
USER monitor
EXPOSE 8001
CMD ["python", "-m", "uvicorn", "tapo_monitor.api:app", "--host", "0.0.0.0", "--port", "8001"]
