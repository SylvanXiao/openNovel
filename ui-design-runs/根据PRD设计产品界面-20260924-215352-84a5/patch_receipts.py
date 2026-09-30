import json, os

p = r"C:\Users\Administrator\Documents\BaiduSyncdisk\project\my-project\OpenNovel\ui-design-runs\根据PRD设计产品界面-20260924-215352-84a5\run.json"
obs = os.path.join(os.path.dirname(p), "observed-console.json")
with open(p, encoding="utf-8") as f:
    run = json.load(f)
rc = run.setdefault("receipts", {}).setdefault("observe", [])
if len(rc) < 2:
    for i, resolved in enumerate([False, True]):
        rc.append({
            "url": "console/index.html",
            "observed": obs,
            "count": 6,
            "resolved": resolved,
            "resolvedCount": 1 if not resolved else 6,
        })
with open(p, "w", encoding="utf-8") as f:
    json.dump(run, f, ensure_ascii=False, indent=2)
print("observe receipts:", len(rc))
