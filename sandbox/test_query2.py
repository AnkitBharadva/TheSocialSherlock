import sys, traceback
from app.db.qdrant_client import qdrant_manager
try:
    res = qdrant_manager.search(query="Iran Israel", score_threshold=0.0)
    print("Success:", len(res))
except Exception as e:
    with open("err_qdrant.txt", "w") as f:
        f.write(str(e) + "\n")
        traceback.print_exc(file=f)
