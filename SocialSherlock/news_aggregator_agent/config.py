"""
Configuration module for News Aggregator Agent.
Encapsulates all thresholds, API endpoints, weights, and environment variables.
"""

from __future__ import annotations
import os
from pathlib import Path
from typing import Dict, List, Optional
from pydantic import BaseModel, Field
from dotenv import load_dotenv

# Automatically load environment variables from .env file
load_dotenv()


class IngestionConfig(BaseModel):
    """Configuration for RSS and API ingestion."""
    default_rss_feeds: List[str] = Field(
        default_factory=lambda: [
            "https://news.google.com/rss",
            "https://www.indiatoday.in/rss/home",
            "https://www.indiatoday.in/rss/1206578",
            "https://feeds.bbci.co.uk/news/rss.xml",
            "https://rss.nytimes.com/services/xml/rss/nyt/World.xml",
            "https://www.reutersagency.com/feed/?best-topics=world&post_type=best",
            "https://apnews.com/hub/ap-top-news?format=rss",
        ]
    )
    request_timeout_seconds: int = 15
    max_retries: int = 3
    user_agent: str = (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
    )
    max_articles_per_feed: int = 25
    min_article_length_chars: int = 150
    trafilatura_fallback_to_soup: bool = True


class DeduplicationConfig(BaseModel):
    """Configuration for MinHash / SimHash near-duplicate clustering."""
    minhash_num_permutations: int = 128
    jaccard_similarity_threshold: float = 0.85
    rolling_window_hours: int = 24
    simhash_bit_length: int = 64
    simhash_distance_threshold: int = 3
    n_gram_size: int = 3


class NERCorefConfig(BaseModel):
    """Configuration for Hybrid NER and Coreference Resolution."""
    enable_coref: bool = True
    max_coref_distance_sentences: int = 4
    fast_ner_confidence_threshold: float = 0.60
    specialized_ner_provider: str = "groq"  # "groq", "ollama", or "heuristic"
    groq_model: str = "llama-3.3-70b-versatile"
    ollama_model: str = "qwen2.5:7b"
    ollama_base_url: str = "http://localhost:11434"


class EntityLinkingConfig(BaseModel):
    """Configuration for Retrieve-and-Rerank Entity Linking."""
    bm25_top_k: int = 10
    dense_vector_top_k: int = 10
    cross_encoder_threshold: float = 0.70
    nil_threshold: float = 0.65
    graph_prior_boost_weight: float = 0.25
    wikidata_sparql_url: str = "https://query.wikidata.org/sparql"
    wikidata_api_url: str = "https://www.wikidata.org/w/api.php"
    wikidata_request_timeout: int = 10
    entity_uri_prefix: str = "entity://"


class OSINTHandleConfig(BaseModel):
    """Configuration for Cross-Platform Handle Resolution & Tiered Evidence Scoring."""
    # Tiered Scoring Backbone (agent.md & prompt.md spec)
    tier_a_base: float = 0.90
    tier_b_base: float = 0.55
    tier_c_base: float = 0.30
    stacking_cap_without_tier_a: float = 0.95
    loopback_boost: float = 1.0

    # Auto-commit (pre-approved queue) vs review thresholds
    auto_commit_threshold: float = 0.85
    review_queue_threshold: float = 0.50

    # Probabilistic feature weights (fallback)
    w_bio: float = 0.35
    w_handle: float = 0.20
    w_network: float = 0.25
    w_topic: float = 0.20

    # Verification settings
    check_rel_me: bool = True
    check_schema_jsonld: bool = True
    check_bluesky_mastodon_dns: bool = True

    # Social Searcher API (https://www.social-searcher.com/)
    social_searcher_api_key: Optional[str] = Field(default_factory=lambda: os.getenv("SOCIAL_SEARCHER_API_KEY"))
    social_searcher_base_url: str = "https://api.social-searcher.com/v2"

    # Compliant Search Dorking APIs
    brave_search_api_key: Optional[str] = Field(default_factory=lambda: os.getenv("BRAVE_SEARCH_API_KEY"))
    bing_search_api_key: Optional[str] = Field(default_factory=lambda: os.getenv("BING_SEARCH_API_KEY"))
    google_cse_api_key: Optional[str] = Field(default_factory=lambda: os.getenv("GOOGLE_CSE_API_KEY"))
    google_cse_cx: Optional[str] = Field(default_factory=lambda: os.getenv("GOOGLE_CSE_CX"))

    # Knowledge Graph & Authority Portals
    kg_search_api_key: Optional[str] = Field(default_factory=lambda: os.getenv("KG_SEARCH_API_KEY") or os.getenv("GOOGLE_API_KEY"))
    google_places_api_key: Optional[str] = Field(default_factory=lambda: os.getenv("GOOGLE_PLACES_API_KEY") or os.getenv("GOOGLE_API_KEY"))
    eci_portal_url: str = "https://affidavit.eci.gov.in"
    myneta_base_url: str = "https://myneta.info"
    pib_directory_url: str = "https://pib.gov.in"
    wayback_cdx_url: str = "http://web.archive.org/cdx/search/cdx"


