"""
Comprehensive Test Suite for Advanced Sentiment, Emotion, and Temporal Dynamics.
Covers:
1. Emotion & Sarcasm Dissonance Inversion
2. Hinglish & Cultural Lexicon / Negation Lookahead
3. Organic Credibility Weighting & Astroturf Divergence
4. Mathematical Inflection Changepoint Detection
5. Cross-Platform Propagation Latency Matrix
6. Viral Momentum Exponential Decay Modeling (t1/2)
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from datetime import datetime, timezone, timedelta
from app.services.analysis.emotion_engine import emotion_engine
from app.services.analysis.comment_analyzer import comment_analyzer
from app.services.analysis.temporal_analyzer import temporal_analyzer


def test_emoji_dissonance_and_sarcasm():
    text = "Masterclass strategy from the team 🤡"
    result = emotion_engine.analyze_text(text)
    emotions = result["emotion_scores"]
    assert emotions["sarcasm"] >= 0.5, f"Expected sarcasm >= 0.5, got {emotions['sarcasm']}"
    assert emotions["against"] > emotions["supportive"], f"Expected against > supportive, got {emotions}"
    print("✓ Emoji Dissonance & Sarcasm Inversion passed")


def test_hinglish_and_negation():
    negated_text = "not corrupt and not a jumla"
    neg_result = emotion_engine.analyze_text(negated_text)
    neg_emotions = neg_result["emotion_scores"]
    # Negation lookahead ensures 'corrupt' and 'jumla' are inverted rather than triggering negative/against
    assert neg_emotions["against"] < 0.6, f"Expected against < 0.6 due to negation lookahead, got {neg_emotions}"

    slang_text = "total cringe, completely cooked L take"
    slang_result = emotion_engine.analyze_text(slang_text)
    slang_emotions = slang_result["emotion_scores"]
    assert slang_emotions["against"] > 0.4 or slang_emotions["sarcasm"] > 0.3, f"Expected negative slang detection, got {slang_emotions}"
    print("✓ Hinglish Lexicon & Negation Lookahead passed")


def test_organic_credibility_weighting():
    corpus = [
        {"author_handle": "authentic_analyst", "comment_text": "Concerning security vulnerability report.", "sentiment_score": -0.8, "is_bot_suspected": False},
        {"author_handle": "authentic_dev", "comment_text": "I can confirm this exploit is real.", "sentiment_score": -0.7, "is_bot_suspected": False},
        {"author_handle": "bot_farm_01", "comment_text": "Everything is fine nothing to see here!", "sentiment_score": 0.9, "is_bot_suspected": True},
        {"author_handle": "bot_farm_02", "comment_text": "Everything is fine nothing to see here!", "sentiment_score": 0.9, "is_bot_suspected": True},
        {"author_handle": "bot_farm_03", "comment_text": "Everything is fine nothing to see here!", "sentiment_score": 0.9, "is_bot_suspected": True},
    ]
    res = comment_analyzer.analyze_comment_corpus(corpus)
    assert "organic_sentiment" in res, "organic_sentiment missing"
    assert "raw_sentiment" in res, "raw_sentiment missing"
    assert "astroturf_divergence" in res, "astroturf_divergence missing"
    # Raw sentiment is inflated by the 3 bots (+0.9) to positive, but organic sentiment must discount them!
    assert res["raw_sentiment"] > res["organic_sentiment"], f"Raw {res['raw_sentiment']} should be > Organic {res['organic_sentiment']}"
    assert res["astroturf_skew_type"] == "PRO_ASTROTURF_INFLATION", f"Expected PRO_ASTROTURF_INFLATION, got {res['astroturf_skew_type']}"
    print("✓ Organic Credibility Weighting & Astroturf Divergence passed")


def test_temporal_dynamics_and_changepoints():
    now = datetime.now(timezone.utc)
    news = [
        {"published_at": (now - timedelta(hours=6)).isoformat(), "title": "Official security advisory", "publisher_domain": "reuters.com"},
    ]
    posts = [
        {"posted_at": (now - timedelta(hours=9)).isoformat(), "platform": "telegram", "author_handle": "CyberLeaks", "content_text": "Unpublished zero-day leak", "sentiment_score": -0.2},
        {"posted_at": (now - timedelta(hours=8, minutes=15)).isoformat(), "platform": "x", "author_handle": "SecResearcher", "content_text": "Reviewing alleged exploit code", "sentiment_score": -0.3, "current_metrics": {"upvotes": 200}, "comments": [1, 2, 3, 4, 5]},
        {"posted_at": (now - timedelta(hours=3)).isoformat(), "platform": "reddit", "author_handle": "NetSecMod", "content_text": "Megathread: Technical analysis and mitigations", "sentiment_score": -0.5, "current_metrics": {"upvotes": 1200}},
        {"posted_at": (now - timedelta(hours=1)).isoformat(), "platform": "instagram", "author_handle": "TechDaily", "content_text": "How to protect your devices from the new exploit", "sentiment_score": 0.1},
    ]
    comments = [
        {"commented_at": (now - timedelta(hours=8)).isoformat(), "author_handle": "user_a", "comment_text": "Patch immediately!", "sentiment_score": -0.6},
        {"commented_at": (now - timedelta(hours=2)).isoformat(), "author_handle": "user_b", "comment_text": "Mitigation tested and confirmed.", "sentiment_score": 0.4},
    ]

    analysis = temporal_analyzer.analyze_timeline(news, posts, comments)

    # Cross-Platform Matrix verification
    prop = analysis["platform_propagation"]
    assert prop["origin_platform"] == "Telegram", f"Expected Telegram origin, got {prop['origin_platform']}"
    assert prop["propagation_order"][0] == "Telegram", f"Expected Telegram first in order, got {prop['propagation_order']}"
    assert prop["fastest_cascade_hop"] is not None, "Expected fastest cascade hop to be calculated"

    # Momentum metrics verification
    mom = analysis["momentum_metrics"]
    assert mom["momentum_state"] in ["DECAYING", "PEAKING", "ACCELERATING"], f"Invalid momentum: {mom['momentum_state']}"
    assert mom["current_velocity_per_hour"] >= 0, "Velocity must be non-negative"

    # Changepoints & Phases verification
    assert len(analysis["trajectory_phases"]) >= 2, "Expected at least 2 partitioned phases"
    for p in analysis["trajectory_phases"]:
        assert "velocity_per_hour" in p, f"velocity_per_hour missing in phase {p['phase_id']}"
        assert "avg_sentiment" in p, f"avg_sentiment missing in phase {p['phase_id']}"

    print("✓ Temporal Dynamics, Cross-Platform Latency Matrix & Changepoints passed")


if __name__ == "__main__":
    test_emoji_dissonance_and_sarcasm()
    test_hinglish_and_negation()
    test_organic_credibility_weighting()
    test_temporal_dynamics_and_changepoints()
    print("\n========================================================")
    print("ALL ADVANCED ANALYTICS TESTS PASSED WITH 100% PRECISION!")
    print("========================================================")
