import urllib.request
import json
import time

# Give the backend 5 seconds to finish its startup hook
time.sleep(3)

print("Querying http://localhost:8000/api/trends/live...")
try:
    req = urllib.request.Request('http://localhost:8000/api/trends/live')
    with urllib.request.urlopen(req, timeout=15) as resp:
        data = json.loads(resp.read().decode('utf-8'))
        trends = data.get('trends', [])
        print(f"Total live master trends: {len(trends)}")
        for i, t in enumerate(trends[:10]):
            topic = t.get('topic_name')
            cat = t.get('category')
            traj = t.get('trajectory')
            vel = t.get('velocity_per_hour')
            vir = t.get('virality_score')
            subs = t.get('sub_trends', [])
            print(f"[{i+1}] {topic} | Cat: {cat} | Traj: {traj} | Vel: +{vel}/hr | Vir: {vir}/100")
            if len(subs) > 1:
                print(f"    Merged sub-trends ({len(subs)}):")
                for s in subs[:3]:
                    print(f"      - {s.get('title')}")
except Exception as e:
    print("Error querying trends:", e)
