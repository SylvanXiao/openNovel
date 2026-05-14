import json

for pid in ['12f967f6', '3952f432', '540158c9']:
    try:
        with open(f'projects/{pid}/project.json', 'r', encoding='utf-8') as f:
            data = json.load(f)
            print(f"{pid}: {data.get('name', 'Unknown')}")
    except Exception as e:
        print(f"{pid}: Error - {e}")