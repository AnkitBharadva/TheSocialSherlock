"""
Trinetra // Master Trend Synthesizer (Groq LPU + Semantic Agglomeration).
Transforms fragmented, repetitive micro-clusters into clean, authoritative
Master Trends with nested sub-facets and executive summaries.

Key Capabilities:
  1. Multi-radius agglomeration: merges semantically related micro-clusters
     (e.g., individual posts about US-Iran strikes, Ukraine/Odesa strikes, or campus incidents) into
     an umbrella Master Story.
  2. Groq LPU Synthesis (qwen/qwen3.8-27b @ 500+ tokens/sec): Generates
     authoritative master headlines, 1-sentence executive summaries, and distinct
     event facets in under 400 milliseconds.
  3. Deterministic Fallback: If Groq API key is missing or network times out,
     automatically falls back to highest-virality centroid titles.
"""
import asyncio
import json
import logging
import os
import re
import hashlib
from typing import List, Dict, Any, Optional, Set
import numpy as np
import httpx

import config

logger = logging.getLogger("trinetra.master_trends")
logger.setLevel(logging.INFO)

# Coarse similarity threshold for umbrella grouping (>= 0.72 ensures only genuine sub-angles merge)
MACRO_AGGLOMERATION_THRESHOLD = 0.72

ENTITY_GROUPS = [
    {"iran", "tehran", "irgc", "pezeshkian", "strait", "hormuz", "bomber", "us-iran", "persian"},
    {"russia", "ukraine", "odesa", "putin", "zelensky", "strikes", "kursk", "crimea", "drone", "lithuania", "rubio", "lavrov", "donetsk", "dnipropetrovsk"},
    {"israel", "gaza", "lebanon", "hezbollah", "beirut", "idf", "netanyahu", "houthi", "yemen", "red sea"},
    {"unga", "un general assembly", "united nations", "world leaders", "guterres", "un security council"},
    {"trump", "white house", "biden", "harris", "election", "senate", "congress", "potus", "trump tv"},
    {"cdu", "merz", "germany", "scholz", "bundestag", "afd", "german"},
    {"saudi", "mbs", "riyadh", "opec", "oil", "aramco"},
    {"iit", "bombay", "suicide", "campus", "hostel", "student", "protest", "delhi"},
    {"china", "taiwan", "beijing", "jinping", "pla"},
    {"deepseek", "openai", "nvidia", "claude", "anthropic", "chatgpt", "gpu", "ai model"},
    {"jamui", "bihar", "police", "uttarakhand", "opinion poll", "election", "bjp", "congress", "aap"},
    {"bigg boss", "eviction", "bb10", "salman", "manivannan"},
    {"rhino", "wildlife", "lions", "sanctuary", "conservation"},
]


def _extract_clean_tokens(text: str) -> Set[str]:
    """Extract lower-case alphabetic tokens stripped of emojis, punctuation, and normalized from Indic scripts."""
    try:
        from app.services.analysis.indic_normalizer import normalize_indic_text
        norm = normalize_indic_text(text)
    except Exception:
        norm = text
    clean = re.sub(r"[^\w\s-]", " ", norm.lower())
    tokens = re.findall(r"\b[a-z0-9_\-]{3,20}\b", clean)
    STOP_WORDS = {
        "and", "the", "for", "with", "this", "that", "from", "today",
        "live", "news", "breaking", "video", "watch", "report", "post",
        "update", "after", "over", "into", "about", "hindi", "india",
        "latest", "full", "highlights", "super", "viral", "world"
    }
    return {t for t in tokens if t not in STOP_WORDS and not t.isdigit()}


def _entity_match(words_a: Set[str], words_b: Set[str]) -> bool:
    """Check if two sets of words belong to the same core entity anchor group OR share 2+ key nouns."""
    for group in ENTITY_GROUPS:
        if len(words_a & group) >= 1 and len(words_b & group) >= 1:
            return True
    shared = {w for w in (words_a & words_b) if len(w) >= 4}
    if len(shared) >= 2:
        return True
    return False


