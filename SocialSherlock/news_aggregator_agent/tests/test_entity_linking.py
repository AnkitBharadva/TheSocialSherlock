"""
Tests for Retrieve-and-Rerank Entity Linking, Graph Prior, and NIL Detection.
"""

import pytest
from news_aggregator_agent.entity_linking.knowledge_base import KnowledgeBase
from news_aggregator_agent.entity_linking.bm25_retriever import BM25Retriever
from news_aggregator_agent.entity_linking.candidate_generator import CandidateGenerator
from news_aggregator_agent.entity_linking.contextual_reranker import ContextualReranker
from news_aggregator_agent.entity_linking.nil_detector import NILDetector
from news_aggregator_agent.entity_linking.linker import MultiStageEntityLinker
from news_aggregator_agent.models.entity import EntityMention, EntityType


def test_bm25_candidate_retrieval():
    kb = KnowledgeBase()
    generator = CandidateGenerator(kb=kb)

    mention = EntityMention(
        mention_id="m1",
        text="Biden",
        entity_type=EntityType.PERSON,
        start_char=0,
        end_char=5,
        sentence="Biden addressed the nation from the Oval Office.",
        source_article_id="art_1"
    )

    candidates = generator.generate_candidates_sync(mention, top_k=3)
    assert len(candidates) > 0
    assert any(c.canonical_name == "Joe Biden" for c in candidates)


def test_contextual_reranker_and_graph_prior_boost():
    reranker = ContextualReranker(graph_prior_weight=0.25)
    kb = KnowledgeBase()
    generator = CandidateGenerator(kb=kb)

    # Article mentions "Vance" alongside "Ohio" and "Senate"
    mention = EntityMention(
        mention_id="m2",
        text="Senator Vance",
        entity_type=EntityType.PERSON,
        start_char=0,
        end_char=13,
        sentence="Senator Vance gave a speech in Ohio regarding domestic industry.",
        source_article_id="art_2"
    )

    candidates = generator.generate_candidates_sync(mention, top_k=3)
    article_text = "Senator Vance gave a keynote address in Columbus, Ohio discussing Senate manufacturing policy."
    co_occurring = ["Ohio", "Senate", "Columbus"]

    reranked = reranker.rerank_candidates(
        mention=mention,
        candidates=candidates,
        article_text=article_text,
        co_occurring_entities=co_occurring
    )

    assert len(reranked) > 0
    top = reranked[0]
    assert top.canonical_name == "JD Vance"
    assert top.graph_prior_score > 0.0, "Expected graph prior boost for Ohio co-occurrence"
    assert top.composite_score >= 0.85


def test_nil_detection_for_emerging_entity():
    nil_detector = NILDetector(nil_threshold=0.65)

    # An unknown local activist with no KB entry
    mention = EntityMention(
        mention_id="m3",
        text="Alex Thorne-Unknown",
        entity_type=EntityType.PERSON,
        start_char=0,
        end_char=19,
        sentence="Local activist Alex Thorne-Unknown organized the town hall.",
        source_article_id="art_3"
    )

    is_nil, uri, score = nil_detector.evaluate_candidate(mention, best_candidate=None)
    assert is_nil is True
    assert uri == "entity://person/alex_thorne_unknown"


def test_multistage_linker_sync():
    linker = MultiStageEntityLinker()

    mentions = [
        EntityMention(
            mention_id="m_biden",
            text="President Biden",
            entity_type=EntityType.PERSON,
            start_char=0,
            end_char=15,
            sentence="President Biden signed the executive order in Washington.",
            source_article_id="art_4"
        ),
        EntityMention(
            mention_id="m_apple",
            text="Apple",
            entity_type=EntityType.ORG,
            start_char=20,
            end_char=25,
            sentence="Apple announced new iPhone artificial intelligence capabilities.",
            source_article_id="art_4"
        )
    ]

    results = linker.link_mentions_sync(
        mentions=mentions,
        article_text="President Biden met in Washington. Apple announced new iPhone software."
    )

    assert len(results) == 2
    biden_res = next(r for r in results if "Biden" in r.mention_text)
    assert biden_res.qid == "Q6279" or biden_res.canonical_name == "Joe Biden"
    assert biden_res.confidence_score >= 0.75
