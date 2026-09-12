"""
Cross-Platform India-Scoped OSINT Handle & Digital Footprint Resolution Engine.
Orchestrates:
1. Indic Transliteration Normalization
2. Google Knowledge Graph Disambiguation & URL Extraction
3. Tier A Authority Connectors (ECI Form-26 Affidavit, PIB Directory, Wikidata Claims)
4. Tier B Web & Bio Connectors (Official Website Footer/Header, Telegram About, WhatsApp Number Corroboration)
5. Tier C Social Searcher & Search Dorking (Social Searcher API, Brave/Google CSE/Bing Dorks, GMB, LLM Profiler)
6. Bidirectional Loopback Verification (Flat 1.0 boost)
7. Wayback Machine CDX Bi-temporal Anchors (valid_from / valid_to)
8. Tiered Stacking & Platform-level Result Aggregation (Priority: X, Telegram, Instagram, Facebook, Reddit, YouTube)
"""

from __future__ import annotations
import logging
from typing import List, Dict, Optional, Any, Tuple, Set

from news_aggregator_agent.config import config
from news_aggregator_agent.models.entity import CanonicalEntity, EntityType
from news_aggregator_agent.models.handle import (
    PlatformType,
    HandleScope,
    VerificationMethod,
    SocialHandle,
    HandleConfidenceScore,
    ContactPoint,
    PlatformEvidence,
    PlatformHandleResult
)
from news_aggregator_agent.osint_resolution.transliteration_normalizer import IndicTransliterationNormalizer
from news_aggregator_agent.osint_resolution.kg_search_connector import GoogleKGSearchConnector
from news_aggregator_agent.osint_resolution.eci_affidavit_connector import ECIAffidavitConnector
from news_aggregator_agent.osint_resolution.pib_directory_connector import PIBDirectoryConnector
from news_aggregator_agent.osint_resolution.wikidata_connector import WikidataConnector
from news_aggregator_agent.osint_resolution.website_footer_parser import WebsiteFooterParser
from news_aggregator_agent.osint_resolution.telegram_about_parser import TelegramAboutParser
from news_aggregator_agent.osint_resolution.whatsapp_number_matcher import WhatsAppNumberMatcher
from news_aggregator_agent.osint_resolution.social_searcher_connector import SocialSearcherConnector
from news_aggregator_agent.osint_resolution.dork_generator import SearchDorkGenerator
from news_aggregator_agent.osint_resolution.gmb_connector import GMBConnector
from news_aggregator_agent.osint_resolution.loopback_verifier import LoopbackVerifier
from news_aggregator_agent.osint_resolution.wayback_history_tracker import WaybackHistoryTracker
from news_aggregator_agent.osint_resolution.deterministic_verifier import DeterministicVerifier
from news_aggregator_agent.osint_resolution.probabilistic_scorer import ProbabilisticScorer
from news_aggregator_agent.osint_resolution.platform_search import PlatformSearchEngine
from news_aggregator_agent.osint_resolution.email_finder import EmailFinder
from news_aggregator_agent.osint_resolution.llm_profiler import LLMOSINTProfiler
from news_aggregator_agent.osint_resolution.search_grounder import LiveSearchGrounder

logger = logging.getLogger(__name__)


