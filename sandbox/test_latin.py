import os
os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"

from sentence_transformers import SentenceTransformer
import numpy as np

model = SentenceTransformer('all-MiniLM-L6-v2', local_files_only=True)
titles_latin = [
    'Samay Raina',
    'Syed Mushtaq Ali Trophy',
    'Yamuna Expressway',
    'Supriya Sule',
    'Pandit Jawaharlal Nehru',
    'Chacha Nehru'
]

embs = model.encode(titles_latin, normalize_embeddings=True)
sims = np.dot(embs, embs.T)

print("TRANSLITERATED SIMILARITIES:")
for i in range(len(titles_latin)):
    for j in range(i+1, len(titles_latin)):
        print(f"'{titles_latin[i]}' <-> '{titles_latin[j]}': {sims[i, j]:.4f}")
