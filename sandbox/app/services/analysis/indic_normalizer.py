"""
Trinetra // Indic & Multilingual Normalization Engine.
Provides deterministic phonological transliteration of Devanagari and Indic scripts
into Latin phonetic representation to prevent vector embedding collapse in models
like all-MiniLM-L6-v2.
"""
import re
from typing import Optional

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

# Unicode block offsets relative to Devanagari (0x0900)
# Designed by the Unicode Consortium on the exact same ISCII grid
INDIC_SCRIPT_RANGES = [
    (0x0980, 0x09FF, 0x0080),  # Bengali / Assamese
    (0x0A00, 0x0A7F, 0x0100),  # Gurmukhi (Punjabi)
    (0x0A80, 0x0AFF, 0x0180),  # Gujarati
    (0x0B00, 0x0B7F, 0x0200),  # Oriya (Odia)
    (0x0B80, 0x0BFF, 0x0280),  # Tamil
    (0x0C00, 0x0C7F, 0x0300),  # Telugu
    (0x0C80, 0x0CFF, 0x0380),  # Kannada
    (0x0D00, 0x0D7F, 0x0400),  # Malayalam
]


def has_indic(text: str) -> bool:
    """Check if string contains any Indic / Brahmic characters (U+0900 to U+0D7F)."""
    if not text:
        return False
    return bool(re.search(r'[\u0900-\u0D7F]', text))


def any_indic_to_devanagari(text: str) -> str:
    """
    Maps any South Asian Indic character (Telugu, Gujarati, Tamil, etc.)
    to its exact Devanagari equivalent via Unicode block alignment.
    """
    if not text:
        return ""
    chars = []
    for ch in text:
        cp = ord(ch)
        mapped = False
        for start, end, offset in INDIC_SCRIPT_RANGES:
            if start <= cp <= end:
                chars.append(chr(cp - offset))
                mapped = True
                break
        if not mapped:
            chars.append(ch)
    return "".join(chars)


def has_devanagari(text: str) -> bool:
    """Check if string contains any Devanagari characters."""
    if not text:
        return False
    return bool(re.search(r'[\u0900-\u097F]', text))


def transliterate_devanagari(text: str) -> str:
    """
    Deterministic, fast Devanagari to Latin phonetic transliterator.
    Ensures that Hindi and Indic entities have distinct English representations
    for semantic embeddings.
    """
    if not text:
        return ""
    devanagari_text = any_indic_to_devanagari(text)
    if not has_devanagari(devanagari_text):
        return text

    res = []
    chars = list(devanagari_text)
    n = len(chars)
    i = 0

    while i < n:
        c = chars[i]
        next_c = chars[i+1] if i + 1 < n else None

        if c in VOWELS:
            res.append(VOWELS[c])
        elif c in CONSONANTS:
            base = CONSONANTS.get(c, c)
            if next_c == VIRAMA:
                res.append(base)
                i += 1  # Skip virama
            elif next_c in MATRAS:
                res.append(base + MATRAS[next_c])
                i += 1  # Skip matra
            else:
                if next_c and next_c.isalpha() and next_c not in ' \t\n\r.,!?-/()[]{}':
                    res.append(base + 'a')
                else:
                    res.append(base)
        elif c in MATRAS:
            res.append(MATRAS[c])
        else:
            res.append(c)
        i += 1

    return "".join(res)


def normalize_indic_text(text: str) -> str:
    """
    Normalize text containing Indic scripts (Hindi, Marathi, Telugu, Tamil, Gujarati, Bengali, etc.).
    Returns both the original and phonetic Latin representation so tokenizers
    can capture both script nuances and English semantics without vector collapse.
    """
    if not text:
        return ""
    if has_indic(text):
        roman = transliterate_devanagari(text).strip()
        if roman and roman != text:
            return f"{text} ({roman})"
    return text
