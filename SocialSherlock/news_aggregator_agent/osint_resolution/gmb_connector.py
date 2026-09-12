"""
Google My Business / Google Places OSINT Connector.
For business and local organization entities: queries Google Places API / GMB profile metadata
to extract verified website, listed social profiles, and public phone contacts.
Emits Tier B/C candidate evidence.
"""

from __future__ import annotations
import logging
import re
from typing import Dict, List, Optional, Any, Set, Tuple
from urllib.parse import quote_plus, urlparse
import httpx

from news_aggregator_agent.config import config
from news_aggregator_agent.models.entity import CanonicalEntity, EntityType
from news_aggregator_agent.models.handle import PlatformType, HandleScope, PlatformEvidence

logger = logging.getLogger(__name__)


class GMBConnector:
    """
    Connects to Google Places / Google Business API to discover organization social links.
    """

    FIND_ENDPOINT = "https://maps.googleapis.com/maps/api/place/findplacefromtext/json"
    DETAILS_ENDPOINT = "https://maps.googleapis.com/maps/api/place/details/json"

    def __init__(self, timeout: int = 10):
        self.timeout = timeout
        self.api_key = config.osint_handle.google_places_api_key

    async def fetch_business_social_profiles(
        self,
        entity: CanonicalEntity
    ) -> Tuple[List[Dict[str, Any]], Optional[str]]:
        """
        Query Google Places for business profile metadata.
        Returns: (candidate_handles, website_url)
        """
        # Only relevant for ORG / POLITICAL_PARTY / business actors
        if entity.entity_type == EntityType.PERSON:
            return [], None

        if not self.api_key:
            logger.debug("No Google Places API key configured; skipping GMB lookup")
            return [], None

        candidates: List[Dict[str, Any]] = []
        website_url: Optional[str] = None

        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                # 1. Find Place ID
                params = {
                    "input": entity.canonical_name,
                    "inputtype": "textquery",
                    "fields": "place_id,name,formatted_address",
                    "key": self.api_key
                }
                r = await client.get(self.FIND_ENDPOINT, params=params)
                if r.status_code == 200:
                    candidates_data = r.json().get("candidates", [])
                    if candidates_data:
                        place_id = candidates_data[0].get("place_id")
                        if place_id:
                            # 2. Get Place Details
                            d_params = {
                                "place_id": place_id,
                                "fields": "name,website,formatted_phone_number,international_phone_number,url",
                                "key": self.api_key
                            }
                            dr = await client.get(self.DETAILS_ENDPOINT, params=d_params)
                            if dr.status_code == 200:
                                details = dr.json().get("result", {})
                                website_url = details.get("website")
                                gmb_url = details.get("url", "")
                                phone = details.get("international_phone_number") or details.get("formatted_phone_number")

                                evidence = PlatformEvidence(
                                    signal="GMB_LISTING",
                                    tier="C",
                                    source_url=gmb_url or website_url or "",
                                    snippet=f"Google Business Profile for {entity.canonical_name}: Website={website_url}, Phone={phone}"
                                )

                                if website_url:
                                    candidates.append({
                                        "platform": PlatformType.OFFICIAL_WEBSITE.value,
                                        "handle_name": urlparse(website_url).netloc.lstrip("www."),
                                        "profile_url": website_url,
                                        "scope": HandleScope.OFFICIAL.value,
                                        "source_url": "gmb_listing",
                                        "evidence": evidence,
                                        "evidence_list": [evidence]
                                    })
        except Exception as exc:
            logger.debug(f"GMB Connector error: {exc}")

        return candidates, website_url
