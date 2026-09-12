"""
128-Permutation MinHash and LSH Indexing Engine.
Computes MinHash signatures over n-gram shingles and computes Jaccard similarity.
"""

from __future__ import annotations
import re
import hashlib
from typing import List, Set, Tuple, Optional
from datasketch import MinHash, MinHashLSH

from news_aggregator_agent.config import config


class MinHashService:
    """
    Service for 128-permutation MinHash signature generation and LSH indexing.
    """

    def __init__(self, num_perm: int = 128, threshold: float = 0.85, n_gram_size: int = 3):
        self.num_perm = num_perm or config.deduplication.minhash_num_permutations
        self.threshold = threshold or config.deduplication.jaccard_similarity_threshold
        self.n_gram_size = n_gram_size or config.deduplication.n_gram_size
        self.lsh_index = MinHashLSH(threshold=self.threshold, num_perm=self.num_perm)

    def extract_shingles(self, text: str) -> Set[str]:
        """
        Extract normalized word-level and character n-gram shingles from text.
        """
        # Normalize text: lower-case, remove punctuation
        clean_text = re.sub(r"[^\w\s]", " ", text.lower())
        words = [w for w in clean_text.split() if len(w) > 1]

        shingles: Set[str] = set()

        # Word n-grams
        if len(words) >= self.n_gram_size:
            for i in range(len(words) - self.n_gram_size + 1):
                shingle = " ".join(words[i : i + self.n_gram_size])
                shingles.add(shingle)
        else:
            # Fallback to single words if text is short
            shingles.update(words)

        # Character 4-grams for typos/morphological resilience
        clean_chars = "".join(words)
        if len(clean_chars) >= 4:
            for i in range(len(clean_chars) - 3):
                shingles.add(clean_chars[i : i + 4])

        return shingles

    def compute_minhash(self, text: str) -> MinHash:
        """Generate a 128-permutation MinHash object from text."""
        m = MinHash(num_perm=self.num_perm)
        shingles = self.extract_shingles(text)
        for s in shingles:
            m.update(s.encode("utf-8"))
        return m

    def get_signature_list(self, m: MinHash) -> List[int]:
        """Extract serialized integer hashvalues list from MinHash object."""
        return [int(h) for h in m.hashvalues]

    def minhash_from_signature(self, sig: List[int]) -> MinHash:
        """Reconstruct MinHash object from signature list."""
        m = MinHash(num_perm=self.num_perm)
        import numpy as np
        m.hashvalues = np.array(sig, dtype=np.uint64)
        return m

    def compute_jaccard_similarity(self, m1: MinHash, m2: MinHash) -> float:
        """Compute estimated Jaccard similarity between two MinHash objects."""
        return float(m1.jaccard(m2))

    def compute_similarity_from_signatures(self, sig1: List[int], sig2: List[int]) -> float:
        """Compute Jaccard similarity directly from two signature lists."""
        m1 = self.minhash_from_signature(sig1)
        m2 = self.minhash_from_signature(sig2)
        return self.compute_jaccard_similarity(m1, m2)

    def insert_to_lsh(self, key: str, minhash: MinHash) -> None:
        """Insert a MinHash signature into the LSH index."""
        try:
            self.lsh_index.insert(key, minhash)
        except Exception:
            pass  # Key already in LSH or duplicate insertion

    def query_lsh(self, minhash: MinHash) -> List[str]:
        """Query LSH index for candidate matching keys with Jaccard similarity >= threshold."""
        return self.lsh_index.query(minhash)

    def remove_from_lsh(self, key: str) -> None:
        """Remove a key from LSH index."""
        try:
            self.lsh_index.remove(key)
        except KeyError:
            pass
