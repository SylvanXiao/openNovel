#!/usr/bin/env python3
"""
从Git历史中删除API密钥
"""
import subprocess
import os
import sys

def run(cmd):
    result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
    if result.returncode != 0:
        print(f"Error: {result.stderr}")
    return result.stdout

def main():
    repo_path = r"D:\项目\my-project\OpenNovel"
    os.chdir(repo_path)
    
    # 检查需要删除的密钥
    api_keys = [
        "sk-REDACTED",
        "sk-REDACTED",
        "sk-REDACTED",
    ]
    
    print("Creating backup...")
    run("copy .git .git.backup")
    
    print("Using BFG to remove API keys...")
    
    # 创建包含密钥的文件
    keys_file = "removed-keys.txt"
    with open(keys_file, "w") as f:
        for key in api_keys:
            f.write(key + "\n")
    
    # 使用git filter-repo
    cmd = f'git filter-repo --path-glob config/agent-config.json --invert-paths --force'
    print(f"Running: {cmd}")
    
    result = run(cmd)
    print(result)
    
    print("\nDone! Please verify and force push:")
    print("1. Check git log to confirm history is rewritten")
    print("2. Run: git push origin --force --all")
    print("3. Also push tags: git push origin --force --tags")

if __name__ == "__main__":
    main()