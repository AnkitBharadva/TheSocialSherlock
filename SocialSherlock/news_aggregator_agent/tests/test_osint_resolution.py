"""
Tests for OSINT Cross-Platform Handle Resolution and Weighted Probabilistic Scoring.
"""

import pytest
from news_aggregator_agent.osint_resolution.deterministic_verifier import DeterministicVerifier
from news_aggregator_agent.osint_resolution.probabilistic_scorer import ProbabilisticScorer
from news_aggregator_agent.osint_resolution.handle_resolver import OSINTHandleResolver
from news_aggregator_agent.models.entity import CanonicalEntity, EntityType
from news_aggregator_agent.models.handle import PlatformType, VerificationMethod


def test_deterministic_verifier_schema_jsonld():
    verifier = DeterministicVerifier()

    html = """
    <!DOCTYPE html>
    <html>
    <head>
        <script type="application/ld+json">
        {
            "@context": "https://schema.org",
            "@type": "Person",
            "name": "Senator Jane Doe",
            "sameAs": [
                "https://twitter.com/SenJaneDoe",
                "https://bsky.app/profile/janedoe.bsky.social",
                "https://youtube.com/@SenJaneDoe"
            ]
        }
        </script>
    </head>
    <body>
        <p>Official Senate website of Senator Jane Doe.</p>
        <a rel="me" href="https://mastodon.social/@janedoe">Mastodon Profile</a>
    </body>
    </html>
    """

    handles = verifier.extract_from_html(html, source_url="https://doe.senate.gov", entity_id="entity://person/jane_doe")
    assert len(handles) >= 3

    platforms = {h.platform for h in handles}
    assert PlatformType.TWITTER in platforms
    assert PlatformType.MASTODON in platforms
    assert PlatformType.BLUESKY in platforms

    # Verify deterministic confidence is 1.0 and status is confirmed
    for h in handles:
        assert h.confidence_score == 1.0
        assert h.status == "confirmed"


def test_probabilistic_weighted_scoring():
    scorer = ProbabilisticScorer(w_bio=0.35, w_handle=0.20, w_network=0.25, w_topic=0.20)

    entity = CanonicalEntity(
        entity_id="entity://person/sam_altman",
        canonical_slug="sam_altman",
        canonical_name="Sam Altman",
        entity_type=EntityType.PERSON,
        aliases=["sama", "Samuel Altman"],
        bio_summary="CEO of OpenAI, tech investor from San Francisco focusing on AI and LLMs.",
        locations=["San Francisco"],
        affiliations=["OpenAI"]
    )

    # 1. Matching candidate handle
    score_match = scorer.score_candidate_handle(
        handle_name="sama",
        profile_bio="OpenAI CEO. San Francisco, California. Working on artificial intelligence.",
        entity=entity,
        network_connections=["OpenAI", "Y Combinator"],
        account_topics=["AI", "ChatGPT", "tech"]
    )

    assert score_match.composite_score >= 0.80, f"Expected high score for genuine profile, got {score_match.composite_score}"
    assert "OpenAI" in score_match.bio_overlap_tokens or "San Francisco" in score_match.bio_overlap_tokens

    # 2. Impostor / Homonym candidate handle
    score_impostor = scorer.score_candidate_handle(
        handle_name="sam_altman_fan99",
        profile_bio="Just a random teenager in London who likes gaming and pop music.",
        entity=entity,
        network_connections=[],
        account_topics=["gaming", "minecraft"]
    )

    assert score_impostor.composite_score < 0.50, f"Expected low score for impostor profile, got {score_impostor.composite_score}"
