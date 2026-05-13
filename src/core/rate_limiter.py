# -*- coding: utf-8 -*-
"""
速率限制器 - 基于 slowapi 的请求限流
"""
from slowapi import Limiter
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded
from fastapi import Request
from starlette.responses import JSONResponse


def get_user_identifier(request: Request) -> str:
    """获取用户标识符"""
    # 优先使用用户ID（如果已认证）
    if hasattr(request.state, 'user') and request.state.user:
        return f"user:{request.state.user.get('id', 'anonymous')}"
    # 其次使用IP
    return get_remote_address(request)


# 创建 limiter 实例（延迟初始化）
_limiter_instance = None


def get_limiter():
    global _limiter_instance
    if _limiter_instance is None:
        _limiter_instance = Limiter(key_func=get_user_identifier)
    return _limiter_instance


class LimiterHelper:
    """Limiter 辅助类"""
    @staticmethod
    def limit(limit: str):
        return get_limiter().limit(limit)


limiter = LimiterHelper()


# 速率限制异常处理
async def rate_limit_exceeded_handler(request: Request, exc: RateLimitExceeded):
    """处理速率限制异常"""
    return JSONResponse(
        status_code=429,
        content={
            "detail": "请求过于频繁，请稍后再试",
            "retry_after": exc.detail
        }
    )


# 默认速率限制装饰器
def rate_limit(limit: str = "60/minute"):
    """速率限制装饰器"""
    return limiter.limit(limit)


# 严格速率限制 - 用于写章节等重操作
def strict_rate_limit(limit: str = "10/minute"):
    """严格速率限制"""
    return limiter.limit(limit)


# 宽松速率限制 - 用于查看等轻操作
def loose_rate_limit(limit: str = "200/minute"):
    """宽松速率限制"""
    return limiter.limit(limit)