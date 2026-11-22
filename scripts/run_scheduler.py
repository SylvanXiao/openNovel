# -*- coding: utf-8 -*-
"""
独立调度进程（P0-4）

用法：
    python scripts/run_scheduler.py
说明：
    - 多副本部署时，所有 Web 进程设 OPENNOVEL_SCHEDULER_IN_WEB=0，只让本进程扫描到期任务
    - 即使误开多个调度进程，同一时间槽的 job 由 idempotency_key 唯一约束去重
    - 补跑策略：OPENNOVEL_SCHEDULE_CATCHUP=none（默认，只记 skipped）/ last（补最后一次）
"""
import asyncio
import logging
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.core.secret_files import load_secret_files  # noqa: E402
load_secret_files()

from src.api.routers.schedules import run_scheduler_forever  # noqa: E402
from src.core import jobs  # noqa: E402

logging.basicConfig(level=getattr(logging, os.getenv("LOG_LEVEL", "INFO").upper(), logging.INFO),
                    format="%(asctime)s %(levelname)s %(name)s: %(message)s")


if __name__ == "__main__":
    jobs.init_db()
    try:
        asyncio.run(run_scheduler_forever(float(os.getenv("OPENNOVEL_SCHEDULER_POLL", "10"))))
    except KeyboardInterrupt:
        pass
