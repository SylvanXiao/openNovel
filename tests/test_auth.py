# -*- coding: utf-8 -*-
"""
认证模块测试
"""
import pytest
import uuid
from src.core.auth import (
    register_user, login_user, get_user_by_token,
    _hash_password, _generate_token
)


def unique_name(prefix: str) -> str:
    """生成唯一用户名，避免测试间冲突"""
    return f"{prefix}_{uuid.uuid4().hex[:6]}"


class TestPasswordHashing:
    """密码哈希测试"""
    
    def test_hash_produces_bcrypt_format(self):
        """bcrypt 哈希应以 $2 开头"""
        hashed = _hash_password("testpass123")
        assert hashed.startswith("$2"), f"Expected bcrypt format, got: {hashed[:5]}"
    
    def test_different_passwords_produce_different_hashes(self):
        """不同密码应产生不同哈希"""
        h1 = _hash_password("password1")
        h2 = _hash_password("password2")
        assert h1 != h2
    
    def test_same_password_produces_different_hashes(self):
        """相同密码因 salt 不同应产生不同哈希"""
        h1 = _hash_password("samepass")
        h2 = _hash_password("samepass")
        assert h1 != h2


class TestUserRegistration:
    """用户注册测试"""
    
    def test_register_new_user(self):
        """注册新用户应成功"""
        username = unique_name("testuser")
        result = register_user(username, "testpass123", "test@example.com")
        assert result["success"] is True
        assert "token" in result
        assert "user" in result
        assert result["user"]["username"] == username
    
    def test_register_duplicate_user(self):
        """注册重复用户名应失败"""
        username = unique_name("dupuser")
        register_user(username, "pass12345")
        result = register_user(username, "pass45678")
        assert result["success"] is False
        assert "已存在" in result["error"]


class TestUserLogin:
    """用户登录测试"""
    
    def test_login_with_correct_password(self):
        """正确密码登录应成功"""
        username = unique_name("loginuser")
        register_user(username, "correctpass1")
        result = login_user(username, "correctpass1")
        assert result["success"] is True
        assert "token" in result
    
    def test_login_with_wrong_password(self):
        """错误密码登录应失败"""
        username = unique_name("wronguser")
        register_user(username, "rightpass1")
        result = login_user(username, "wrongpass1")
        assert result["success"] is False
    
    def test_login_nonexistent_user(self):
        """不存在的用户登录应失败"""
        result = login_user(unique_name("nobody"), "anypass123")
        assert result["success"] is False


class TestTokenValidation:
    """Token 验证测试"""
    
    def test_valid_token_returns_user(self):
        """有效 token 应返回用户"""
        username = unique_name("tokenuser")
        result = register_user(username, "tokenpass1")
        token = result["token"]
        user = get_user_by_token(token)
        assert user is not None
        assert user.username == username
    
    def test_invalid_token_returns_none(self):
        """无效 token 应返回 None"""
        user = get_user_by_token("invalid_token_12345")
        assert user is None
    
    def test_token_generation(self):
        """token 生成应为非空字符串"""
        token = _generate_token()
        assert isinstance(token, str)
        assert len(token) > 0
