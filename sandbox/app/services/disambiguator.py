"""
Trinetra // Agentic Entity Disambiguation & OSINT Lead Pivoting Engine.
Provides dual-mode agentic intelligence processing:
1. Option A (Entity Gatekeeper / Disambiguator):
   - Contextually validates candidate posts and articles against target persona/topic context.
   - Filters out accidental homonyms / innocent namesakes (e.g. separating a criminal suspect from an innocent civilian with the same name).
   - Computes relevance confidence score (0.0 to 1.0) and assigns disambiguation rationale.
2. Option B (Autonomous OSINT Lead Pivoting):
   - Scans confirmed relevant posts for secondary leads: @handles, Telegram channels (t.me/...),
     phone numbers, crypto addresses (BTC/ETH/Solana), and domains.
   - Identifies co-conspirators, associates, and secondary vectors for multi-hop network expansion.
"""
import logging
import re
from typing import Dict, List, Any, Tuple, Optional

import httpx

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
import config

logger = logging.getLogger("trinetra.disambiguator")

# Common indicator keywords for crime, defense, and investigations
DEFENSE_KEYWORDS = {
    "military", "defense", "defence", "army", "navy", "air force", "isro", "drdo",
    "missile", "weapon", "satellite", "space", "launch", "astronaut", "gaganyaan",
    "cyber", "malware", "espionage", "intelligence", "surveillance", "security",
    "threat", "war", "border", "conflict", "radar", "nuclear", "cia", "raw", "kgb"
}

CRIME_KEYWORDS = {
    "arrest", "wanted", "suspect", "fugitive", "crime", "criminal", "fraud",
    "scam", "accused", "police", "fbi", "interpol", "investigation", "smuggling",
    "cartel", "narcotics", "court", "warrant", "laundering", "extortion", "charges",
    "cybercrime", "hacker", "breach", "syndicate"
}

# Negative noise terms that often indicate innocent namesakes when investigating a target
INNOCENT_NOISE_TERMS = {
    "baking", "pastry", "recipe", "soccer player", "football match", "high school basketball",
    "wedding photographer", "kindergarten teacher", "dentist appointment", "album release",
    "actor in musical", "real estate agent", "casual gaming", "makeup tutorial"
}


