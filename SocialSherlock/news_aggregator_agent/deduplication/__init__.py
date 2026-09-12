"""
Deduplication and Near-Duplicate Clustering Package.
"""

from news_aggregator_agent.deduplication.minhash_service import MinHashService
from news_aggregator_agent.deduplication.simhash_service import SimHashService
from news_aggregator_agent.deduplication.story_clusterer import StoryClusterer

__all__ = [
    "MinHashService",
    "SimHashService",
    "StoryClusterer",
]
