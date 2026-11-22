# OpenNovel 后端镜像
FROM python:3.12-slim

WORKDIR /app

# 依赖
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# PostgreSQL 16 客户端：备份在 backend 容器内执行 pg_dump
# 基础镜像 Debian trixie 只自带 17；17 的 dump 会写入 PG16 不认识的
# transaction_timeout，导致 pg_restore 报错。这里固定装 16，与服务端对齐。
RUN apt-get update \
 && apt-get install -y --no-install-recommends ca-certificates curl gnupg \
 && install -d /usr/share/postgresql-common/pgdg \
 && curl -fsSL -o /usr/share/postgresql-common/pgdg/apt.postgresql.org.asc \
      https://www.postgresql.org/media/keys/ACCC4CF8.asc \
 && echo "deb [signed-by=/usr/share/postgresql-common/pgdg/apt.postgresql.org.asc] https://apt.postgresql.org/pub/repos/apt trixie-pgdg main" \
      > /etc/apt/sources.list.d/pgdg.list \
 && apt-get update \
 && apt-get install -y --no-install-recommends postgresql-client-16 \
 && rm -rf /var/lib/apt/lists/* /var/cache/apt/*

# 源码
COPY . .

# 数据目录（由 compose 挂载卷覆盖）
RUN mkdir -p /app/projects /app/data

# 容器内日志实时输出到 stdout（不加缓冲，日志可被 docker logs 立即读到）
ENV PYTHONUNBUFFERED=1
ENV LOG_LEVEL=INFO

EXPOSE 8003

CMD ["python", "-m", "uvicorn", "src.api.main:app", "--host", "0.0.0.0", "--port", "8003"]
