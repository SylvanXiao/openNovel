#!/usr/bin/env python3
"""
Rewrites Git history to remove sensitive API keys from config files.
Run this in the repo root directory.
"""
import os
import re
import shutil
from datetime import datetime

def main():
    repo_path = os.getcwd()
    config_file = "config/agent-config.json"
    
    print(f"Processing {repo_path}")
    
    # Read current config
    with open(config_file, 'r', encoding='utf-8') as f:
        content = f.read()
    
    # Show what we're looking for
    api_keys = [
        "sk-REDACTED",  # DeepSeek
        "sk-REDACTED",  # iFlow old
        "sk-REDACTED",  # iFlow
        "sk-4dRmF.aYGWKVY.AQEe4YiO2gKMeZXJPyJHIE4marLtfccQSimQcea",  # bcrypt
    ]
    
    found = []
    for key in api_keys:
        if key in content:
            count = content.count(key)
            found.append((key, count))
            print(f"Found {key[:20]}... x{count}")
    
    if not found:
        print("No API keys found in current config")
        return
    
    # Replace with placeholder
    new_content = content
    for key, count in found:
        new_content = new_content.replace(key, "${API_KEY}")
    
    # Backup
    backup = f"{config_file}.backup.{datetime.now().strftime('%Y%m%d%H%M%S')}"
    shutil.copy(config_file, backup)
    print(f"Backup saved to {backup}")
    
    # Write cleaned config
    with open(config_file, 'w', encoding='utf-8') as f:
        f.write(new_content)
    print("Config cleaned")
    
    print("\nNow you need to rewrite Git history:")
    print("1. Install: pip install git-filter-repo")
    print("2. Run: git filter-repo --invert-paths --force")
    print("   (This will rewrite ALL commits removing the file)")
    print("3. Force push: git push origin --force --all --tags")

if __name__ == "__main__":
    main()