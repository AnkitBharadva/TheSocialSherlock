"""
Comprehensive Unit and Integration Tests for India-Scoped OSINT Connectors and Tiered Evidence Scoring.
"""

import pytest
import asyncio
from datetime import datetime, timezone

from news_aggregator_agent.models.entity import CanonicalEntity, EntityType
from news_aggregator_agent.models.handle import (
    PlatformType,
    HandleScope,
    SocialHandle,
    PlatformEvidence,
    PlatformHandleResult
)
from news_aggregator_agent.osint_resolution.probabilistic_scorer import ProbabilisticScorer
from news_aggregator_agent.osint_resolution.transliteration_normalizer import IndicTransliterationNormalizer
from news_aggregator_agent.osint_resolution.website_footer_parser import WebsiteFooterParser
from news_aggregator_agent.osint_resolution.telegram_about_parser import TelegramAboutParser
from news_aggregator_agent.osint_resolution.whatsapp_number_matcher import WhatsAppNumberMatcher
from news_aggregator_agent.osint_resolution.social_searcher_connector import SocialSearcherConnector
from news_aggregator_agent.osint_resolution.dork_generator import SearchDorkGenerator
from news_aggregator_agent.osint_resolution.eci_affidavit_connector import ECIAffidavitConnector
from news_aggregator_agent.osint_resolution.wikidata_connector import WikidataConnector
from news_aggregator_agent.osint_resolution.loopback_verifier import LoopbackVerifier
from news_aggregator_agent.osint_resolution.handle_resolver import OSINTHandleResolver


def test_indic_transliteration_normalizer():
    normalizer = IndicTransliterationNormalizer()
    
    # 1. Test script detection
    assert normalizer.contains_indic_script("नरेन्द्र मोदी") is True
    assert normalizer.contains_indic_script("Narendra Modi") is False

    # 2. Test honorific stripping
    cleaned = normalizer.strip_honorifics("Shri Narendra Modi Ji")
    assert "Shri" not in cleaned and "Ji" not in cleaned
    assert "Narendra Modi" in cleaned

    # 3. Test Devanagari transliteration
    latin = normalizer.transliterate_devanagari("नरेन्द्र")
    assert "n" in latin and "r" in latin


def test_tiered_evidence_scoring():
    scorer = ProbabilisticScorer()

    # 1. Tier A alone (Base 0.90 -> clears pre-approved threshold >= 0.85)
    ev_tier_a = [
        PlatformEvidence(signal="ECI_FORM_26", tier="A", source_url="https://affidavit.eci.gov.in", snippet="Declared @narendramodi")
    ]
    score_a, tier_a = scorer.score_tiered_evidence(ev_tier_a)
    assert score_a >= 0.90
    assert tier_a == "A"

    # 2. Tier B alone (Base 0.55 -> needs 2nd signal to clear 0.85)
    ev_tier_b_single = [
        PlatformEvidence(signal="WEBSITE_FOOTER", tier="B", source_url="https://narendramodi.in", snippet="Twitter link in footer")
    ]
    score_b1, tier_b1 = scorer.score_tiered_evidence(ev_tier_b_single)
    assert score_b1 == 0.55
    assert tier_b1 == "B"

    # 3. Tier B + Tier B stacked (0.55 + 0.30 = 0.85 -> clears pre-approved threshold >= 0.85)
    ev_tier_b_double = [
        PlatformEvidence(signal="WEBSITE_FOOTER", tier="B", source_url="https://narendramodi.in"),
        PlatformEvidence(signal="TELEGRAM_ABOUT", tier="B", source_url="https://t.me/s/narendramodi")
    ]
    score_b2, tier_b2 = scorer.score_tiered_evidence(ev_tier_b_double)
    assert score_b2 >= 0.85
    assert tier_b2 == "B"

    # 4. Tier B + Tier C stacked (0.55 + 0.15 = 0.70 -> enters standard review queue)
    ev_tier_b_plus_c = [
        PlatformEvidence(signal="WEBSITE_FOOTER", tier="B", source_url="https://narendramodi.in"),
        PlatformEvidence(signal="SOCIAL_SEARCHER", tier="C", source_url="https://social-searcher.com")
    ]
    score_bc, tier_bc = scorer.score_tiered_evidence(ev_tier_b_plus_c)
    assert score_bc == 0.70
    assert tier_bc == "B"

    # 5. Confirmed Loopback Flat Boost -> 1.0
    score_loop, tier_loop = scorer.score_tiered_evidence(ev_tier_b_single, loopback_confirmed=True)
    assert score_loop == 1.0

    # 6. Tier C alone (Base 0.30, capped at <= 0.45 -> below 0.50 discard threshold)
    ev_tier_c = [
        PlatformEvidence(signal="SITE_DORK", tier="C", source_url="https://x.com/random_user"),
        PlatformEvidence(signal="SOCIAL_SEARCHER", tier="C", source_url="https://social-searcher.com")
    ]
    score_c, tier_c = scorer.score_tiered_evidence(ev_tier_c)
    assert score_c < 0.50
    assert tier_c == "C"


