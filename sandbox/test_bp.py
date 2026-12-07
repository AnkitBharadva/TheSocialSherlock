import os
os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"

from sentence_transformers import SentenceTransformer
import numpy as np

model = SentenceTransformer('all-MiniLM-L6-v2', local_files_only=True)
titles = [
    'समय रैना',
    'सैयद मुश्ताक अली',
    'यमुना एक्सप्रेसवे',
    'सुप्रिया सुले',
    'पंडित जवाहरलाल नेहरू',
    'चाचा नेहरू'
]
boilerplates = [
    f"{t} is actively trending on X in India with 25K posts. Discussion and breaking commentary around {t}."
    for t in titles
]

embs_raw = model.encode(titles, normalize_embeddings=True)
embs_bp = model.encode(boilerplates, normalize_embeddings=True)

sims_raw = np.dot(embs_raw, embs_raw.T)
sims_bp = np.dot(embs_bp, embs_bp.T)

print("SIMILARITY COMPARISON:")
for i in range(len(titles)):
    for j in range(i+1, len(titles)):
        print(f"'{titles[i]}' <-> '{titles[j]}': Raw={sims_raw[i, j]:.4f} | WithBoilerplate={sims_bp[i, j]:.4f}")
