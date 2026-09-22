import json
import os

# Check all chapters across all projects
print("=== 项目章节列表 ===\n")

for pid in ['12f967f6', '3952f432', '540158c9']:
    project_file = f'projects/{pid}/project.json'
    if os.path.exists(project_file):
        with open(project_file, 'r', encoding='utf-8') as f:
            data = json.load(f)
            print(f"项目 {pid}: {data.get('name', 'Unknown')}")
    
    chapters_dir = f'projects/{pid}/章节'
    if os.path.exists(chapters_dir):
        volumes = sorted(os.listdir(chapters_dir))
        for vol in volumes:
            vol_path = os.path.join(chapters_dir, vol)
            if os.path.isdir(vol_path):
                chapters = sorted(os.listdir(vol_path))
                print(f"  {vol}: {len(chapters)} 章")
    else:
        print(f"  (无章节目录)")
    print()