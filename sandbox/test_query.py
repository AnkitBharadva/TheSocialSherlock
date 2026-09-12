import sys, traceback
from app.db.qdrant_client import qdrant_manager
try:
    res = qdrant_manager.search(query="Iran", score_threshold=0.0)
    print("Success")
except Exception as e:
    traceback.print_exc(file=sys.stdout)
