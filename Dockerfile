# OpenNovel 后端镜像
FROM python:3.12-slim

WORKDIR /app

# 依赖
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 源码
COPY . .

# 数据目录（由 compose 挂载卷覆盖）
RUN mkdir -p /app/projects /app/data

# 容器内日志实时输出到 stdout（不加缓冲，日志可被 docker logs 立即读到）
ENV PYTHONUNBUFFERED=1
ENV LOG_LEVEL=INFO

EXPOSE 8003

CMD ["python", "-m", "uvicorn", "src.api.main:app", "--host", "0.0.0.0", "--port", "8003"]
