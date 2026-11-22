# -*- coding: utf-8 -*-
"""
认证模块测试
"""
import pytest
import uuid
from datetime import datetime, timedelta, timezone
from src.core import auth as auth_module
from src.core import user_store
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


class TestTokenGovernance:
    """Token 生命周期治理"""

    def test_token_records_created_at(self):
        """新签发 token 必须记录 created_at"""
        username = unique_name("tokentime")
        result = register_user(username, "tokenpass1")
        token = result["token"]
        from src.core.auth import _load_tokens
        entry = _load_tokens()[token]
        assert entry["created_at"]

    def test_token_limit_keeps_newest(self, monkeypatch):
        """超过单用户上限时淘汰最旧 token，新 token 仍可用"""
        import src.core.auth as auth
        from src.core import user_store
        from src.core.auth import _load_tokens

        monkeypatch.setattr(auth, "TOKEN_MAX_PER_USER", 2)
        username = unique_name("tokenlimit")
        t1 = register_user(username, "tokenpass1")["token"]
        t2 = login_user(username, "tokenpass1")["token"]
        t3 = login_user(username, "tokenpass1")["token"]

        assert get_user_by_token(t1) is None
        assert get_user_by_token(t2) is not None
        assert get_user_by_token(t3) is not None

        user = user_store.get_user_by_username(username)
        count = sum(
            1 for entry in _load_tokens().values()
            if entry["user_id"] == user["id"]
        )
        assert count == 2

    def test_login_prunes_expired_token(self):
        """过期 token 在签发新 token 时被清理"""
        import uuid
        from datetime import datetime, timedelta, timezone
        from src.core import user_store
        from src.core.auth import _load_tokens

        username = unique_name("tokenexpire")
        result = register_user(username, "tokenpass1")
        user = user_store.get_user_by_username(username)
        old_token = f"expired_{uuid.uuid4().hex}"
        past = datetime.now() - timedelta(days=1)
        user_store.insert_token(
            old_token, user["id"], past.isoformat(),
            (past - timedelta(days=7)).isoformat(),
        )
        login_user(username, "tokenpass1")

        assert old_token not in _load_tokens()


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


class TestInviteRegistration:
    """邀请制注册：模式、邀请码生命周期与一次性消费"""

    def _code(self) -> str:
        return f"INV-TEST-{uuid.uuid4().hex[:8].upper()}"

    def test_invite_mode_requires_code(self, monkeypatch):
        monkeypatch.setattr(auth_module, "REGISTRATION_MODE", "invite")
        result = register_user(unique_name("noinvite"), "invitepass1")
        assert result["success"] is False
        assert "邀请码" in result["error"]

    def test_valid_code_registers_and_is_single_use(self, monkeypatch):
        monkeypatch.setattr(auth_module, "REGISTRATION_MODE", "invite")
        code = self._code()
        expires = (datetime.now(timezone.utc) + timedelta(days=7)).isoformat()
        user_store.create_invitation(code, "admin-test", expires, "unit test")

        name = unique_name("inviteuser")
        result = register_user(name, "invitepass1", invite_code=code)
        assert result["success"] is True, result.get("error")
        assert get_user_by_token(result["token"]).username == name
        assert user_store.invitation_state(user_store.get_invitation(code)) == "used"

        second = register_user(unique_name("reuse"), "invitepass1", invite_code=code)
        assert second["success"] is False
        assert "已被使用" in second["error"] or "失效" in second["error"]

    def test_expired_code_rejected(self, monkeypatch):
        monkeypatch.setattr(auth_module, "REGISTRATION_MODE", "invite")
        code = self._code()
        expires = (datetime.now(timezone.utc) - timedelta(minutes=1)).isoformat()
        user_store.create_invitation(code, "admin-test", expires)
        result = register_user(unique_name("expiredinv"), "invitepass1", invite_code=code)
        assert result["success"] is False
        assert "过期" in result["error"]

    def test_revoked_code_rejected(self, monkeypatch):
        monkeypatch.setattr(auth_module, "REGISTRATION_MODE", "invite")
        code = self._code()
        user_store.create_invitation(code, "admin-test")
        assert user_store.revoke_invitation(code) is True
        result = register_user(unique_name("revokedinv"), "invitepass1", invite_code=code)
        assert result["success"] is False
        assert "作废" in result["error"]

    def test_closed_mode_rejects_any_registration(self, monkeypatch):
        monkeypatch.setattr(auth_module, "REGISTRATION_MODE", "closed")
        code = self._code()
        user_store.create_invitation(code, "admin-test")
        result = register_user(unique_name("closedinv"), "invitepass1", invite_code=code)
        assert result["success"] is False
        assert "关闭" in result["error"]

    def test_open_mode_registers_without_code(self, monkeypatch):
        monkeypatch.setattr(auth_module, "REGISTRATION_MODE", "open")
        result = register_user(unique_name("openreg"), "invitepass1")
        assert result["success"] is True
