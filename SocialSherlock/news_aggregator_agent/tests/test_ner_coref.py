"""
Tests for Coreference Resolution and Hybrid Two-Tier NER.
"""

import pytest
from news_aggregator_agent.ner_coref.coref_resolver import CoreferenceResolver
from news_aggregator_agent.ner_coref.fast_ner import FastNER
from news_aggregator_agent.ner_coref.specialized_ner import SpecializedNER
from news_aggregator_agent.ner_coref.hybrid_pipeline import HybridNERPipeline
from news_aggregator_agent.models.entity import EntityType


def test_coref_resolution_descriptive_and_pronominal():
    resolver = CoreferenceResolver()
    sample_text = (
        "Senator JD Vance introduced a new manufacturing bill in Washington today. "
        "The senator stated that domestic technology production must be fortified. "
        "He emphasized the importance of high-tech semiconductors."
    )
    resolved_text, mappings = resolver.resolve_coreferences(sample_text)
    assert len(mappings) >= 2
    # Ensure 'the senator' and 'he' resolve to JD Vance
    target_matches = [m for m in mappings if "Vance" in m["resolved_to"]]
    assert len(target_matches) >= 1


def test_fast_ner_extraction():
    fast_ner = FastNER()
    text = (
        "President Joe Biden met with executives from Microsoft Corp. and Apple Inc. "
        "in Washington to discuss cybersecurity initiatives in Japan and Germany."
    )
    mentions = fast_ner.extract_entities(text, article_id="test_art_1")
    extracted_names = {m.text: m.entity_type for m in mentions}

    assert "Joe Biden" in extracted_names
    assert extracted_names["Joe Biden"] == EntityType.PERSON
    assert any("Microsoft" in name for name in extracted_names)
    assert any("Apple" in name for name in extracted_names)


def test_specialized_ner_patterns():
    specialized = SpecializedNER()
    text = (
        "Under the EU AI Act and H.R. 4521, tech companies face strict oversight. "
        "Meanwhile, the Supreme Court heard arguments in United States v. Google LLC. "
        "The Farmers Strike Movement continued demonstrations while the Republican Party debated the measure."
    )
    mentions = specialized.extract_via_patterns(text, article_id="test_art_2")
    types_found = {m.entity_type for m in mentions}

    assert EntityType.LEGISLATION_BILL in types_found
    assert EntityType.LEGAL_CASE in types_found
    assert EntityType.PROTEST_EVENT in types_found
    assert EntityType.POLITICAL_PARTY in types_found


def test_hybrid_pipeline_sync():
    pipeline = HybridNERPipeline()
    text = (
        "Senator Bernie Sanders announced the American Jobs Act today. "
        "The senator noted that Alphabet Inc. and Amazon would be impacted."
    )
    mentions = pipeline.extract_mentions_sync(text, article_id="test_art_3")
    assert len(mentions) >= 3
    texts = [m.text for m in mentions]
    assert any("Bernie Sanders" in t for t in texts)
    assert any("American Jobs Act" in t for t in texts)