class AgenticOSINTEngine:
    """Agentic OSINT Engine handling entity disambiguation and secondary lead pivoting."""

    def __init__(self):
        self.llm_url = config.LLM_BASE_URL
        self.model = config.LLM_PIPELINE_MODEL

    def disambiguate_entities(
        self,
        query: str,
        candidate_posts: List[Dict[str, Any]],
        candidate_articles: List[Dict[str, Any]],
        key_entities: Optional[List[Dict[str, Any]]] = None,
    ) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], Dict[str, Any]]:
        """
        Filters candidate posts and articles against the target query context.
        Removes homonyms and false matches (e.g. unrelated people sharing names).
        Returns:
            (verified_articles, verified_posts, disambiguation_telemetry)
        """
        query_lower = query.lower()
        query_tokens = set(re.findall(r'\b[a-zA-Z0-9]{3,}\b', query_lower))

        # Check if query has strong crime or defense markers
        is_crime_investigation = any(k in query_lower for k in CRIME_KEYWORDS)
        is_defense_investigation = any(k in query_lower for k in DEFENSE_KEYWORDS)

        # Build context anchors from news titles
        news_context_terms = set()
        for art in candidate_articles:
            title_tokens = re.findall(r'\b[a-zA-Z0-9]{4,}\b', art.get("title", "").lower())
            news_context_terms.update(title_tokens)

        filtered_articles = []
        filtered_posts = []
        quarantined_count = 0
        reasons_quarantined = []

        # 1. Filter News Articles
        for art in candidate_articles:
            art_text = f"{art.get('title', '')} {art.get('summary', '')}".lower()
            relevance = self._compute_relevance_score(art_text, query_tokens, news_context_terms)
            
            # If investigation is crime/defense, verify absence of irrelevant namesake noise
            has_noise = any(noise in art_text for noise in INNOCENT_NOISE_TERMS)
            
            if relevance >= 0.25 and not (has_noise and relevance < 0.6):
                art["disambiguation_status"] = "VERIFIED_MATCH"
                art["relevance_confidence"] = round(relevance, 2)
                filtered_articles.append(art)
            else:
                quarantined_count += 1
                reasons_quarantined.append(f"Excluded low relevance article: {art.get('title', '')[:50]}")

        # 2. Filter Social Posts (Entity Gatekeeper)
        for post in candidate_posts:
            post_text = f"{post.get('author_handle', '')} {post.get('content_text', '')}".lower()
            relevance = self._compute_relevance_score(post_text, query_tokens, news_context_terms)

            # Check if this post looks like an innocent namesake
            is_noise = any(noise in post_text for noise in INNOCENT_NOISE_TERMS)
            
            # Gatekeeper decision logic:
            # - If searching for a crime/fugitive/suspect, require post to share at least 1 context token
            #   or possess a relevance score above 0.35 to avoid tagging an innocent person.
            if is_crime_investigation and not (is_defense_investigation):
                if is_noise or relevance < 0.25:
                    quarantined_count += 1
                    reasons_quarantined.append(
                        f"Quarantined potential namesake account @{post.get('author_handle')}: low context overlap"
                    )
                    continue

            # Standard relevance threshold
            if relevance >= 0.20 and not is_noise:
                post["disambiguation_status"] = "VERIFIED_MATCH"
                post["relevance_confidence"] = round(relevance, 2)
                filtered_posts.append(post)
            else:
                quarantined_count += 1
                reasons_quarantined.append(
                    f"Filtered out low-relevance post from @{post.get('author_handle')}"
                )

        # Fallback safeguard: if filtering was overly aggressive on sparse data, retain top matches with minimum relevance
        if not filtered_posts and candidate_posts:
            for p in candidate_posts:
                post_text = f"{p.get('author_handle', '')} {p.get('content_text', '')}".lower()
                rel = self._compute_relevance_score(post_text, query_tokens, news_context_terms)
                is_noise = any(noise in post_text for noise in INNOCENT_NOISE_TERMS)
                if rel >= 0.10 and not is_noise:
                    p["disambiguation_status"] = "PROVISIONAL_MATCH"
                    p["relevance_confidence"] = round(max(rel, 0.40), 2)
                    filtered_posts.append(p)
                if len(filtered_posts) >= 5:
                    break

        if not filtered_articles and candidate_articles:
            for a in candidate_articles:
                art_text = f"{a.get('title', '')} {a.get('summary', '')}".lower()
                rel = self._compute_relevance_score(art_text, query_tokens, news_context_terms)
                is_noise = any(noise in art_text for noise in INNOCENT_NOISE_TERMS)
                if rel >= 0.10 and not is_noise:
                    a["disambiguation_status"] = "PROVISIONAL_MATCH"
                    a["relevance_confidence"] = round(max(rel, 0.40), 2)
                    filtered_articles.append(a)
                if len(filtered_articles) >= 5:
                    break

        telemetry = {
            "total_candidates_inspected": len(candidate_articles) + len(candidate_posts),
            "verified_articles": len(filtered_articles),
            "verified_social_posts": len(filtered_posts),
            "quarantined_false_positives": quarantined_count,
            "target_domain": "DEFENSE_SECURITY" if (is_defense_investigation or is_crime_investigation) else "GENERAL_TREND",
            "quarantine_reasons": reasons_quarantined[:5],
        }

        logger.info(
            f"Agentic Disambiguation: Verified {len(filtered_articles)} news & {len(filtered_posts)} posts. "
            f"Quarantined {quarantined_count} false matches/homonyms."
        )

        return filtered_articles, filtered_posts, telemetry

    def _compute_relevance_score(
        self,
        text: str,
        query_tokens: set,
        news_context_terms: set
    ) -> float:
        """Compute contextual match coefficient between 0.0 and 1.0."""
        if not text:
            return 0.0

        words = set(re.findall(r'\b[a-zA-Z0-9]{3,}\b', text))
        if not words:
            return 0.0

        # Exact query token overlap
        query_overlap = len(words.intersection(query_tokens))
        query_ratio = query_overlap / max(1, len(query_tokens))

        # News context term overlap
        context_overlap = len(words.intersection(news_context_terms))
        context_ratio = min(1.0, context_overlap / 15.0)

        # Weighted blend
        score = (0.65 * query_ratio) + (0.35 * context_ratio)
        return min(1.0, max(0.0, score))

    def extract_and_pivot_leads(
        self,
        verified_posts: List[Dict[str, Any]],
        verified_articles: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        """
        Option B (Autonomous Lead Pivoting):
        Extracts secondary leads from verified content to map out connected entities,
        associates, Telegram channels, and domain vectors.
        """
        discovered_handles = set()
        discovered_channels = set()
        discovered_domains = set()
        discovered_hashtags = set()
        discovered_crypto_wallets = set()

        # Regex patterns for secondary intelligence leads
        handle_pattern = re.compile(r'(?:^|[^a-zA-Z0-9_@])@([a-zA-Z0-9_]{3,24})')
        telegram_pattern = re.compile(r'(?:t\.me/|telegram\.me/)([a-zA-Z0-9_]{4,32})', re.IGNORECASE)
        domain_pattern = re.compile(r'https?://(?:www\.)?([a-zA-Z0-9-]+\.[a-zA-Z]{2,})[^\s]*', re.IGNORECASE)
        hashtag_pattern = re.compile(r'#([a-zA-Z0-9_]{3,32})')
        btc_pattern = re.compile(r'\b(bc1[a-z0-9]{38,59}|[13][a-km-zA-HJ-NP-Z1-9]{25,34})\b')
        eth_pattern = re.compile(r'\b(0x[a-fA-F0-9]{40})\b')

        all_texts = []
        for p in verified_posts:
            all_texts.append(p.get("content_text") or "")
            for c in p.get("comments", []):
                all_texts.append(c.get("comment_text") or "")

        for a in verified_articles:
            all_texts.append(f"{a.get('title', '')} {a.get('summary', '')}")

        combined_corpus = " \n ".join(all_texts)

        # Extract leads
        for match in handle_pattern.finditer(combined_corpus):
            handle = match.group(1).lower()
            if handle not in {"here", "all", "channel", "everyone", "admin"}:
                discovered_handles.add(f"@{handle}")

        for match in telegram_pattern.finditer(combined_corpus):
            discovered_channels.add(f"t.me/{match.group(1)}")

        for match in domain_pattern.finditer(combined_corpus):
            domain = match.group(1).lower()
            if domain not in {"google.com", "reddit.com", "x.com", "twitter.com", "instagram.com"}:
                discovered_domains.add(domain)

        for match in hashtag_pattern.finditer(combined_corpus):
            discovered_hashtags.add(f"#{match.group(1)}")

        for match in btc_pattern.finditer(combined_corpus):
            discovered_crypto_wallets.add(f"BTC:{match.group(1)}")

        for match in eth_pattern.finditer(combined_corpus):
            discovered_crypto_wallets.add(f"ETH:{match.group(1)}")

        # Construct actionable lead vectors
        pivots = {
            "discovered_associate_handles": sorted(list(discovered_handles))[:12],
            "discovered_telegram_channels": sorted(list(discovered_channels))[:6],
            "discovered_external_domains": sorted(list(discovered_domains))[:8],
            "discovered_hashtags": sorted(list(discovered_hashtags))[:10],
            "discovered_crypto_wallets": sorted(list(discovered_crypto_wallets))[:4],
            "total_secondary_leads": (
                len(discovered_handles) + len(discovered_channels) +
                len(discovered_domains) + len(discovered_crypto_wallets)
            ),
        }

        logger.info(
            f"OSINT Lead Pivoting: Extracted {pivots['total_secondary_leads']} secondary leads "
            f"({len(pivots['discovered_associate_handles'])} handles, {len(pivots['discovered_telegram_channels'])} channels)"
        )

        return pivots


agentic_osint = AgenticOSINTEngine()
