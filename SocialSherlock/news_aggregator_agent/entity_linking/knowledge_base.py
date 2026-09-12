"""
Knowledge Base Engine for Entity Linking.
Provides a curated entity index with Wikidata QID integration and alias stores.
"""

from __future__ import annotations
import logging
from typing import Dict, List, Optional, Any
import httpx

from news_aggregator_agent.config import config
from news_aggregator_agent.models.entity import EntityType, CandidateEntity

logger = logging.getLogger(__name__)


class KnowledgeBase:
    """
    Curated Knowledge Base storing known entities, QIDs, aliases, and biographical descriptions.
    """

    # Seed knowledge base with high-frequency entities for fast local resolution
    SEED_ENTITIES = [
        {
            "qid": "Q6279",
            "name": "Joe Biden",
            "aliases": ["Joseph Robinette Biden Jr.", "President Biden", "Biden", "Joe Biden"],
            "type": EntityType.PERSON,
            "description": "46th president of the United States, former vice president, politician from Delaware",
            "keywords": ["president", "white house", "delaware", "democrat", "senator", "administration", "potus"]
        },
        {
            "qid": "Q22686",
            "name": "Donald Trump",
            "aliases": ["Donald J. Trump", "President Trump", "Trump", "Donald John Trump"],
            "type": EntityType.PERSON,
            "description": "45th and 47th president of the United States, businessman, Republican politician",
            "keywords": ["president", "republican", "mar-a-lago", "gop", "white house", "business", "trump"]
        },
        {
            "qid": "Q107555823",
            "name": "JD Vance",
            "aliases": ["J. D. Vance", "James David Vance", "Senator Vance", "Vance"],
            "type": EntityType.PERSON,
            "description": "Vice president of the United States, former US senator from Ohio, author of Hillbilly Elegy",
            "keywords": ["senator", "ohio", "republican", "vice president", "author", "venture capital", "vance"]
        },
        {
            "qid": "Q312",
            "name": "Apple Inc.",
            "aliases": ["Apple", "Apple Computer", "AAPL"],
            "type": EntityType.ORG,
            "description": "American multinational technology company headquartered in Cupertino, California",
            "keywords": ["iphone", "ipad", "mac", "cupertino", "tim cook", "tech", "silicon valley", "ios"]
        },
        {
            "qid": "Q95",
            "name": "Google",
            "aliases": ["Google LLC", "Alphabet", "Alphabet Inc.", "Google Search"],
            "type": EntityType.ORG,
            "description": "American multinational technology company focusing on search, AI, cloud computing",
            "keywords": ["search", "alphabet", "sundar pichai", "mountain view", "android", "gemini", "ai"]
        },
        {
            "qid": "Q3884",
            "name": "Amazon",
            "aliases": ["Amazon.com", "Amazon.com Inc.", "AWS"],
            "type": EntityType.ORG,
            "description": "American multinational technology company focusing on e-commerce, cloud computing, AI",
            "keywords": ["aws", "seattle", "jeff bezos", "andy jassy", "e-commerce", "cloud", "prime"]
        },
        {
            "qid": "Q355",
            "name": "Meta Platforms",
            "aliases": ["Meta", "Facebook", "Facebook Inc.", "Meta Inc."],
            "type": EntityType.ORG,
            "description": "American multinational technology conglomerate and parent company of Facebook, Instagram",
            "keywords": ["facebook", "instagram", "mark zuckerberg", "menlo park", "threads", "whatsapp", "social media"]
        },
        {
            "qid": "Q115002933",
            "name": "OpenAI",
            "aliases": ["OpenAI Inc.", "OpenAI LLC"],
            "type": EntityType.ORG,
            "description": "American artificial intelligence research organization behind ChatGPT and GPT-4",
            "keywords": ["chatgpt", "gpt-4", "sam altman", "san francisco", "artificial intelligence", "llm", "ai"]
        },
        {
            "qid": "Q29570",
            "name": "Nvidia",
            "aliases": ["Nvidia Corporation", "NVIDIA", "NVDA"],
            "type": EntityType.ORG,
            "description": "American multinational technology company designing GPUs and AI hardware",
            "keywords": ["gpu", "jensen huang", "santa clara", "geforce", "cuda", "h100", "blackwell", "ai chips"]
        },
        {
            "qid": "Q30",
            "name": "United States",
            "aliases": ["USA", "US", "United States of America", "America"],
            "type": EntityType.GPE,
            "description": "Country in North America comprising 50 states",
            "keywords": ["washington", "federal", "american", "congress", "president"]
        },
        {
            "qid": "Q1397",
            "name": "Ohio",
            "aliases": ["State of Ohio", "OH"],
            "type": EntityType.GPE,
            "description": "State in the Midwestern region of the United States",
            "keywords": ["columbus", "cleveland", "cincinnati", "midwest", "senate", "governor"]
        }
    ]

    def __init__(self):
        self.entities: Dict[str, Dict[str, Any]] = {}
        self.alias_to_qids: Dict[str, List[str]] = {}

        # Load seed entities
        for ent in self.SEED_ENTITIES:
            qid = ent["qid"]
            self.entities[qid] = ent
            for alias in ent["aliases"]:
                clean = alias.lower().strip()
                if clean not in self.alias_to_qids:
                    self.alias_to_qids[clean] = []
                if qid not in self.alias_to_qids[clean]:
                    self.alias_to_qids[clean].append(qid)

    def search_local(self, query: str) -> List[CandidateEntity]:
        """Search local curated knowledge base for matching entity candidates."""
        clean_q = query.lower().strip()
        candidates: List[CandidateEntity] = []

        # 1. Exact alias match
        if clean_q in self.alias_to_qids:
            for qid in self.alias_to_qids[clean_q]:
                ent = self.entities[qid]
                candidates.append(
                    CandidateEntity(
                        qid=qid,
                        canonical_name=ent["name"],
                        aliases=ent["aliases"],
                        description=ent["description"],
                        entity_type=ent["type"],
                        kb_url=f"https://www.wikidata.org/wiki/{qid}",
                        score=0.95,
                        metadata={"keywords": ent.get("keywords", [])}
                    )
                )

        # 2. Substring/token match
        for qid, ent in self.entities.items():
            if any(c.qid == qid for c in candidates):
                continue
            for alias in ent["aliases"]:
                clean_alias = alias.lower()
                if clean_q in clean_alias or clean_alias in clean_q:
                    candidates.append(
                        CandidateEntity(
                            qid=qid,
                            canonical_name=ent["name"],
                            aliases=ent["aliases"],
                            description=ent["description"],
                            entity_type=ent["type"],
                            kb_url=f"https://www.wikidata.org/wiki/{qid}",
                            score=0.80,
                            metadata={"keywords": ent.get("keywords", [])}
                        )
                    )
                    break

        return candidates

    async def search_wikidata_api(self, query: str, limit: int = 5) -> List[CandidateEntity]:
        """Query live Wikidata Search API (wbsearchentities) for entities."""
        candidates: List[CandidateEntity] = []
        url = config.entity_linking.wikidata_api_url
        params = {
            "action": "wbsearchentities",
            "search": query,
            "language": "en",
            "format": "json",
            "limit": limit,
            "type": "item"
        }
        headers = {"User-Agent": config.ingestion.user_agent}

        try:
            async with httpx.AsyncClient(timeout=config.entity_linking.wikidata_request_timeout) as client:
                resp = await client.get(url, params=params, headers=headers)
                if resp.status_code == 200:
                    data = resp.json()
                    for item in data.get("search", []):
                        qid = item.get("id")
                        label = item.get("label", "")
                        desc = item.get("description", "")
                        aliases = item.get("aliases", [])

                        if not qid or not label:
                            continue

                        # Heuristic classify entity type from description
                        etype = self._infer_type_from_desc(desc)

                        candidates.append(
                            CandidateEntity(
                                qid=qid,
                                canonical_name=label,
                                aliases=[label] + aliases,
                                description=desc,
                                entity_type=etype,
                                kb_url=f"https://www.wikidata.org/wiki/{qid}",
                                score=0.70,
                                metadata={"from_live_wikidata": True}
                            )
                        )
        except Exception as e:
            logger.debug(f"Wikidata API query failed for '{query}': {e}")

        return candidates

    def _infer_type_from_desc(self, desc: str) -> EntityType:
        """Infer EntityType from Wikidata short description."""
        ld = desc.lower()
        if any(w in ld for w in ["politician", "president", "senator", "person", "businessman", "actor", "author", "minister"]):
            return EntityType.PERSON
        if any(w in ld for w in ["company", "corporation", "organization", "agency", "institution", "enterprise", "group"]):
            return EntityType.ORG
        if any(w in ld for w in ["country", "city", "state", "capital", "nation", "republic", "municipality", "province"]):
            return EntityType.GPE
        if any(w in ld for w in ["act", "bill", "law", "statute", "legislation", "treaty"]):
            return EntityType.LEGISLATION_BILL
        if any(w in ld for w in ["court case", "lawsuit", "trial", "legal case"]):
            return EntityType.LEGAL_CASE
        if any(w in ld for w in ["protest", "strike", "demonstration", "movement"]):
            return EntityType.PROTEST_EVENT
        return EntityType.MISC