class HITLConfig(BaseModel):
    """Configuration for Human-in-the-Loop Gate."""
    auto_commit_threshold: float = 0.85
    review_queue_threshold: float = 0.50
    enable_negative_constraints: bool = True
    auto_expire_pending_days: int = 14


class GraphConfig(BaseModel):
    """Configuration for Bi-Temporal Knowledge Graph."""
    db_path: Path = Path("D:/trinetra/data/news_graph.db")
    storage_type: str = "sqlite"  # "sqlite", "json", or "postgres"
    track_provenance: bool = True


class DeepDiveConfig(BaseModel):
    """Configuration for Autonomous Deep-Dive Scout and Multi-Platform Profiler."""
    max_expansion_queries: int = 4
    max_articles_per_pivot: int = 5
    min_depth_score_for_expansion: float = 0.40
    llm_provider: str = Field(default_factory=lambda: os.getenv("LLM_PROVIDER", "groq"))
    ollama_model: str = Field(default_factory=lambda: os.getenv("OLLAMA_MODEL", "hf.co/Jackrong/DeepSeek-V4-Pro-Qwen3.5-9B-MTP-GGUF:Q4_K_M"))
    groq_model: str = Field(default_factory=lambda: os.getenv("GROQ_MODEL", "openai/gpt-oss-120b"))
    ollama_base_url: str = Field(default_factory=lambda: os.getenv("OLLAMA_BASE_URL", "http://localhost:11434"))
    enable_email_discovery: bool = True
    platforms_to_scan: List[str] = Field(
        default_factory=lambda: [
            "x", "twitter", "facebook", "instagram", "youtube", "reddit", "discord", "linkedin", "telegram", "email"
        ]
    )


class AgentConfig(BaseModel):
    """Master configuration object for the News Aggregator Agent."""
    app_name: str = "Trinetra News Aggregator & Ground Truth Engine"
    debug: bool = False
    data_dir: Path = Path("D:/trinetra/data")
    cache_dir: Path = Path("D:/trinetra/data/cache")

    # API Keys (loaded from env)
    groq_api_key: Optional[str] = Field(default_factory=lambda: os.getenv("GROQ_API_KEY"))
    newsapi_key: Optional[str] = Field(default_factory=lambda: os.getenv("NEWSAPI_KEY"))
    gnews_api_key: Optional[str] = Field(default_factory=lambda: os.getenv("GNEWS_API_KEY"))

    # Component Configs
    ingestion: IngestionConfig = Field(default_factory=IngestionConfig)
    deduplication: DeduplicationConfig = Field(default_factory=DeduplicationConfig)
    ner_coref: NERCorefConfig = Field(default_factory=NERCorefConfig)
    entity_linking: EntityLinkingConfig = Field(default_factory=EntityLinkingConfig)
    osint_handle: OSINTHandleConfig = Field(default_factory=OSINTHandleConfig)
    hitl: HITLConfig = Field(default_factory=HITLConfig)
    graph: GraphConfig = Field(default_factory=GraphConfig)
    deep_dive: DeepDiveConfig = Field(default_factory=DeepDiveConfig)

    def init_directories(self) -> None:
        """Ensure all required directories exist on disk."""
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.graph.db_path.parent.mkdir(parents=True, exist_ok=True)


# Global default configuration instance
config = AgentConfig()
config.init_directories()
