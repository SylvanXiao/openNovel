# -*- coding: utf-8 -*-
"""
任务队列 worker 独立进程（P0-3）

用法：
    python scripts/run_worker.py
环境变量：
    OPENNOVEL_DB_URL / OPENNOVEL_DATA_DIR 与后端一致
    OPENNOVEL_WORKER_POLL 轮询间隔秒，默认 2
"""
import asyncio
import logging
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.core.secret_files import load_secret_files  # noqa: E402
load_secret_files()

from src.core import jobs  # noqa: E402
from src.core.job_runner import run_forever  # noqa: E402

logging.basicConfig(level=getattr(logging, os.getenv("LOG_LEVEL", "INFO").upper(), logging.INFO),
                    format="%(asctime)s %(levelname)s %(name)s: %(message)s")


if __name__ == "__main__":
    jobs.init_db()
    try:
        asyncio.run(run_forever(float(os.getenv("OPENNOVEL_WORKER_POLL", "2"))))
    except KeyboardInterrupt:
        pass
