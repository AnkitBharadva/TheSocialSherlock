"""
NER and Coreference Resolution Package.
"""

from news_aggregator_agent.ner_coref.coref_resolver import CoreferenceResolver
from news_aggregator_agent.ner_coref.fast_ner import FastNER
from news_aggregator_agent.ner_coref.specialized_ner import SpecializedNER
from news_aggregator_agent.ner_coref.hybrid_pipeline import HybridNERPipeline

__all__ = [
    "CoreferenceResolver",
    "FastNER",
    "SpecializedNER",
    "HybridNERPipeline",
]
