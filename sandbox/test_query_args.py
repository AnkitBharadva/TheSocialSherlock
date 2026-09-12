import sys
from app.db.qdrant_client import qdrant_manager
try:
    res = qdrant_manager.client.query_points(
        collection_name=qdrant_manager.collection_name, 
        query=[0.1]*384, 
        limit=1,
        score_threshold=0.3
    )
    print("Success")
except Exception as e:
    print("Error:", e)
