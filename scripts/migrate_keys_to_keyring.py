#!/usr/bin/env python3
"""把散落在配置文件 / .env 里的明文 API Key 迁移到操作系统密钥环。

背景
----
项目目录常常位于网盘同步目录（如 BaiduSyncdisk）下，明文密钥会被无感上传云端；
历史上也发生过误提交进 Git 的问题。迁移后：

- 真实密钥只存在于 OS 密钥环（Windows 凭据管理器 / macOS Keychain / Linux SecretService）
- ``config/agent-config.json`` 与 ``.env`` 里只剩 ``@keyring:xxx`` 引用，可安全同步与备份
- 同用户下进程自动解密，后台服务与定时任务无需任何交互

用法::

    python scripts/migrate_keys_to_keyring.py --dry-run   # 只看计划，不改动
    python scripts/migrate_keys_to_keyring.py             # 交互式迁移
    python scripts/migrate_keys_to_keyring.py --yes       # 直接迁移
    python scripts/migrate_keys_to_keyring.py --revert    # 用备份回滚

备份默认写到项目外（``~/.opennovel/backups/``），避免备份文件本身又被同步盘上传。
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.core.secret_store import (  # noqa: E402
    ENV_PLACEHOLDER,
    SERVICE_NAME,
    backend_name,
    build_ref,
    get_secret,
    is_available,
    is_keyring_ref,
    ref_for_env_var,
    store_secret,
)

ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT / "config" / "agent-config.json"
ENV_PATH = ROOT / ".env"
BACKUP_DIR = Path.home() / ".opennovel" / "backups"

# 看起来像真实密钥（而不是占位符）的判断
_PLACEHOLDER_HINTS = ("your", "here", "xxx", "placeholder", "changeme", "example")


def _looks_like_real_key(value: str) -> bool:
    v = (value or "").strip()
    if not v:
        return False
    if is_keyring_ref(v) or ENV_PLACEHOLDER.match(v):
        return False
    low = v.lower()
    return not any(h in low for h in _PLACEHOLDER_HINTS) and len(v) >= 8


def _fingerprint(value: str) -> str:
    """只暴露前 6 位，用于人工到供应商处辨认并吊销。"""
    v = (value or "").strip()
    return f"{v[:6]}…（共 {len(v)} 字符）" if v else "(空)"


def _backup(path: Path, backup_root: Path) -> Path | None:
    if not path.exists():
        return None
    backup_root.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    dest = backup_root / f"{path.name}.{stamp}.bak"
    shutil.copy2(path, dest)
    return dest


def plan() -> dict:
    """扫描出所有待迁移的明文密钥。"""
    items: list[dict] = []

    if CONFIG_PATH.exists():
        cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8-sig"))
        for i, cred in enumerate(cfg.get("model_credentials", [])):
            key = (cred.get("api_key") or "").strip()
            if not _looks_like_real_key(key):
                continue
            provider = (cred.get("provider") or "default").strip().lower() or "default"
            items.append({
                "source": f"config/agent-config.json [model_credentials][{i}]",
                "provider": provider,
                "model": cred.get("model_name", ""),
                "value": key,
                "ref": provider,
            })

    if ENV_PATH.exists():
        for line in ENV_PATH.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            var, _, val = line.partition("=")
            val = val.strip().strip('"').strip("'")
            if not _looks_like_real_key(val):
                continue
            if var.strip() in ("API_PORT",):
                continue
            items.append({
                "source": f".env [{var.strip()}]",
                "env_var": var.strip(),
                "provider": ref_for_env_var(var.strip()),
                "model": "",
                "value": val,
                "ref": ref_for_env_var(var.strip()),
            })

    # 同一 ref 下多把不同密钥 -> 追加序号，避免互相覆盖
    used: dict[str, str] = {}
    for it in items:
        ref = it["ref"]
        if ref in used and used[ref] != it["value"]:
            idx = 2
            while f"{ref}-{idx}" in used:
                idx += 1
            ref = f"{ref}-{idx}"
        used[ref] = it["value"]
        it["ref"] = ref

    return {"items": items}


def do_migrate(dry_run: bool = False, auto_yes: bool = False) -> int:
    result = plan()
    items = result["items"]

    print(f"密钥环后端：{backend_name()}    服务名：{SERVICE_NAME}")
    if not is_available():
        print("\n[错误] 系统密钥环不可用。")
        print("  - Windows：应自动使用凭据管理器，请确认未设置 OPENNOVEL_KEYRING=0")
        print("  - Linux：需要桌面会话的 Secret Service（gnome-keyring / kwallet），"
              "服务器环境可改用环境变量方式")
        return 1

    if not items:
        print("\n未发现明文密钥，无需迁移。")
        return 0

    print(f"\n发现 {len(items)} 把明文密钥：")
    for it in items:
        target = f"  → @keyring:{it['ref']}"
        print(f"  · {it['source']:<48} {_fingerprint(it['value'])}{target}")

    if dry_run:
        print("\n[dry-run] 未做任何改动。")
        return 0

    if not auto_yes:
        ans = input("\n确认迁移？密钥会写入系统密钥环，配置文件改为引用 [y/N] ").strip().lower()
        if ans not in ("y", "yes"):
            print("已取消。")
            return 0

    # 1) 备份到项目外
    b1 = _backup(CONFIG_PATH, BACKUP_DIR)
    b2 = _backup(ENV_PATH, BACKUP_DIR)
    print(f"\n已备份到：{BACKUP_DIR}")
    for b in (b1, b2):
        if b:
            print(f"  · {b.name}")

    # 2) 写入密钥环并逐条校验可读回
    ok_refs: dict[str, str] = {}
    failed = 0
    for it in items:
        if not store_secret(it["ref"], it["value"]):
            failed += 1
            continue
        back = get_secret(it["ref"])
        if back != it["value"]:
            print(f"  [跳过] {it['ref']} 写入后无法读回，保持原状")
            failed += 1
            continue
        ok_refs[it["ref"]] = it["value"]
        print(f"  [已入环] @keyring:{it['ref']}")

    # 3) 改写配置文件
    if CONFIG_PATH.exists():
        cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8-sig"))
        changed = 0
        for cred in cfg.get("model_credentials", []):
            key = (cred.get("api_key") or "").strip()
            if not _looks_like_real_key(key):
                continue
            for ref, val in ok_refs.items():
                if val == key:
                    cred["api_key"] = build_ref(ref)
                    changed += 1
                    break
        if changed:
            CONFIG_PATH.write_text(
                json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8"
            )
            print(f"  [已改写] config/agent-config.json（{changed} 处 → @keyring 引用）")

    # 4) 清空 .env 中的明文（保留变量名，便于应急回落）
    if ENV_PATH.exists():
        lines = ENV_PATH.read_text(encoding="utf-8").splitlines()
        out, cleared = [], 0
        for line in lines:
            stripped = line.strip()
            if stripped and not stripped.startswith("#") and "=" in stripped:
                var, _, val = stripped.partition("=")
                val = val.strip().strip('"').strip("'")
                if any(val == v for v in ok_refs.values()):
                    out.append(f"# 已迁移到系统密钥环（@keyring:{ref_for_env_var(var.strip())}）；"
                               f"应急时可直接在此填入新值")
                    out.append(f"{var.strip()}=")
                    cleared += 1
                    continue
            out.append(line)
        if cleared:
            ENV_PATH.write_text("\n".join(out) + "\n", encoding="utf-8")
            print(f"  [已清空] .env（{cleared} 处明文改为空占位）")

    # 5) 同步把配置里的 ${VAR} 换成 @keyring:ref
    #    （.env 已被清空，不改的话这些凭证会因环境变量为空而失效）
    env_var_map = {
        it["env_var"]: it["ref"]
        for it in items
        if it.get("env_var") and it["ref"] in ok_refs
    }
    if env_var_map and CONFIG_PATH.exists():
        cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8-sig"))
        swapped = 0
        for cred in cfg.get("model_credentials", []):
            key = (cred.get("api_key") or "").strip()
            m = ENV_PLACEHOLDER.match(key)
            if m and m.group(1) in env_var_map:
                cred["api_key"] = build_ref(env_var_map[m.group(1)])
                swapped += 1
        if swapped:
            CONFIG_PATH.write_text(
                json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8"
            )
            print(f"  [已改写] config/agent-config.json（{swapped} 处 ${{VAR}} → @keyring 引用）")

    # 6) 待轮换清单
    print("\n" + "=" * 62)
    print("迁移完成。以下密钥请到供应商控制台吊销并重新签发：")
    print("=" * 62)
    seen = set()
    for it in items:
        fp = _fingerprint(it["value"])
        if fp in seen:
            continue
        seen.add(fp)
        print(f"  · {it['provider']:<12} {fp}")
    print("\n理由：这些密钥曾以明文形式存在于本地文件（部分曾进入 Git 历史），")
    print("      迁移只解决以后的存储问题，不撤销已泄露的旧密钥。")

    if failed:
        print(f"\n[注意] {failed} 把密钥未能入环，仍以明文留在配置文件中，请检查密钥环权限。")
        return 2
    return 0


def do_revert() -> int:
    if not BACKUP_DIR.exists():
        print(f"未找到备份目录：{BACKUP_DIR}")
        return 1
    candidates = sorted(BACKUP_DIR.glob("*.bak"), key=lambda p: p.stat().st_mtime, reverse=True)
    if not candidates:
        print("备份目录为空。")
        return 1
    print("可用备份（按时间倒序）：")
    for i, p in enumerate(candidates[:10], 1):
        print(f"  {i}. {p.name}")
    choice = input("\n选择要恢复的备份编号（直接回车取消）：").strip()
    if not choice.isdigit() or not (1 <= int(choice) <= min(10, len(candidates))):
        print("已取消。")
        return 0
    src = candidates[int(choice) - 1]
    target = CONFIG_PATH if src.name.startswith("agent-config") else ENV_PATH
    shutil.copy2(src, target)
    print(f"已恢复 {src} → {target}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="将明文 API Key 迁移到系统密钥环")
    ap.add_argument("--dry-run", action="store_true", help="只显示迁移计划，不改动任何文件")
    ap.add_argument("--yes", "-y", action="store_true", help="跳过交互确认")
    ap.add_argument("--revert", action="store_true", help="从备份恢复上一次迁移前的配置")
    ap.add_argument("--set", metavar="REF=VALUE",
                    help="直接更新密钥环中的某个密钥（轮换新 Key 后用），例如 --set deepseek=sk-new...")
    args = ap.parse_args()

    if args.revert:
        return do_revert()

    if args.set:
        if "=" not in args.set:
            print("格式应为 REF=VALUE，例如 --set deepseek=sk-new...")
            return 1
        ref, _, value = args.set.partition("=")
        ref, value = ref.strip(), value.strip()
        if not ref or not value:
            print("REF 与 VALUE 均不能为空。")
            return 1
        if not is_available():
            print(f"[错误] 密钥环不可用（后端={backend_name()}）")
            return 1
        if store_secret(ref, value) and get_secret(ref) == value:
            print(f"已更新 @keyring:{ref}（{value[:6]}…，共 {len(value)} 字符）")
            return 0
        print(f"[错误] 写入 @keyring:{ref} 失败")
        return 1

    try:
        return do_migrate(dry_run=args.dry_run, auto_yes=args.yes)
    except KeyboardInterrupt:
        print("\n已中断。")
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
