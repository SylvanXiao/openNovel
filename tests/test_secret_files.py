# -*- coding: utf-8 -*-
"""Docker secrets 文件加载与数据库连接串拼装。"""
import os

import pytest

from src.core import db
from src.core.secret_files import load_secret_files, read_secret_file


def test_load_secret_files_reads_value(tmp_path, monkeypatch):
    secret = tmp_path / "openai.txt"
    secret.write_text("sk-test-value\n", encoding="utf-8")
    monkeypatch.setenv("OPENAI_API_KEY_FILE", str(secret))
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)

    loaded = load_secret_files(["OPENAI_API_KEY"])

    assert loaded == ["OPENAI_API_KEY"]
    assert os.environ["OPENAI_API_KEY"] == "sk-test-value"


def test_missing_secret_file_fails_fast(tmp_path, monkeypatch):
    monkeypatch.setenv("NVIDIA_API_KEY_FILE", str(tmp_path / "missing.txt"))
    with pytest.raises(RuntimeError, match="密钥文件不存在"):
        load_secret_files(["NVIDIA_API_KEY"])
    with pytest.raises(RuntimeError, match="不存在"):
        read_secret_file(str(tmp_path / "missing.txt"))


def test_empty_secret_file_does_not_override(tmp_path, monkeypatch):
    secret = tmp_path / "empty.txt"
    secret.write_text("", encoding="utf-8")
    monkeypatch.setenv("AGNES_API_KEY_FILE", str(secret))
    monkeypatch.setenv("AGNES_API_KEY", "keep-me")

    load_secret_files(["AGNES_API_KEY"])

    assert os.environ["AGNES_API_KEY"] == "keep-me"


def test_db_url_built_from_secret_without_password_env(tmp_path, monkeypatch):
    secret = tmp_path / "db_password.txt"
    secret.write_text("p@ss/word:ok", encoding="utf-8")
    monkeypatch.delenv("OPENNOVEL_DB_URL", raising=False)
    monkeypatch.delenv("OPENNOVEL_DB_PASSWORD", raising=False)
    monkeypatch.setenv("OPENNOVEL_DB_HOST", "postgres")
    monkeypatch.setenv("OPENNOVEL_DB_PORT", "5432")
    monkeypatch.setenv("OPENNOVEL_DB_NAME", "opennovel")
    monkeypatch.setenv("OPENNOVEL_DB_USER", "opennovel")
    monkeypatch.setenv("OPENNOVEL_DB_PASSWORD_FILE", str(secret))

    url = db.db_url()

    assert url == "postgresql://opennovel:p%40ss%2Fword%3Aok@postgres:5432/opennovel"
    assert db.dialect() == "postgres"
    assert "OPENNOVEL_DB_PASSWORD" not in os.environ


def test_db_url_requires_password_when_host_set(monkeypatch):
    monkeypatch.delenv("OPENNOVEL_DB_URL", raising=False)
    monkeypatch.delenv("OPENNOVEL_DB_PASSWORD", raising=False)
    monkeypatch.delenv("OPENNOVEL_DB_PASSWORD_FILE", raising=False)
    monkeypatch.setenv("OPENNOVEL_DB_HOST", "postgres")
    with pytest.raises(db.DatabaseError, match="缺少"):
        db.db_url()
    with pytest.raises(db.DatabaseError, match="缺少"):
        db.dialect()
