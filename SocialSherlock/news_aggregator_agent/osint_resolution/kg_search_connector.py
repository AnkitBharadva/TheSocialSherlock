"""
Google Knowledge Graph Search API Connector.
Used exclusively for:
1. Entity disambiguation before resolution starts.
2. Extracting official website URL to pass to WebsiteFooterParser.
3. Extracting Wikipedia / Wikidata URL to pass to WikidataConnector.
Does NOT treat KG API as a direct social handle source (per prompt.md spec).
"""

from __future__ import annotations
import logging
from typing import Dict, List, Optional, Any, Tuple
from urllib.parse import quote_plus
import httpx

from news_aggregator_agent.config import config
from news_aggregator_agent.models.entity import CanonicalEntity, EntityType
from news_aggregator_agent.models.handle import PlatformEvidence

logger = logging.getLogger(__name__)


class GoogleKGSearchConnector:
    """
    Connects to Google Knowledge Graph Search API to extract official website and Wikipedia links.
    """

    ENDPOINT = "https://kgsearch.googleapis.com/v1/entities:search"

    def __init__(self, timeout: int = 10):
        self.timeout = timeout
        self.api_key = config.osint_handle.kg_search_api_key

    async def disambiguate_and_extract_urls(
        self,
        entity: CanonicalEntity
    ) -> Dict[str, Any]:
        """
        Query Google Knowledge Graph to resolve disambiguation, official website, and Wikipedia URL.
        Returns metadata dict containing:
        {
            "official_website": str | None,
            "wikipedia_url": str | None,
            "kg_mid": str | None,
            "kg_description": str | None,
            "evidence": PlatformEvidence | None
        }
        """
        result: Dict[str, Any] = {
            "official_website": None,
            "wikipedia_url": None,
            "kg_mid": None,
            "kg_description": None,
            "evidence": None
        }

        if not self.api_key:
            logger.debug("No Google Knowledge Graph API key configured; skipping KG search")
            return result

        entity_type_param = "Person" if entity.entity_type == EntityType.PERSON else "Organization"
        params = {
            "query": entity.canonical_name,
            "types": entity_type_param,
            "limit": 5,
            "key": self.api_key
        }

        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                r = await client.get(self.ENDPOINT, params=params)
                if r.status_code == 200:
                    data = r.json()
                    item_list = data.get("itemListElement", [])
                    if item_list:
                        top_item = item_list[0].get("result", {})
                        result["kg_mid"] = top_item.get("@id", "")
                        result["kg_description"] = top_item.get("description", "")
                        
                        # Extract official website url
                        result["official_website"] = top_item.get("url")
                        
                        # Extract detailed description (Wikipedia)
                        detailed_desc = top_item.get("detailedDescription", {})
                        if detailed_desc and detailed_desc.get("url"):
                            result["wikipedia_url"] = detailed_desc.get("url")

                        result["evidence"] = PlatformEvidence(
                            signal="GOOGLE_KG_DISAMBIGUATION",
                            tier="C",
                            source_url=result["wikipedia_url"] or result["official_website"] or self.ENDPOINT,
                            snippet=f"Google Knowledge Graph entity disambiguation ({result['kg_mid']}): {result['kg_description']}"
                        )
                        logger.info(f"GoogleKGSearchConnector resolved KG for '{entity.canonical_name}': website={result['official_website']}, wiki={result['wikipedia_url']}")
        except Exception as exc:
            logger.debug(f"Google Knowledge Graph query failed: {exc}")

        return result