def test_whatsapp_number_matcher():
    matcher = WhatsAppNumberMatcher()

    # 1. Test number extraction
    text = "For press inquiries contact wa.me/919876543210 or call +91-98765-43210"
    numbers = matcher.extract_numbers_from_text(text)
    assert "919876543210" in numbers

    # 2. Test cross-platform corroboration
    cand1 = {
        "platform": "twitter",
        "handle_name": "modi_office",
        "bio": "Official updates. WhatsApp: wa.me/919876543210",
        "profile_url": "https://x.com/modi_office",
        "evidence_list": []
    }
    cand2 = {
        "platform": "facebook",
        "handle_name": "modi.official",
        "bio": "Official page. Contact us at +91 9876543210",
        "profile_url": "https://facebook.com/modi.official",
        "evidence_list": []
    }

    corroborations = matcher.corroborate_cross_platform_numbers([cand1, cand2])
    assert len(corroborations) == 1
    h1, h2, ev = corroborations[0]
    assert ev.signal == "WHATSAPP_MATCH"
    assert ev.tier == "B"
    assert "919876543210" in ev.snippet


def test_website_footer_parser_html_parsing():
    parser = WebsiteFooterParser()
    entity = CanonicalEntity(
        entity_id="entity://person/arvind_kejriwal",
        canonical_slug="arvind_kejriwal",
        canonical_name="Arvind Kejriwal",
        entity_type=EntityType.PERSON
    )

    sample_html = """
    <html>
    <body>
        <h1>Official Portal</h1>
        <footer>
            <a href="https://twitter.com/ArvindKejriwal">Twitter</a>
            <a href="https://t.me/ArvindKejriwalAAP">Telegram Channel</a>
            <a href="https://youtube.com/@ArvindKejriwalOfficial">YouTube</a>
            <a href="https://instagram.com/arvindkejriwal">Instagram</a>
        </footer>
    </body>
    </html>
    """

    candidates = parser._parse_html_for_social_links(sample_html, "https://arvindkejriwal.in", entity)
    assert len(candidates) >= 4

    platforms = {c["platform"] for c in candidates}
    assert "twitter" in platforms or "x" in platforms
    assert "telegram" in platforms
    assert "youtube" in platforms
    assert "instagram" in platforms

    for c in candidates:
        assert c["evidence"].tier == "B"
        assert c["evidence"].signal == "WEBSITE_FOOTER"


def test_dork_generator_query_building():
    generator = SearchDorkGenerator()
    entity = CanonicalEntity(
        entity_id="entity://person/mamata_banerjee",
        canonical_slug="mamata_banerjee",
        canonical_name="Mamata Banerjee",
        entity_type=EntityType.PERSON,
        roles=["Chief Minister"],
        parent_organizations=["AITC"],
        transliteration_variants=["ममता बनर्जी", "Mamata Bandyopadhyay"]
    )

    queries = generator.generate_dork_queries(entity)
    assert len(queries) >= 6

    query_strings = " ".join([q[1] for q in queries])
    assert "site:t.me" in query_strings
    assert "site:instagram.com" in query_strings
    assert "Mamata Banerjee" in query_strings


def test_full_handle_resolver_pipeline():
    async def _run():
        resolver = OSINTHandleResolver()

        entity = CanonicalEntity(
            entity_id="entity://person/test_candidate",
            canonical_slug="test_candidate",
            canonical_name="Test Candidate",
            entity_type=EntityType.PERSON,
            roles=["Member of Parliament"],
            parent_organizations=["National Congress"]
        )

        # Provide candidate handles with Tier A and Tier B evidence
        candidates_input = [
            {
                "platform": "x",
                "handle_name": "test_mp",
                "profile_url": "https://x.com/test_mp",
                "bio": "Official MP account",
                "evidence": PlatformEvidence(signal="ECI_FORM_26", tier="A", source_url="https://affidavit.eci.gov.in", snippet="Form 26 affidavit"),
                "evidence_list": [PlatformEvidence(signal="ECI_FORM_26", tier="A", source_url="https://affidavit.eci.gov.in", snippet="Form 26 affidavit")]
            },
            {
                "platform": "telegram",
                "handle_name": "test_channel",
                "profile_url": "https://t.me/test_channel",
                "bio": "Telegram announcements",
                "evidence": PlatformEvidence(signal="TELEGRAM_ABOUT", tier="B", source_url="https://t.me/s/test_channel", snippet="Telegram channel"),
                "evidence_list": [PlatformEvidence(signal="TELEGRAM_ABOUT", tier="B", source_url="https://t.me/s/test_channel", snippet="Telegram channel")]
            }
        ]

        handles, contacts = await resolver.resolve_entity_handles(
            entity=entity,
            candidate_handles=candidates_input,
            auto_generate_footprint=False  # Do not hit external live search in unit test
        )

        assert len(handles) >= 1
        # Check that priority platforms map is populated on entity
        assert "platform_handles_map" in entity.model_dump()
        assert "x" in entity.platform_handles_map
        assert "telegram" in entity.platform_handles_map

    asyncio.run(_run())