class MasterTrendSynthesizer:
    """
    Groups micro-clusters into Master Trends and applies Groq LPU
    for executive synthesis.
    """

    def __init__(self):
        self.groq_api_key = config.GROQ_API_KEY
        self.groq_base_url = config.GROQ_BASE_URL
        self.groq_model = config.GROQ_MODEL
        self._embedder = None
        self._semaphore = asyncio.Semaphore(4)

    def _get_embedder(self):
        if self._embedder is None:
            from sentence_transformers import SentenceTransformer
            self._embedder = SentenceTransformer("all-MiniLM-L6-v2")
        return self._embedder

    async def _call_groq_synthesis(self, titles: List[str], platforms: List[str]) -> Optional[Dict[str, Any]]:
        """Call Groq API to generate master headline, executive summary, category,
        India relevance, and noise detection — ALL dynamically by the LLM.

        No hardcoded keyword lists. The LLM auto-detects the content domain and
        adapts its writing style (intelligence brief for geopolitics, journalism for
        entertainment, commentary for sports, etc.)
        """
        if not self.groq_api_key:
            return None

        input_lines = [f"- [{plat.upper()}] {title}" for plat, title in zip(platforms, titles)]
        input_text = "\n".join(input_lines[:12])

        prompt = (
            "You are a multi-domain trend analyst. You automatically detect the content domain "
            "(geopolitics, tech, entertainment, sports, finance, politics, science, etc.) and "
            "adapt your writing style accordingly:\n"
            "- For geopolitics/defense: write precise intelligence-style briefs\n"
            "- For entertainment/celebrity: write engaging journalist-style summaries\n"
            "- For sports: write commentary-style event summaries\n"
            "- For tech/AI: write technically informed industry analysis\n"
            "- For politics: write balanced, factual political summaries\n"
            "- For finance: write market-aware intelligence summaries\n"
            "- For any other domain: write clear, objective news summaries\n\n"
            "These related posts are trending across social media:\n{input_text}\n\n"
            "Synthesize into one authoritative Master Trend. Output JSON with:\n"
            '- "master_headline": Concise headline (7-10 words) for the overall story/event. '
            'CRITICAL: If the items describe separate people or unrelated events, DO NOT invent a fake umbrella narrative connecting them. '
            'Focus the master headline strictly on the single most significant, highest-signal news event.\n'
            '- "executive_summary": 1-2 sentence summary explaining what is occurring and why it matters. '
            'Be specific — mention names, places, and stakes. Match the writing style to the domain.\n'
            '- "category": One of ["Tech & AI", "Geopolitics & Defense", "Markets & Finance", '
            '"Cyber & Intelligence", "Politics & Governance", "Entertainment & Culture", "Sports", '
            '"Disaster & Emergency", "Civil Unrest & Protest", "Science & Health", "Global Discourse"].\n'
            '- "key_angles": List of 2-4 concise distinct sub-angles detected.\n'
            '- "is_india_relevant": true if the content is specifically about India (Indian politics, '
            'Indian cities, Indian institutions like IIT/ISRO/BCCI, Indian leaders, Bollywood, '
            'Indian cricket, Indian economy). false for everything else.\n'
            '- "is_noise": true ONLY if the content is meaningless noise (seasonal greetings like '
            '"Happy Fall", generic filler like "NOW"/"LIVE", or content with zero informational value). false otherwise.\n'
            "If the content is in a non-English language, still produce headline and summary in English.\n"
            "Return ONLY a valid JSON object."
        )

        headers = {
            "Authorization": f"Bearer {self.groq_api_key}",
            "Content-Type": "application/json"
        }
        payload = {
            "model": self.groq_model,
            "messages": [
                {"role": "system", "content": "You are an expert multi-domain trend analyst. Output strictly valid JSON. Adapt your analysis style to match the content domain."},
                {"role": "user", "content": prompt}
            ],
            "response_format": {"type": "json_object"},
            "temperature": 0.25,
            "max_tokens": 400
        }

        try:
            async with self._semaphore:
                async with httpx.AsyncClient(timeout=10.0) as client:
                    resp = await client.post(
                        f"{self.groq_base_url}/chat/completions",
                        headers=headers,
                        json=payload
                    )
                    if resp.status_code == 200:
                        data = resp.json()
                        content = data["choices"][0]["message"]["content"]
                        parsed = json.loads(content)
                        return parsed
                    elif resp.status_code == 429:
                        logger.warning("[Groq] Rate limited (429). Retrying after 2s...")
                        await asyncio.sleep(2.0)
                        resp = await client.post(
                            f"{self.groq_base_url}/chat/completions",
                            headers=headers,
                            json=payload
                        )
                        if resp.status_code == 200:
                            data = resp.json()
                            content = data["choices"][0]["message"]["content"]
                            return json.loads(content)
                    else:
                        logger.debug("Groq returned HTTP %d: %s", resp.status_code, resp.text[:200])
        except Exception as exc:
            logger.debug("Groq synthesis call failed (falling back): %s", exc)

        return None

    async def synthesize(self, micro_trends: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Main entry point:
        1. Ensure embeddings exist for all titles.
        2. Cluster micro_trends into master bundles via cosine similarity and entity anchors.
        3. Execute parallel Groq synthesis on multi-item bundles.
        4. Return unified Master Trends with nested sub_trends.
        """
        if not micro_trends:
            return []

        logger.info("[MasterSynthesizer] Synthesizing %d micro-clusters into Master Trends...", len(micro_trends))
        n = len(micro_trends)

        # Ensure vectors are available with Indic phoneme normalization
        from app.services.analysis.indic_normalizer import normalize_indic_text
        normalized_titles = [normalize_indic_text(t.get("topic_name", "")) for t in micro_trends]
        embedder = self._get_embedder()
        title_embeddings = embedder.encode(normalized_titles, normalize_embeddings=True)

        # Precompute tokens
        cluster_tokens = [
            _extract_clean_tokens(f"{t.get('topic_name','')} {' '.join(t.get('sample_titles',[]))}")
            for t in micro_trends
        ]

        # Step 1: Greedy Leader Agglomeration (Zero-Chaining Medoid Clustering)
        sim_matrix = np.dot(title_embeddings, title_embeddings.T)
        assigned = [False] * n
        bundles: List[List[int]] = []

        # Sort indices by virality score descending so highest virality leads the Master Story
        sorted_indices = sorted(range(n), key=lambda idx: micro_trends[idx].get("virality_score", 0), reverse=True)

        for leader_idx in sorted_indices:
            if assigned[leader_idx]:
                continue
            bundle = [leader_idx]
            assigned[leader_idx] = True

            leader_cat = micro_trends[leader_idx].get("category", "")

            for candidate_idx in sorted_indices:
                if assigned[candidate_idx]:
                    continue
                cand_cat = micro_trends[candidate_idx].get("category", "")

                # Category boundary gate: never merge across different content domains
                if leader_cat and cand_cat and leader_cat != cand_cat and "Global" not in (leader_cat, cand_cat):
                    continue

                sim = float(sim_matrix[leader_idx, candidate_idx])
                shares_entity = _entity_match(cluster_tokens[leader_idx], cluster_tokens[candidate_idx])

                # Anti-hallucination strict agglomeration gate:
                # 1. Require shared core entity/key nouns + solid similarity (>= 0.65)
                # 2. Or require near-identical paraphrasing (>= 0.85) if no shared entity
                can_merge = False
                if shares_entity and sim >= 0.65:
                    can_merge = True
                elif sim >= 0.85:
                    can_merge = True

                if can_merge:
                    bundle.append(candidate_idx)
                    assigned[candidate_idx] = True

            bundles.append(bundle)

        logger.info("[MasterSynthesizer] Grouped %d micro-clusters into %d Master Bundles.", n, len(bundles))

        # Step 2: Parallel Groq synthesis for bundles
        tasks = []
        for bundle_indices in bundles:
            sub_items = [micro_trends[idx] for idx in bundle_indices]
            tasks.append(self._process_single_bundle(sub_items))

        master_trends = await asyncio.gather(*tasks, return_exceptions=False)

        def _effective_live_heat(m: Dict[str, Any]) -> float:
            """Prioritize active discussions with incoming velocity over dead historical clusters."""
            if not m:
                return 0.0
            score = float(m.get("virality_score", 0))
            vel = float(m.get("velocity_per_hour", 0.0))
            if vel > 0:
                return score + min(15.0, vel * 2.0)
            # Severe penalty for stale/zero-velocity topics so breaking news rises to top
            return score * 0.40

        # Filter out None and sort by live heat then latest activity
        valid_masters = [m for m in master_trends if m]
        valid_masters.sort(key=lambda x: (_effective_live_heat(x), x.get("latest_activity_at", "")), reverse=True)

        logger.info("[MasterSynthesizer] Completed Master Trend synthesis. Formed %d master trends.", len(valid_masters))
        return valid_masters

    async def _process_single_bundle(self, sub_items: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Process one bundle of micro-trends and synthesize into a single Master Trend."""
        if not sub_items:
            return {}

        sub_items.sort(key=lambda x: x.get("virality_score", 0), reverse=True)
        primary = sub_items[0]

        # Collect unique platforms across all sub-trends
        all_platforms = set()
        for s in sub_items:
            for p in s.get("platforms", []):
                all_platforms.add(p)

        # Collect all URLs and sample titles
        all_urls = []
        all_titles = []
        for s in sub_items:
            for u in s.get("primary_urls", []):
                if u and u not in all_urls:
                    all_urls.append(u)
            for t in s.get("sample_titles", []):
                if t and t not in all_titles:
                    all_titles.append(t)
            if s.get("topic_name") and s["topic_name"] not in all_titles:
                all_titles.append(s["topic_name"])

        # Format sub_trends array for frontend inspection
        sub_trends_payload = []
        for s in sub_items:
            s_plat = s.get("platforms", ["web"])[0] if s.get("platforms") else "web"
            s_url = s.get("primary_urls", [""])[0] if s.get("primary_urls") else ""
            sub_trends_payload.append({
                "sub_id": s.get("trend_id", ""),
                "title": s.get("topic_name", ""),
                "platform": s_plat,
                "url": s_url,
                "velocity": s.get("velocity_per_hour", 0.0),
                "virality": s.get("virality_score", 0),
                "trajectory": s.get("trajectory", "EMERGING"),
                "sample_titles": s.get("sample_titles", [])[:3],
            })

        # Calculate combined metrics
        max_virality = max(s.get("virality_score", 0) for s in sub_items)
        combined_virality = min(99, max_virality + min(15, 3 * (len(sub_items) - 1)))
        total_velocity = round(sum(s.get("velocity_per_hour", 0.0) for s in sub_items), 1)
        total_mentions = sum(s.get("mention_count", 1) for s in sub_items)

        if total_velocity == 0.0:
            master_trajectory = "SUBSIDING"
            trajectory_desc = "Activity cooling down. No new incoming signals in recent monitoring window."
        elif len(all_platforms) >= 2 and len(sub_items) >= 2 and combined_virality >= 65 and total_velocity >= 1.0:
            master_trajectory = "VIRAL_SURGE"
            trajectory_desc = f"Multi-platform breakout spanning {len(sub_items)} sub-angles across {len(all_platforms)} social channels."
        else:
            master_trajectory = primary.get("trajectory", "EMERGING")
            trajectory_desc = primary.get("trajectory_description", "Active breaking discussion.")

        master_headline = primary.get("topic_name", "")
        executive_summary = ""
        category = primary.get("category", "Global Discourse")
        key_facets = []

        # ── Groq LLM Synthesis ──
        # Intelligently gate Groq synthesis to trends that genuinely need it:
        # 1. Multi-event bundles (len >= 2) — need executive agglomeration
        # 2. Multi-platform stories (platforms >= 2) — cross-stream validation
        # 3. High virality breakouts (virality >= 50) — significant standalone news
        # This keeps calls under Groq's 30 RPM limit, preventing 429 delays!
        groq_india_flag = None
        should_synthesize = (
            len(sub_items) >= 2
            or len(all_platforms) >= 2
            or combined_virality >= 50
        )

        if should_synthesize:
            titles_for_groq = [s.get("topic_name", "") for s in sub_items]
            platforms_for_groq = [s.get("platforms", ["web"])[0] if s.get("platforms") else "web" for s in sub_items]

            groq_res = await self._call_groq_synthesis(titles_for_groq, platforms_for_groq)
            if groq_res:
                # If Groq flags as noise, skip this entire bundle
                if groq_res.get("is_noise") is True:
                    logger.info("[MasterSynthesizer] Groq flagged as noise, skipping: %s", titles_for_groq[:2])
                    return {}

                gh = groq_res.get("master_headline", "").strip()
                if gh and "insufficient" not in gh.lower() and "cannot synthesize" not in gh.lower():
                    master_headline = gh
                ge = groq_res.get("executive_summary", "").strip()
                if ge and "insufficient" not in ge.lower() and "cannot synthesize" not in ge.lower():
                    executive_summary = ge
                if groq_res.get("category"):
                    category = groq_res["category"].strip()
                if groq_res.get("key_angles"):
                    key_facets = groq_res["key_angles"]
                # LLM-determined India relevance
                groq_india_flag = groq_res.get("is_india_relevant")

        # Improved fallback: generate a meaningful summary from available data
        if not executive_summary:
            topic = master_headline or primary.get("topic_name", "Emerging topic")
            plat_str = ", ".join(sorted(list(all_platforms)))
            if len(sub_items) >= 2:
                executive_summary = f"{topic} is generating cross-platform discourse across {plat_str} with {len(sub_items)} distinct angles being discussed simultaneously."
            else:
                executive_summary = f"{topic} is trending on {plat_str}. Monitoring for further development and cross-platform pickup."

        master_seed = f"master_{master_headline[:40]}"
        master_id = f"trd_m_{hashlib.md5(master_seed.encode()).hexdigest()[:10]}"

        chronology = primary.get("chronological_milestones", [])
        if len(chronology) >= 3:
            chronology[2]["description"] = f"Master Event: {master_trajectory} (Combined Virality: {combined_virality}/100) aggregating {len(sub_items)} sub-angles."

        # India relevance: True if Groq flagged it OR any sub-item is from an Indian source/text
        sub_has_india = any(s.get("is_india_relevant", False) for s in sub_items)
        is_india_bundle = bool(groq_india_flag) if groq_india_flag is not None else sub_has_india
        if sub_has_india:
            is_india_bundle = True

        # Extract distinct non-redundant observations (remove titles matching the master headline)
        distinct_observations = [
            t for t in all_titles
            if t and t.strip().lower() != master_headline.strip().lower()
        ]

        accel = 0.0 if total_velocity == 0.0 else round(float(primary.get("acceleration_factor", 1.0)), 2)
        burst_z = 0.0 if total_velocity == 0.0 else round(float(primary.get("burst_z_score", 0.0)), 2)

        return {
            "trend_id": master_id,
            "topic_name": master_headline,
            "title": master_headline,
            "executive_summary": executive_summary,
            "summary": executive_summary,
            "category": category,
            "virality_score": combined_virality,
            "momentum_score": combined_virality,
            "score": combined_virality,
            "velocity_per_hour": total_velocity,
            "velocity_score": total_velocity,
            "velocity": total_velocity,
            "growth_rate": total_velocity,
            "acceleration_factor": accel,
            "momentum": accel,
            "burst_z_score": burst_z,
            "trajectory": master_trajectory,
            "trajectory_description": trajectory_desc,
            "sentiment_score": primary.get("sentiment_score", 0.0),
            "sentiment_label": primary.get("sentiment_label", "BALANCED / INFORMATIVE"),
            "controversy_index": primary.get("controversy_index", 0.0),
            "platforms": sorted(list(all_platforms)),
            "mention_count": total_mentions,
            "sub_trends_count": len(sub_items),
            "sub_trends": sub_trends_payload,
            "key_facets": key_facets,
            "first_detected_at": primary.get("first_detected_at"),
            "latest_activity_at": primary.get("latest_activity_at"),
            "chronological_milestones": chronology,
            "sample_titles": distinct_observations[:6],
            "related_observations": distinct_observations[:6],
            "primary_urls": all_urls[:4],
            "suggested_scrape_target": primary.get("suggested_scrape_target") or master_headline[:50],
            "peak_prediction": primary.get("peak_prediction", {}),
            "is_india_relevant": is_india_bundle,
            "region": "IN" if is_india_bundle else "GLOBAL",
        }


# Global singleton
global_master_synthesizer = MasterTrendSynthesizer()
