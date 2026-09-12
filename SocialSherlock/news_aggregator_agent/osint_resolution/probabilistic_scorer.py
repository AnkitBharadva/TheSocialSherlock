"""
Probabilistic OSINT Handle Verification Engine (Weighted Scoring Tier).
Implements composite confidence equation:
S_match = w1*S_bio + w2*S_handle + w3*S_network + w4*S_topic
"""

from __future__ import annotations
import re
import logging
from typing import List, Dict, Set, Optional, Tuple, Any
from rapidfuzz import fuzz, distance

from news_aggregator_agent.config import config
from news_aggregator_agent.models.entity import CanonicalEntity
from news_aggregator_agent.models.handle import HandleConfidenceScore

logger = logging.getLogger(__name__)


class ProbabilisticScorer:
    """
    Computes composite verification confidence for unverified candidate handles.
    """

    def __init__(
        self,
        w_bio: Optional[float] = None,
        w_handle: Optional[float] = None,
        w_network: Optional[float] = None,
        w_topic: Optional[float] = None
    ):
        self.w_bio = w_bio or config.osint_handle.w_bio
        self.w_handle = w_handle or config.osint_handle.w_handle
        self.w_network = w_network or config.osint_handle.w_network
        self.w_topic = w_topic or config.osint_handle.w_topic

    def score_candidate_handle(
        self,
        handle_name: str,
        profile_bio: str,
        entity: CanonicalEntity,
        network_connections: Optional[List[str]] = None,
        account_topics: Optional[List[str]] = None
    ) -> HandleConfidenceScore:
        """
        Compute weighted composite match score:
        1. S_bio (0.35): Name, location, organization overlap in bio
        2. S_handle (0.20): Levenshtein/token similarity vs known aliases
        3. S_network (0.25): Shared mutual connections with already verified entities
        4. S_topic (0.20): Topic embedding/token similarity
        """
        # 1. Bio Match Score (S_bio)
        s_bio, overlap_tokens = self._compute_bio_score(profile_bio, entity)

        # 2. Handle Similarity Score (S_handle)
        s_handle, handle_ratio = self._compute_handle_score(handle_name, entity)

        # 3. Network Connection Score (S_network)
        s_network, shared_count = self._compute_network_score(network_connections, entity)

        # 4. Topic Similarity Score (S_topic)
        s_topic, topic_ratio = self._compute_topic_score(account_topics, profile_bio, entity)

        # Composite Score Calculation
        composite = (
            (self.w_bio * s_bio) +
            (self.w_handle * s_handle) +
            (self.w_network * s_network) +
            (self.w_topic * s_topic)
        )

        composite_rounded = round(min(1.0, max(0.0, composite)), 4)

        return HandleConfidenceScore(
            s_bio=round(s_bio, 4),
            s_handle=round(s_handle, 4),
            s_network=round(s_network, 4),
            s_topic=round(s_topic, 4),
            composite_score=composite_rounded,
            bio_overlap_tokens=overlap_tokens,
            handle_similarity_ratio=round(handle_ratio, 4),
            shared_connections_count=shared_count,
            topic_similarity_ratio=round(topic_ratio, 4)
        )

    def score_tiered_evidence(
        self,
        evidence_list: List[Any],
        loopback_confirmed: bool = False,
        feature_score: Optional[HandleConfidenceScore] = None
    ) -> Tuple[float, str]:
        """
        Compute confidence score according to the Tiered Evidence Stacking Formula (prompt.md spec):
        - Tier A (ECI Form-26, PIB, Wikidata): Base 0.90 (clears pre-approved queue alone).
        - Tier B (Website footer, Telegram About, WhatsApp match, Bio link): Base 0.55.
          (stacks with 2nd independent B/C signal; capped at 0.95 without Tier A or loopback).
        - Tier C (Social Searcher, site: dorking, Google KG, GMB): Base 0.30.
          (candidate-generating only; Tier C alone never resolves and is capped at < 0.50).
        - Confirmed Bidirectional Loopback: Flat boost to 1.0.
        Returns: (final_score, highest_tier)
        """
        if loopback_confirmed:
            return 1.0, "B"

        if not evidence_list:
            # Fallback to feature score if no structured evidence
            base = feature_score.composite_score if feature_score else 0.40
            return round(base, 4), "C"

        tier_a_count = 0
        tier_b_signals = set()
        tier_c_signals = set()

        for ev in evidence_list:
            tier = getattr(ev, "tier", "C").upper()
            sig = getattr(ev, "signal", "UNKNOWN")
            if tier == "A":
                tier_a_count += 1
            elif tier == "B":
                tier_b_signals.add(sig)
            else:
                tier_c_signals.add(sig)

        # 1. Tier A Signal Present
        if tier_a_count > 0:
            score = config.osint_handle.tier_a_base  # 0.90
            # Corroborating Tier B or C adds additional confidence
            if tier_b_signals or len(tier_c_signals) >= 1:
                score = min(1.0, score + 0.08)
            return round(score, 4), "A"

        # 2. Tier B Signals Present
        if tier_b_signals:
            score = config.osint_handle.tier_b_base  # 0.55
            # Stack with second independent Tier B signal (+0.30)
            if len(tier_b_signals) >= 2:
                score += 0.30  # = 0.85 (pre-approved)
            # Or stack with Tier C signals (+0.15 per distinct C signal)
            elif tier_c_signals:
                score += min(0.30, len(tier_c_signals) * 0.15)  # e.g. 0.55 + 0.30 = 0.85

            # Stacking cap at 0.95 without Tier A or loopback
            score = min(config.osint_handle.stacking_cap_without_tier_a, score)
            return round(score, 4), "B"

        # 3. Tier C Signals Only (Candidate-generating only, NEVER resolves alone)
        # Even with multiple Tier C signals, capped at 0.45 (< 0.50 discard threshold)
        c_score = min(0.45, config.osint_handle.tier_c_base + (len(tier_c_signals) - 1) * 0.05)
        return round(c_score, 4), "C"

    def _compute_bio_score(self, bio: str, entity: CanonicalEntity) -> Tuple[float, List[str]]:
        """Evaluate name, location, affiliation, and keyword overlap in bio text."""
        if not bio:
            return 0.10, []

        bio_clean = bio.lower()
        overlap_tokens: List[str] = []
        score = 0.0

        # Check full name, last name, or aliases in bio
        name_parts = entity.canonical_name.lower().split()
        if entity.canonical_name.lower() in bio_clean:
            score += 0.70
            overlap_tokens.append(entity.canonical_name)
        elif len(name_parts) > 1 and name_parts[-1] in bio_clean and len(name_parts[-1]) > 3:
            score += 0.45
            overlap_tokens.append(name_parts[-1])
        else:
            for alias in entity.aliases:
                if alias.lower() in bio_clean:
                    score += 0.50
                    overlap_tokens.append(alias)
                    break

        # Check locations and jurisdiction regions
        all_locs = entity.locations + getattr(entity, "jurisdiction_regions", [])
        for loc in all_locs:
            if loc and loc.lower() in bio_clean:
                score += 0.30
                overlap_tokens.append(loc)

        # Check affiliations, parent organizations, and roles
        all_affs = entity.affiliations + getattr(entity, "parent_organizations", []) + getattr(entity, "roles", [])
        for aff in all_affs:
            if aff and aff.lower() in bio_clean:
                score += 0.30
                overlap_tokens.append(aff)

        return min(1.0, score), overlap_tokens

    def _compute_handle_score(self, handle_name: str, entity: CanonicalEntity) -> Tuple[float, float]:
        """Compute string and moniker similarity between handle username and entity name / aliases."""
        clean_handle = re.sub(r"[^a-zA-Z0-9]", "", handle_name.lower().lstrip("@"))
        if not clean_handle:
            return 0.0, 0.0

        best_ratio = 0.0
        aliases_to_test = [entity.canonical_name] + entity.aliases + [entity.canonical_slug]
        
        # Add initials / acronym (e.g. SRK for Shah Rukh Khan, DNJP for Dimagi Naxal Janta Party)
        words = entity.canonical_name.split()
        if len(words) >= 2:
            initials = "".join([w[0].lower() for w in words if w])
            aliases_to_test.append(initials)

        for alias in aliases_to_test:
            clean_alias = re.sub(r"[^a-zA-Z0-9]", "", alias.lower())
            if not clean_alias:
                continue
            r_sort = fuzz.token_sort_ratio(clean_handle, clean_alias) / 100.0
            r_partial = fuzz.partial_ratio(clean_handle, clean_alias) / 100.0
            r_ratio = max(r_sort, r_partial)

            if r_ratio > best_ratio:
                best_ratio = r_ratio

        return best_ratio, best_ratio

    def _compute_network_score(
        self,
        network_connections: Optional[List[str]],
        entity: CanonicalEntity
    ) -> Tuple[float, int]:
        """Check mutual connections, aliases, or co-followed accounts."""
        if not network_connections:
            return 0.20, 0

        shared = 0
        known_affiliations = set(
            [a.lower() for a in entity.affiliations] +
            [o.lower() for o in getattr(entity, "parent_organizations", [])] +
            [r.lower() for r in getattr(entity, "roles", [])] +
            [al.lower() for al in entity.aliases]
        )

        for conn in network_connections:
            if conn.lower() in known_affiliations:
                shared += 1

        if shared >= 2:
            return 1.0, shared
        elif shared == 1:
            return 0.85, shared

        return 0.40, 0

    def _compute_topic_score(
        self,
        account_topics: Optional[List[str]],
        bio: str,
        entity: CanonicalEntity
    ) -> Tuple[float, float]:
        """Check domain topic consistency between account and entity."""
        known_bio = (entity.bio_summary or "").lower()
        entity_keywords = set(re.findall(r"\w+", known_bio))
        for aff in (entity.affiliations + getattr(entity, "parent_organizations", []) + getattr(entity, "roles", []) + [entity.canonical_name]):
            entity_keywords.update(re.findall(r"\w+", aff.lower()))

        test_text = " ".join(account_topics or []) + " " + (bio or "")
        account_words = set(re.findall(r"\w+", test_text.lower()))

        if not entity_keywords or not account_words:
            return 0.50, 0.50

        intersection = entity_keywords.intersection(account_words)
        jaccard = len(intersection) / len(entity_keywords.union(account_words))

        topic_score = min(1.0, jaccard * 5.0)
        return max(0.30, topic_score), topic_score
