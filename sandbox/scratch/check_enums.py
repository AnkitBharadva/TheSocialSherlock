from sqlalchemy import text
from app.db.database import sync_engine

with sync_engine.connect() as conn:
    rows = conn.execute(text("SELECT id, platform, status, title, LENGTH(body_text), threat_score, created_at FROM scan_results ORDER BY created_at DESC LIMIT 5")).fetchall()
    print("Latest 5 Scan Results:")
    for r in rows:
        print(f"ID: {r[0]} | Platform: {r[1]} | Status: {r[2]} | Chars: {r[4]} | Threat: {r[5]} | Title: {r[3]}")
