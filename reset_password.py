# -*- coding: utf-8 -*-
"""
密码重置脚本
用于重置用户密码
"""
import os
import json
import bcrypt
from dataclasses import dataclass, asdict

# 用户数据存储
USERS_FILE = "data/users.json"

# 确保数据目录存在
os.makedirs("data", exist_ok=True)


@dataclass
class User:
    """用户模型"""
    id: str
    username: str
    password_hash: str
    email: str = None
    created_at: str = ""
    role: str = "user"  # user 或 admin


def _hash_password(password: str) -> str:
    """密码哈希"""
    return bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')


def _load_users() -> dict:
    """加载用户数据"""
    if os.path.exists(USERS_FILE):
        with open(USERS_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}


def _save_users(users: dict):
    """保存用户数据"""
    with open(USERS_FILE, "w", encoding="utf-8") as f:
        json.dump(users, f, ensure_ascii=False, indent=2)


def reset_password(username: str, new_password: str) -> bool:
    """重置用户密码"""
    users = _load_users()
    
    # 查找用户
    user_found = False
    for user_id, user_data in users.items():
        if user_data['username'] == username:
            # 更新密码
            users[user_id]['password_hash'] = _hash_password(new_password)
            user_found = True
            break
    
    if user_found:
        _save_users(users)
        return True
    return False


def list_users() -> list:
    """列出所有用户"""
    users = _load_users()
    return [user['username'] for user_id, user in users.items()]


if __name__ == "__main__":
    print("=== OpenNovel 密码重置工具 ===")
    print("当前用户列表:")
    users = list_users()
    for i, user in enumerate(users, 1):
        print(f"{i}. {user}")
    
    username = input("请输入要重置密码的用户名: ").strip()
    new_password = input("请输入新密码: ").strip()
    
    if reset_password(username, new_password):
        print(f"用户 {username} 的密码已成功重置!")
    else:
        print(f"未找到用户 {username}!")
