import os
os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"

from sentence_transformers import SentenceTransformer
import numpy as np

def transliterate_devanagari(text: str) -> str:
    if not text:
        return ""
    VOWELS = {
        'अ': 'a', 'आ': 'aa', 'इ': 'i', 'ई': 'ee', 'उ': 'u', 'ऊ': 'oo',
        'ऋ': 'ri', 'ए': 'e', 'ऐ': 'ai', 'ओ': 'o', 'औ': 'au',
        'अं': 'am', 'अः': 'ah', 'ऑ': 'o', 'ऍ': 'e'
    }
    MATRAS = {
        'ा': 'aa', 'ि': 'i', 'ी': 'ee', 'ु': 'u', 'ू': 'oo',
        'ृ': 'ri', 'े': 'e', 'ै': 'ai', 'ो': 'o', 'ौ': 'au',
        'ॅ': 'e', 'ॉ': 'o', 'ं': 'n', 'ँ': 'n', 'ः': 'h'
    }
    CONSONANTS = {
        'क': 'k', 'ख': 'kh', 'ग': 'g', 'घ': 'gh', 'ङ': 'ng',
        'च': 'ch', 'छ': 'chh', 'ज': 'j', 'झ': 'jh', 'ञ': 'ny',
        'ट': 't', 'ठ': 'th', 'ड': 'd', 'ढ': 'dh', 'ण': 'n',
        'त': 't', 'थ': 'th', 'द': 'd', 'ध': 'dh', 'न': 'n',
        'प': 'p', 'फ': 'ph', 'ब': 'b', 'भ': 'bh', 'म': 'm',
        'य': 'y', 'र': 'r', 'ल': 'l', 'व': 'v',
        'श': 'sh', 'ष': 'sh', 'स': 's', 'ह': 'h',
        'क्ष': 'ksh', 'त्र': 'tr', 'ज्ञ': 'gy',
        'क़': 'q', 'ख़': 'kh', 'ग़': 'gh', 'ज़': 'z', 'ड़': 'r', 'ढ़': 'rh', 'फ़': 'f'
    }
    VIRAMA = '्'
    res = []
    chars = list(text)
    n = len(chars)
    i = 0
    while i < n:
        c = chars[i]
        next_c = chars[i+1] if i + 1 < n else None
        if c in VOWELS:
            res.append(VOWELS[c])
        elif c in CONSONANTS:
            base = CONSONANTS[c]
            if next_c == VIRAMA:
                res.append(base)
                i += 1
            elif next_c in MATRAS:
                res.append(base + MATRAS[next_c])
                i += 1
            else:
                if next_c and next_c.isalpha() and next_c not in ' \t\n\r.,!?-/':
                    res.append(base + 'a')
                else:
                    res.append(base)
        elif c in MATRAS:
            res.append(MATRAS[c])
        else:
            res.append(c)
        i += 1
    return "".join(res)

model = SentenceTransformer('all-MiniLM-L6-v2', local_files_only=True)
samples = [
    "समय रैना",
    "सैयद मुश्ताक अली",
    "यमुना एक्सप्रेसवे",
    "सुप्रिया सुले",
    "पंडित जवाहरलाल नेहरू",
    "चाचा नेहरू"
]
trans_samples = [f"{s} ({transliterate_devanagari(s)})" for s in samples]

embs = model.encode(trans_samples, normalize_embeddings=True)
sims = np.dot(embs, embs.T)

for i in range(len(samples)):
    for j in range(i+1, len(samples)):
        print(f"'{samples[i]}' <-> '{samples[j]}': {sims[i, j]:.4f}")
