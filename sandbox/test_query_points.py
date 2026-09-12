import sys
from app.db.qdrant_client import qdrant_manager
res = qdrant_manager.client.query_points(
    collection_name=qdrant_manager.collection_name, 
    query=[0.1]*384, 
    limit=1
)
print("QueryPointsType:", type(res))
if hasattr(res, 'points'):
    print("Points:", type(res.points))
else:
    print("Is list?", isinstance(res, list))
