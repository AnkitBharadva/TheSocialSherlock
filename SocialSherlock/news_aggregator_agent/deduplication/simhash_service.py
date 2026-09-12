"""
SimHash Fingerprinting Service.
Fast bitwise 64-bit/128-bit SimHash implementation for hamming distance comparison.
"""

from __future__ import annotations
import re
import hashlib
from typing import List, Set


class SimHashService:
    """
    Computes SimHash fingerprints for rapid duplicate detection.
    """

    def __init__(self, bit_length: int = 64):
        self.bit_length = bit_length

    def compute_simhash(self, text: str) -> int:
        """Compute integer SimHash representation from text."""
        clean_text = re.sub(r"[^\w\s]", " ", text.lower())
        words = clean_text.split()
        if not words:
            return 0

        v = [0] * self.bit_length

        for word in words:
            if len(word) < 2:
                continue
            # Hash word
            h = int(hashlib.md5(word.encode("utf-8")).hexdigest(), 16)
            for i in range(self.bit_length):
                bit = (h >> i) & 1
                if bit == 1:
                    v[i] += 1
                else:
                    v[i] -= 1

        fingerprint = 0
        for i in range(self.bit_length):
            if v[i] > 0:
                fingerprint |= 1 << i

        return fingerprint

    def hamming_distance(self, hash1: int, hash2: int) -> int:
        """Calculate bitwise Hamming distance between two SimHash fingerprints."""
        x = (hash1 ^ hash2) & ((1 << self.bit_length) - 1)
        return bin(x).count("1")

    def are_near_duplicates(self, hash1: int, hash2: int, max_distance: int = 3) -> bool:
        """Return True if hamming distance is within the duplicate threshold."""
        return self.hamming_distance(hash1, hash2) <= max_distance
