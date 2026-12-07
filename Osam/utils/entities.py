"""
OSINT Entity & Indicator of Compromise (IOC) Extractor.
Extracts cryptocurrency wallet addresses, phone numbers, communication invite links,
emails, onion links, and geolocation coordinates from text and metadata.
"""

import re
from typing import Dict, List, Any, Set, Tuple, Optional

# Cryptocurrency Address Patterns
CRYPTO_PATTERNS = {
    "crypto_btc_legacy": re.compile(r"\b[13][a-km-zA-HJ-NP-Z1-9]{25,34}\b"),
    "crypto_btc_bech32": re.compile(r"\bbc1[ac-hj-np-z02-9]{38,59}\b", re.IGNORECASE),
    "crypto_eth_evm": re.compile(r"\b0x[a-fA-F0-9]{40}\b"),
    "crypto_tron": re.compile(r"\bT[1-9A-HJ-NP-Za-km-z]{33}\b"),
    "crypto_monero": re.compile(r"\b4[0-9AB][1-9A-HJ-NP-Za-km-z]{93}\b"),
    "crypto_solana": re.compile(r"\b[1-9A-HJ-NP-Za-km-z]{32,44}\b"),
}

# Messaging, Contact, and Web IOCs
CONTACT_PATTERNS = {
    "telegram_invite": re.compile(r"(?:https?://)?(?:t\.me|telegram\.me)/(?:joinchat/|\+)?([a-zA-Z0-9_-]{5,32})", re.IGNORECASE),
    "whatsapp_invite": re.compile(r"(?:https?://)?chat\.whatsapp\.com/([a-zA-Z0-9]{20,24})", re.IGNORECASE),
    "discord_invite": re.compile(r"(?:https?://)?(?:discord\.gg|discord\.com/invite)/([a-zA-Z0-9-]{2,32})", re.IGNORECASE),
    "email": re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,7}\b"),
    "phone": re.compile(r"(?:\+?\d{1,3}[-.\s]?)?\(?\d{2,4}\)?[-.\s]?\d{3,4}[-.\s]?\d{3,4}\b"),
    "onion_domain": re.compile(r"\b[a-z2-7]{16,56}\.onion\b", re.IGNORECASE),
}

# Geolocation Coordinates (Decimal Degrees)
GEO_COORDINATE_PATTERN = re.compile(
    r"\b(-?(?:[0-8]?[0-9]|90)(?:\.[0-9]{3,8})?)\s*,\s*(-?(?:1[0-7][0-9]|180|[0-9]?[0-9])(?:\.[0-9]{3,8})?)\b"
)


def _clean_phone(raw: str) -> Optional[str]:
    cleaned = re.sub(r"[^\d+]", "", raw)
    # Check minimum digit count for realistic phone numbers
    digits_only = re.sub(r"\D", "", cleaned)
    if len(digits_only) < 7 or len(digits_only) > 15:
        return None
    return cleaned


def extract_entities_from_text(text: str) -> Dict[str, List[str]]:
    """
    Extracts all recognized OSINT entities and IOCs from text.
    Returns a dictionary mapping entity types to de-duplicated lists of matches.
    """
    if not text or not isinstance(text, str):
        return {}

    entities: Dict[str, Set[str]] = {}

    # Extract Cryptocurrencies
    for coin_type, pattern in CRYPTO_PATTERNS.items():
        matches = pattern.findall(text)
        for match in matches:
            # Filter obvious false positives for hex or short strings
            if coin_type == "eth_evm" and match.lower() == "0x" + "0" * 40:
                continue
            entities.setdefault(coin_type, set()).add(match)

    # Extract Contact and Messaging Invites
    for kind, pattern in CONTACT_PATTERNS.items():
        if kind == "phone":
            raw_phones = pattern.findall(text)
            for p in raw_phones:
                cleaned = _clean_phone(p)
                if cleaned:
                    entities.setdefault("phone", set()).add(cleaned)
        elif kind in ("telegram_invite", "whatsapp_invite", "discord_invite"):
            raw_invites = pattern.findall(text)
            for inv in raw_invites:
                entities.setdefault(kind, set()).add(inv)
        else:
            raw_matches = pattern.findall(text)
            for m in raw_matches:
                entities.setdefault(kind, set()).add(m)

    # Extract Geolocation Coordinates
    geo_matches = GEO_COORDINATE_PATTERN.findall(text)
    for lat_s, lon_s in geo_matches:
        try:
            lat = float(lat_s)
            lon = float(lon_s)
            if -90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0:
                entities.setdefault("geo", set()).add(f"{lat:.6f},{lon:.6f}")
        except ValueError:
            pass

    # Convert sets to sorted lists
    return {k: sorted(list(v)) for k, v in entities.items() if v}


def flatten_entities_summary(entities: Dict[str, List[str]]) -> str:
    """Returns a space-separated summary token string for FTS indexing."""
    tokens = []
    for k, v in entities.items():
        for item in v:
            tokens.append(f"{k}:{item}")
            tokens.append(item)
    return " ".join(tokens)