class OSINTHandleResolver:
    """
    Multi-Tier OSINT Social Handle & Footprint Resolution Engine for India-scoped entities.
    """

    ALLOWED_ACTOR_TYPES = {EntityType.PERSON, EntityType.ORG, EntityType.POLITICAL_PARTY}

    PRIORITY_PLATFORMS = [
        PlatformType.X,
        PlatformType.TELEGRAM,
        PlatformType.INSTAGRAM,
        PlatformType.FACEBOOK,
        PlatformType.REDDIT,
        PlatformType.YOUTUBE
    ]

    def __init__(self):
        self.transliteration_normalizer = IndicTransliterationNormalizer()
        self.kg_search = GoogleKGSearchConnector()
        self.eci_connector = ECIAffidavitConnector()
        self.pib_connector = PIBDirectoryConnector()
        self.wikidata_connector = WikidataConnector()
        self.website_footer_parser = WebsiteFooterParser()
        self.telegram_about_parser = TelegramAboutParser()
        self.whatsapp_matcher = WhatsAppNumberMatcher()
        self.social_searcher = SocialSearcherConnector()
        self.dork_generator = SearchDorkGenerator()
        self.gmb_connector = GMBConnector()
        self.loopback_verifier = LoopbackVerifier()
        self.wayback_tracker = WaybackHistoryTracker()

        # Legacy / Core components
        self.deterministic_verifier = DeterministicVerifier()
        self.probabilistic_scorer = ProbabilisticScorer()
        self.platform_searcher = PlatformSearchEngine()
        self.email_finder = EmailFinder()
        self.llm_profiler = LLMOSINTProfiler()
        self.search_grounder = LiveSearchGrounder()

    async def resolve_entity_handles(
        self,
        entity: CanonicalEntity,
        candidate_handles: Optional[List[Dict[str, Any]]] = None,
        official_website: Optional[str] = None,
        article_text: Optional[str] = None,
        auto_generate_footprint: bool = True
    ) -> Tuple[List[SocialHandle], List[ContactPoint]]:
        """
        Discover, corroborate, score, and verify authentic handles & emails for an entity.
        Adheres strictly to Tiered Evidence Stacking and Human-in-the-Loop governance.
        """
        # 1. Strict Entity Type Gating
        if entity.entity_type not in self.ALLOWED_ACTOR_TYPES:
            logger.debug(f"Skipping OSINT handle discovery for non-actor entity: {entity.canonical_name} ({entity.entity_type.value})")
            return [], []

        verified_handles: List[SocialHandle] = []
        contact_points: List[ContactPoint] = []
        candidate_pool: List[Dict[str, Any]] = list(candidate_handles or [])

        # 2. Transliteration & Regional Script Normalization
        await self.transliteration_normalizer.normalize_and_expand_variants(entity)

        # 3. Google Knowledge Graph Disambiguation
        kg_res = await self.kg_search.disambiguate_and_extract_urls(entity)
        if not official_website and kg_res.get("official_website"):
            official_website = kg_res["official_website"]
        wikipedia_url = kg_res.get("wikipedia_url")

        # 4. Extract contact emails and in-text mentions from news text
        if article_text:
            text_emails = self.email_finder.extract_emails_from_text(
                text=article_text,
                entity_id=entity.entity_id,
                entity_org=entity.parent_organizations[0] if entity.parent_organizations else None
            )
            contact_points.extend(text_emails)

            in_text_handles = self.platform_searcher.extract_handles_from_text(
                text=article_text,
                entity=entity
            )
            for ith in in_text_handles:
                ev = PlatformEvidence(
                    signal="ARTICLE_TEXT_MENTION",
                    tier="C",
                    source_url="article_text",
                    snippet=f"In-text news mention of handle @{ith['handle_name']}"
                )
                ith["evidence"] = ev
                ith["evidence_list"] = [ev]
                candidate_pool.append(ith)

        # 5. Tier A: Authority Connectors
        if auto_generate_footprint:
            # 5a. ECI Form-26 Affidavit (Political entities)
            eci_handles, eci_emails = await self.eci_connector.fetch_affidavit_handles(entity)
            candidate_pool.extend(eci_handles)
            for em in eci_emails:
                c_id = ContactPoint.generate_id(entity.entity_id, em)
                contact_points.append(
                    ContactPoint(
                        contact_id=c_id,
                        entity_id=entity.entity_id,
                        contact_type="email",
                        value=em,
                        scope=HandleScope.OFFICIAL,
                        is_verified_domain=True,
                        role_description="ECI Form-26 Sworn Affidavit Contact"
                    )
                )

            # 5b. PIB Directory
            pib_handles = await self.pib_connector.fetch_pib_handles(entity)
            candidate_pool.extend(pib_handles)

            # 5c. Wikidata Structured Claims
            wiki_handles, wiki_site, _ = await self.wikidata_connector.fetch_wikidata_handles(entity, wikipedia_url)
            candidate_pool.extend(wiki_handles)
            if not official_website and wiki_site:
                official_website = wiki_site

        # 6. Tier B: Official Website & Telegram About Parsers
        if official_website:
            web_handles = await self.website_footer_parser.extract_social_links_from_website(official_website, entity)
            candidate_pool.extend(web_handles)

            det_handles = await self.deterministic_verifier.verify_official_website(official_website, entity.entity_id)
            for dh in det_handles:
                ev = PlatformEvidence(
                    signal="DETERMINISTIC_WEB",
                    tier="A",
                    source_url=official_website,
                    snippet=dh.evidence_snippet or f"Deterministic rel=me / JSON-LD on {official_website}"
                )
                candidate_pool.append({
                    "platform": dh.platform.value,
                    "handle_name": dh.handle_name,
                    "profile_url": dh.profile_url,
                    "scope": dh.scope.value,
                    "source_url": official_website,
                    "evidence": ev,
                    "evidence_list": [ev]
                })

        # Process any candidate Telegram handles to extract About description and outbound links
        tg_candidates = [c for c in candidate_pool if str(c.get("platform", "")).lower() == "telegram"]
        for tg_c in tg_candidates:
            tg_outbound, _ = await self.telegram_about_parser.parse_channel_about(tg_c.get("handle_name", ""), entity)
            candidate_pool.extend(tg_outbound)

        # Corroborate public WhatsApp numbers across bio texts
        corroborations = self.whatsapp_matcher.corroborate_cross_platform_numbers(candidate_pool)
        for h1, h2, wa_ev in corroborations:
            h1.setdefault("evidence_list", []).append(wa_ev)
            h2.setdefault("evidence_list", []).append(wa_ev)

        # 7. Tier C: Social Searcher, Search Dorking, GMB & LLM Profiler
        if auto_generate_footprint:
            # 7a. Social Searcher API & User Search
            soc_handles = await self.social_searcher.search_social_profiles(entity)
            candidate_pool.extend(soc_handles)

            # 7b. Compliant Search Dorking
            dork_handles = await self.dork_generator.execute_dorks(entity)
            candidate_pool.extend(dork_handles)

            # 7c. GMB Business Profiles
            gmb_handles, _ = await self.gmb_connector.fetch_business_social_profiles(entity)
            candidate_pool.extend(gmb_handles)

            # 7d. LLM OSINT Profiler
            llm_candidates, discovered_monikers = await self.llm_profiler.discover_social_footprint(
                entity=entity, news_context=article_text or ""
            )
            for moniker in discovered_monikers:
                if moniker not in entity.aliases and moniker.lower() != entity.canonical_name.lower():
                    entity.aliases.append(moniker)

            for lc in llm_candidates:
                ev = PlatformEvidence(
                    signal="LLM_KNOWLEDGE_PRIOR",
                    tier="C",
                    source_url="llm_osint_knowledge_prior",
                    snippet=f"LLM OSINT persona moniker for {entity.canonical_name}: @{lc.get('handle_name')}"
                )
                lc["evidence"] = ev
                lc["evidence_list"] = [ev]
                candidate_pool.append(lc)

        # Baseline canonical candidates across priority platforms for live HTTP probing
        canonical_variants = {
            "".join(c for c in entity.canonical_name if c.isalnum()),
            entity.canonical_slug.replace("-", "_"),
            entity.canonical_slug.replace("_", "")
        }
        for var in canonical_variants:
            if len(var) >= 3:
                for plat_enum in self.PRIORITY_PLATFORMS:
                    ev = PlatformEvidence(
                        signal="CANONICAL_SLUG_PRIOR",
                        tier="C",
                        source_url="canonical_slug_prior",
                        snippet=f"Canonical profile candidate for {entity.canonical_name}: @{var}"
                    )
                    candidate_pool.append({
                        "platform": plat_enum.value,
                        "handle_name": var if plat_enum != PlatformType.INSTAGRAM else var.lower(),
                        "profile_url": self.search_grounder._build_profile_url(plat_enum, var, entity),
                        "scope": HandleScope.PERSONAL.value if entity.entity_type == EntityType.PERSON else HandleScope.CORPORATE.value,
                        "evidence": ev,
                        "evidence_list": [ev]
                    })

        # 8. Deduplicate, Probe, Loopback Verify, and Score Candidates
        grouped_candidates: Dict[Tuple[str, str], Dict[str, Any]] = {}

        for cand in candidate_pool:
            plat_raw = str(cand.get("platform", "x")).lower()
            try:
                platform = PlatformType(plat_raw)
            except ValueError:
                platform = PlatformType.X

            handle_name = cand.get("handle_name", "").strip().lstrip("@").rstrip("/")
            if not handle_name or len(handle_name) < 2:
                continue

            key = (platform.value, handle_name.lower())
            if key not in grouped_candidates:
                grouped_candidates[key] = {
                    "platform": platform,
                    "handle_name": handle_name,
                    "profile_url": cand.get("profile_url") or f"https://{platform.value}.com/{handle_name}",
                    "scope": cand.get("scope", HandleScope.PERSONAL.value),
                    "bio": cand.get("bio", ""),
                    "source_url": cand.get("source_url", "osint_engine"),
                    "evidence_list": list(cand.get("evidence_list", []))
                }
                if cand.get("evidence") and cand["evidence"] not in grouped_candidates[key]["evidence_list"]:
                    grouped_candidates[key]["evidence_list"].append(cand["evidence"])
            else:
                # Merge evidence
                if cand.get("evidence"):
                    grouped_candidates[key]["evidence_list"].append(cand["evidence"])
                for ev in cand.get("evidence_list", []):
                    if ev not in grouped_candidates[key]["evidence_list"]:
                        grouped_candidates[key]["evidence_list"].append(ev)

        # 9. Evaluate each consolidated candidate concurrently with bounded semaphore
        platform_results_map: Dict[str, PlatformHandleResult] = {}
        for p in self.PRIORITY_PLATFORMS:
            platform_results_map[p.value] = PlatformHandleResult(platform=p, status="no_public_claim_found")

        import asyncio
        sem = asyncio.Semaphore(5)

        async def _evaluate_candidate(cand_data: Dict[str, Any]) -> Optional[SocialHandle]:
            async with sem:
                platform = cand_data["platform"]
                handle_name = cand_data["handle_name"]
                profile_url = cand_data["profile_url"]
                evidence_list: List[PlatformEvidence] = list(cand_data["evidence_list"])

                # Compute feature score
                score_obj = self.probabilistic_scorer.score_candidate_handle(
                    handle_name=handle_name,
                    profile_bio=cand_data.get("bio", ""),
                    entity=entity
                )

                # Bidirectional Loopback Check (with 6s timeout)
                is_loopback = False
                try:
                    is_loopback, loopback_ev = await asyncio.wait_for(
                        self.loopback_verifier.verify_loopback(
                            candidate_handle=cand_data,
                            entity=entity,
                            official_website=official_website
                        ),
                        timeout=6.0
                    )
                    if is_loopback and loopback_ev:
                        evidence_list.append(loopback_ev)
                except Exception as exc:
                    logger.debug(f"Loopback check timeout/error for {handle_name}: {exc}")

                # Live HTTP Probe & 404 Discarding (with 6s timeout)
                try:
                    is_valid, probe_score, probe_evidence = await asyncio.wait_for(
                        self.search_grounder.probe_and_verify_handle(
                            platform.value, handle_name, entity.canonical_name
                        ),
                        timeout=6.0
                    )
                    if not is_valid:
                        logger.debug(f"Discarding dead profile URL: {platform.value}/@{handle_name} ({probe_evidence})")
                        return None

                    # If live profile is confirmed active with entity name match, record Tier B evidence
                    if probe_score >= 0.85:
                        evidence_list.append(PlatformEvidence(
                            signal="LIVE_PROFILE_PROBE",
                            tier="B",
                            source_url=profile_url,
                            snippet=probe_evidence
                        ))
                    elif probe_score >= 0.70:
                        evidence_list.append(PlatformEvidence(
                            signal="LIVE_PROFILE_PROBE",
                            tier="C",
                            source_url=profile_url,
                            snippet=probe_evidence
                        ))
                except Exception as exc:
                    logger.debug(f"Probe timeout/error for {handle_name}: {exc}")
                    return None

                # Calculate Tiered Confidence Score
                final_score, best_tier = self.probabilistic_scorer.score_tiered_evidence(
                    evidence_list=evidence_list,
                    loopback_confirmed=is_loopback,
                    feature_score=score_obj
                )

                # If score < 0.50, discard per prompt.md spec
                if final_score < config.osint_handle.review_queue_threshold:
                    logger.debug(f"Candidate {platform.value}/@{handle_name} scored {final_score:.2f} (< 0.50) -> Discarded")
                    return None

                # Wayback Historical Timeline Tracking (with 5s timeout)
                valid_from, valid_to = None, None
                try:
                    valid_from, valid_to = await asyncio.wait_for(
                        self.wayback_tracker.track_handle_history(profile_url),
                        timeout=5.0
                    )
                except Exception as exc:
                    logger.debug(f"Wayback history timeout/error for {handle_name}: {exc}")

                status = "confirmed" if final_score >= config.osint_handle.auto_commit_threshold else "pending_review"
                verif_method = (
                    VerificationMethod.LOOPBACK_CONFIRM if is_loopback
                    else (
                        VerificationMethod.ECI_AFFIDAVIT if any(e.signal == "ECI_FORM_26" for e in evidence_list)
                        else (
                            VerificationMethod.PIB_DIRECTORY if any(e.signal == "PIB_DIRECTORY" for e in evidence_list)
                            else (
                                VerificationMethod.OFFICIAL_DIRECTORY if best_tier == "A"
                                else (
                                    VerificationMethod.WEBSITE_FOOTER if best_tier == "B"
                                    else VerificationMethod.PROBABILISTIC_WEIGHTED
                                )
                            )
                        )
                    )
                )

                scope_enum = HandleScope(cand_data.get("scope", "personal")) if cand_data.get("scope") in {"personal", "official", "corporate"} else HandleScope.PERSONAL
                h_id = SocialHandle.generate_id(entity.entity_id, platform, handle_name)

                return SocialHandle(
                    handle_id=h_id,
                    entity_id=entity.entity_id,
                    platform=platform,
                    handle_name=handle_name,
                    profile_url=profile_url,
                    scope=scope_enum,
                    verification_method=verif_method,
                    confidence_score=final_score,
                    confidence_tier=best_tier,
                    status=status,
                    source_url=cand_data.get("source_url", "osint_resolution"),
                    valid_from=valid_from,
                    valid_to=valid_to,
                    evidence_list=evidence_list,
                    loopback_confirmed=is_loopback,
                    bio_text=cand_data.get("bio"),
                    evidence_snippet=evidence_list[0].snippet if evidence_list else None,
                    scoring_breakdown=score_obj
                )

        eval_results = await asyncio.gather(*[_evaluate_candidate(c) for c in grouped_candidates.values()])
        for handle_node in eval_results:
            if not handle_node:
                continue

            verified_handles.append(handle_node)

            plat_val = handle_node.platform.value
            if plat_val in platform_results_map:
                current_p = platform_results_map[plat_val]
                if handle_node.confidence_score > current_p.confidence:
                    platform_results_map[plat_val] = PlatformHandleResult(
                        platform=handle_node.platform,
                        handle=handle_node.handle_name,
                        status="resolved" if handle_node.status == "confirmed" else "unresolved",
                        confidence=handle_node.confidence_score,
                        confidence_tier=handle_node.confidence_tier,
                        evidence=handle_node.evidence_list,
                        valid_from=handle_node.valid_from,
                        valid_to=handle_node.valid_to,
                        confirmed_by_human=False
                    )

        # Update entity with platform results map and contacts
        entity.platform_handles_map = {k: v.model_dump() for k, v in platform_results_map.items()}

        for cp in contact_points:
            dict_rep = {
                "email": cp.value,
                "scope": cp.scope.value,
                "verified": cp.is_verified_domain,
                "role": cp.role_description
            }
            if dict_rep not in entity.contact_emails:
                entity.contact_emails.append(dict_rep)

        logger.info(
            f"Resolved {len(verified_handles)} handles and {len(contact_points)} contacts for entity '{entity.canonical_name}' "
            f"(Priority platforms: {[f'{p.value}:{platform_results_map[p.value].status}' for p in self.PRIORITY_PLATFORMS]})"
        )
        return verified_handles, contact_points
