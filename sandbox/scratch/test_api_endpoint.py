"""
Test FastAPI router registration for /api/investigate/osam-deep-scrape
"""
import sys
from pathlib import Path

SANDBOX_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SANDBOX_ROOT))

from main import app

routes = [r.path for r in app.routes]
print("Checking routes...")
assert "/api/investigate/osam-deep-scrape" in routes, f"Endpoint not in routes: {routes}"
print("Found endpoint: /api/investigate/osam-deep-scrape in FastAPI app!")

for r in app.routes:
    if r.path == "/api/investigate/osam-deep-scrape":
        print(f"Endpoint methods: {r.methods}")
print("ALL ROUTE CHECKS PASSED!")
