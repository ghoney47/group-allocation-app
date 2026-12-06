# mixer.ai: one container that serves the website and the API.
#   docker build -t mixer . && docker run -p 8000:8000 -v mixer-data:/data mixer

# 1) build the website
FROM node:22-slim AS web
WORKDIR /app/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# 2) Python server + Gavin's backend
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir networkx
COPY backend/ backend/
COPY server/ server/
COPY --from=web /app/frontend/dist frontend/dist
ENV HOST=0.0.0.0 PORT=8000 MIXER_DATA=/data PYTHONUNBUFFERED=1
RUN mkdir -p /data
EXPOSE 8000
CMD ["python", "server/app.py"]
