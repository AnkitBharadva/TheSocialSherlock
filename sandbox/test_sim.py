import os
os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"

from sentence_transformers import SentenceTransformer
import numpy as np

model = SentenceTransformer('all-MiniLM-L6-v2', local_files_only=True)
titles = [
    'Vaibhav Sooryavanshi Leads India Historical Sikh Political Awakening',
    'समय रैना',
    'सैयद मुश्ताक अली',
    'यमुना एक्सप्रेसवे',
    'सुप्रिया सुले',
    'पंडित जवाहरलाल नेहरू',
    'चाचा नेहरू'
]
embs = model.encode(titles, normalize_embeddings=True)
sims = np.dot(embs, embs.T)
for i in range(len(titles)):
    for j in range(i+1, len(titles)):
        print(f"'{titles[i]}' <-> '{titles[j]}': {sims[i, j]:.4f}")
