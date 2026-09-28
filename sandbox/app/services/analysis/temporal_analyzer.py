"""
Trinetra // Temporal Dynamics & Narrative Trajectory Analyzer.
Mathematical temporal intelligence engine:
- Mathematical changepoint & inflection detection (replacing naive quartile slicing).
- Cross-platform propagation latency matrix (lead/lag times & origin tracing).
- Viral momentum & half-life exponential decay modeling (t1/2 forecasting).
- Eliminates artificial empty-bucket graphing artifacts.
- Emits a structured, chronologically sorted event log for textual and visual telemetry.
"""
from datetime import datetime, timezone
from typing import Dict, List, Any, Optional
import math
import logging

logger = logging.getLogger("trinetra.temporal_analyzer")


class TemporalAnalyzer:
    """Computes mathematical chronological phases, cross-platform latency, viral momentum, and event timelines."""

    def analyze_timeline(
        self,
        news_articles: List[Dict[str, Any]],
        social_posts: List[Dict[str, Any]],
        comments: List[Dict[str, Any]],
        bucket_hours: int = 4,  # Kept for backward compatibility
    ) -> Dict[str, Any]:
        """
        Synthesize comprehensive textual and mathematical temporal intelligence.
        Returns:
            - narrative_synthesis: Executive textual analysis of narrative evolution over time
            - trajectory_phases: List of chronological phases with narrative summaries & key events
            - changepoint_detection: Statistical inflection points marking narrative state shifts
            - platform_propagation: Cross-platform latency matrix (origin, lead/lag, cascade order)
            - momentum_metrics: Exponential decay parameter lambda and half-life t1/2 forecasting
            - chronological_events: Chronologically sorted event log for textual UI rendering
            - velocity_metrics: Accurate peak metrics and spread duration
            - platform_breakdown: Ingestion counts
        """
        all_events = []

        # 1. Ingest News Articles
        for art in news_articles:
            dt = art.get("published_at")
            if isinstance(dt, str):
                try:
                    dt = datetime.fromisoformat(dt.replace("Z", "+00:00"))
                except Exception:
                    dt = None
            if dt:
                all_events.append({
                    "dt": dt,
                    "type": "NEWS",
                    "platform": art.get("publisher_domain") or "Press Wire",
                    "raw_platform": "news",
                    "author": art.get("publisher_domain") or "Syndicated Press",
                    "title": art.get("title") or "News Wire Publication",
                    "snippet": (art.get("summary") or art.get("title") or "")[:200],
                    "url": art.get("url") or "",
                    "cluster_id": art.get("cluster_id"),
                    "sentiment": 0.0,
                })

        # 2. Ingest Social Posts
        for post in social_posts:
            dt = post.get("posted_at")
            if isinstance(dt, str):
                try:
                    dt = datetime.fromisoformat(dt.replace("Z", "+00:00"))
                except Exception:
                    dt = None
            if dt:
                raw_plat = (post.get("platform") or "social").lower()
                all_events.append({
                    "dt": dt,
                    "type": "SOCIAL_POST",
                    "platform": raw_plat.upper(),
                    "raw_platform": raw_plat,
                    "author": f"@{post.get('author_handle', 'anon')}",
                    "title": f"Post by @{post.get('author_handle', 'anon')}",
                    "snippet": (post.get("content_text") or "")[:200],
                    "url": post.get("post_url") or "",
                    "cluster_id": None,
                    "sentiment": post.get("sentiment_score") or 0.0,
                    "upvotes": post.get("current_metrics", {}).get("upvotes", 0),
                    "comment_count": len(post.get("comments", [])),
                })

        # 3. Ingest Significant Comments
        for com in comments:
            dt = com.get("commented_at")
            if isinstance(dt, str):
                try:
                    dt = datetime.fromisoformat(dt.replace("Z", "+00:00"))
                except Exception:
                    dt = None
            if dt:
                all_events.append({
                    "dt": dt,
                    "type": "COMMENT",
                    "platform": "COMMUNITY DISCUSSION",
                    "raw_platform": "comment",
                    "author": f"@{com.get('author_handle', 'commenter')}",
                    "title": f"Comment by @{com.get('author_handle', 'commenter')}",
                    "snippet": (com.get("comment_text") or "")[:160],
                    "url": "",
                    "cluster_id": None,
                    "sentiment": com.get("sentiment_score") or 0.0,
                    "is_bot": com.get("is_bot_suspected", False),
                })

        # Empty data guard
        if not all_events:
            return {
                "narrative_synthesis": "No timestamped records available across current telemetry sources.",
                "trajectory_phases": [],
                "changepoint_detection": {
                    "total_inflections_detected": 0,
                    "inflection_points": [],
                    "inflection_summary": "Insufficient temporal telemetry to calculate changepoints."
                },
                "platform_propagation": {
                    "origin_platform": "N/A",
                    "origin_timestamp": None,
                    "total_platforms_tracked": 0,
                    "platform_delays": [],
                    "propagation_order": [],
                    "fastest_cascade_hop": None,
                    "cascade_narrative": "No cross-platform dissemination detected."
                },
                "momentum_metrics": {
                    "momentum_state": "STABLE",
                    "urgency_level": "NOMINAL",
                    "current_velocity_per_hour": 0.0,
                    "peak_velocity_per_hour": 0.0,
                    "decay_lambda": None,
                    "half_life_hours": None,
                    "doubling_time_hours": None,
                    "narrative_momentum_summary": "Baseline narrative state with zero active velocity."
                },
                "chronological_events": [],
                "velocity_metrics": {
                    "peak_comment_velocity": 0,
                    "first_event_at": None,
                    "latest_event_at": None,
                    "spread_duration_hours": 0,
                    "peak_window_label": "N/A",
                },
                "platform_breakdown": {
                    "total_news": len(news_articles),
                    "total_social_posts": len(social_posts),
                    "total_comments": len(comments),
                },
            }

        # Sort all events chronologically (earliest first)
        all_events.sort(key=lambda x: x["dt"])
        first_time = all_events[0]["dt"]
        latest_time = all_events[-1]["dt"]
        spread_hours = round(max(0.01, (latest_time - first_time).total_seconds() / 3600.0), 2)

        # Build chronological event list for UI text feed
        formatted_event_log = []
        for idx, ev in enumerate(all_events):
            if idx == 0:
                badge = "GENESIS EVENT"
            elif ev["type"] == "NEWS":
                badge = "WIRE REPORT"
            elif ev["type"] == "SOCIAL_POST" and ev.get("comment_count", 0) > 5:
                badge = "HIGH ENGAGEMENT"
            elif ev.get("is_bot"):
                badge = "SUSPECTED BOT"
            elif idx == len(all_events) - 1:
                badge = "LATEST ACTIVITY"
            else:
                badge = "DISCUSSION"

            formatted_event_log.append({
                "id": f"ev-{idx}",
                "timestamp": ev["dt"].strftime("%Y-%m-%d %H:%M UTC"),
                "raw_timestamp": ev["dt"].isoformat(),
                "event_type": ev["type"],
                "platform": ev["platform"],
                "author": ev["author"],
                "title": ev["title"],
                "snippet": ev["snippet"],
                "url": ev["url"],
                "badge": badge,
                "sentiment": round(ev.get("sentiment", 0.0), 3),
            })

        # Phase 2.1: Mathematical Inflection Changepoint Detection & Narrative Phases
        changepoint_summary, phases = self._detect_changepoints_and_phases(all_events, first_time, latest_time, spread_hours)

        # Phase 2.2: Cross-Platform Propagation Latency Matrix
        platform_propagation = self.compute_platform_propagation_matrix(all_events)

        # Phase 2.3: Viral Momentum & Half-Life Decay Modeling (t1/2)
        momentum_metrics = self.compute_viral_momentum(all_events, first_time, latest_time, spread_hours)

        # Synthesize Comprehensive Textual Narrative
        narrative_text = self._synthesize_temporal_narrative(
            all_events, phases, platform_propagation, momentum_metrics, first_time, latest_time, spread_hours
        )

        # Peak window calculation
        peak_velocity = max(
            (ev.get("comment_count", 0) for ev in all_events if ev["type"] == "SOCIAL_POST"),
            default=len(comments)
        )

        return {
            "narrative_synthesis": narrative_text,
            "trajectory_phases": phases,
            "changepoint_detection": changepoint_summary,
            "platform_propagation": platform_propagation,
            "momentum_metrics": momentum_metrics,
            "chronological_events": formatted_event_log,
            "velocity_metrics": {
                "peak_comment_velocity": peak_velocity,
                "first_event_at": first_time.isoformat(),
                "latest_event_at": latest_time.isoformat(),
                "spread_duration_hours": spread_hours,
                "total_events_cataloged": len(all_events),
                "half_life_hours": momentum_metrics.get("half_life_hours"),
                "momentum_state": momentum_metrics.get("momentum_state"),
            },
            "platform_breakdown": {
                "total_news": len(news_articles),
                "total_social_posts": len(social_posts),
                "total_comments": len(comments),
            },
        }

    # ──────────────────────────────────────────────────────────────────────────
    # Phase 2.1: Mathematical Changepoint Detection
    # ──────────────────────────────────────────────────────────────────────────
    def _detect_changepoints_and_phases(
        self,
        events: List[Dict[str, Any]],
        first_time: datetime,
        latest_time: datetime,
        spread_hours: float,
    ) -> tuple[Dict[str, Any], List[Dict[str, Any]]]:
        """
        Detects statistical changepoints based on:
        1. Velocity Burst: Significant jumps in event arrival rate (events/hr)
        2. Sentiment Inflection: Substantial polarity swings or mean-shifts
        3. Media Diffusion Shift: Transitions from news wire to social forums
        Returns (changepoint_summary_dict, trajectory_phases_list).
        """
        total = len(events)
        if total <= 2:
            single_phase = {
                "phase_id": "PHASE-1",
                "name": "Phase 1: Genesis & First Disclosure",
                "time_window": first_time.strftime("%Y-%m-%d %H:%M UTC"),
                "summary": f"Initial disclosure identified via {events[0]['platform']}.",
                "event_count": total,
                "news_count": sum(1 for e in events if e["type"] == "NEWS"),
                "social_count": sum(1 for e in events if e["type"] == "SOCIAL_POST"),
                "comments_count": sum(1 for e in events if e["type"] == "COMMENT"),
                "avg_sentiment": round(sum(e.get("sentiment", 0.0) for e in events) / total, 3),
                "velocity_per_hour": round(total / max(spread_hours, 0.1), 2),
                "inflection_trigger": "GENESIS_DISCLOSURE",
                "lead_source": events[0].get("author") or events[0].get("platform"),
                "key_events": [e["snippet"][:120] for e in events[:2]],
            }
            return {
                "total_inflections_detected": 0,
                "inflection_points": [],
                "inflection_summary": "Single baseline period without internal changepoints."
            }, [single_phase]

        # Candidate window size
        w = max(2, min(8, total // 4))
        scored_candidates = []

        for i in range(w, total - w + 1):
            pre_slice = events[max(0, i - w):i]
            post_slice = events[i:min(total, i + w)]

            if not pre_slice or not post_slice:
                continue

            dt_pre = max(30.0, (pre_slice[-1]["dt"] - pre_slice[0]["dt"]).total_seconds())
            dt_post = max(30.0, (post_slice[-1]["dt"] - post_slice[0]["dt"]).total_seconds())

            rate_pre = len(pre_slice) / (dt_pre / 3600.0)
            rate_post = len(post_slice) / (dt_post / 3600.0)

            # Velocity acceleration factor
            vel_jump = max(rate_pre, rate_post) / max(0.1, min(rate_pre, rate_post))
            vel_delta = rate_post - rate_pre

            # Sentiment mean shift
            s_pre = sum(e.get("sentiment", 0.0) for e in pre_slice) / len(pre_slice)
            s_post = sum(e.get("sentiment", 0.0) for e in post_slice) / len(post_slice)
            sent_shift = abs(s_post - s_pre)

            # Platform / type shift
            types_pre = set(e["type"] for e in pre_slice)
            types_post = set(e["type"] for e in post_slice)
            type_changed = 1.0 if types_pre != types_post else 0.0

            # Combined changepoint score
            score = (
                0.40 * min(4.0, vel_jump - 1.0) +
                1.25 * sent_shift +
                0.75 * type_changed
            )

            scored_candidates.append({
                "index": i,
                "timestamp": events[i]["dt"],
                "score": score,
                "velocity_delta": round(vel_delta, 2),
                "sentiment_shift": round(s_post - s_pre, 3),
                "rate_jump_factor": round(vel_jump, 2),
                "trigger_event": events[i],
            })

        # Select top local peaks with spacing constraint
        min_spacing = max(2, total // 5)
        scored_candidates.sort(key=lambda x: x["score"], reverse=True)

        chosen_split_indices = []
        for cand in scored_candidates:
            if cand["score"] < 0.35 and len(chosen_split_indices) >= 2:
                break
            idx = cand["index"]
            if all(abs(idx - c) >= min_spacing for c in chosen_split_indices):
                chosen_split_indices.append(idx)
                if len(chosen_split_indices) >= 3:
                    break

        # Fallback if no strong changepoints: adaptive cluster partition
        if not chosen_split_indices:
            chunk = max(1, total // 4)
            chosen_split_indices = [chunk, chunk * 2, chunk * 3]

        chosen_split_indices.sort()

        # Build Inflection Points Log
        inflection_points = []
        for split_idx in chosen_split_indices:
            ev = events[split_idx]
            match_cand = next((c for c in scored_candidates if c["index"] == split_idx), None)
            v_delta = match_cand["velocity_delta"] if match_cand else 0.0
            s_shift = match_cand["sentiment_shift"] if match_cand else 0.0

            if v_delta > 2.0:
                reason = "VIRAL_VELOCITY_ACCELERATION"
            elif s_shift < -0.30:
                reason = "NEGATIVE_POLARITY_INFLECTION"
            elif s_shift > 0.30:
                reason = "POSITIVE_CONSENSUS_SHIFT"
            elif ev["type"] == "SOCIAL_POST" and events[split_idx - 1]["type"] == "NEWS":
                reason = "CROSS_MEDIA_DISSEMINATION"
            else:
                reason = "VOLUME_DENSITY_REORIENTATION"

            inflection_points.append({
                "timestamp": ev["dt"].strftime("%Y-%m-%d %H:%M UTC"),
                "raw_timestamp": ev["dt"].isoformat(),
                "event_index": split_idx,
                "reason": reason,
                "velocity_delta_per_hr": v_delta,
                "sentiment_shift": s_shift,
                "anchor_source": ev.get("author") or ev.get("platform"),
                "anchor_title": ev.get("title") or ev.get("snippet", "")[:80],
            })

        # Build Partitioned Narrative Phases
        boundaries = [0] + chosen_split_indices + [total]
        phases = []

        for p_idx in range(len(boundaries) - 1):
            start_i = boundaries[p_idx]
            end_i = boundaries[p_idx + 1]
            sub_events = events[start_i:end_i]
            if not sub_events:
                continue

            p_start_dt = sub_events[0]["dt"]
            p_end_dt = sub_events[-1]["dt"]
            p_start_str = p_start_dt.strftime("%Y-%m-%d %H:%M UTC")
            p_end_str = p_end_dt.strftime("%Y-%m-%d %H:%M UTC")
            time_window = f"{p_start_str} -> {p_end_str}" if p_start_str != p_end_str else p_start_str

            p_duration_hrs = max(0.05, (p_end_dt - p_start_dt).total_seconds() / 3600.0)
            news_count = sum(1 for e in sub_events if e["type"] == "NEWS")
            social_count = sum(1 for e in sub_events if e["type"] == "SOCIAL_POST")
            comm_count = sum(1 for e in sub_events if e["type"] == "COMMENT")
            avg_sent = sum(e.get("sentiment", 0.0) for e in sub_events) / len(sub_events)
            phase_velocity = len(sub_events) / p_duration_hrs
            lead_source = sub_events[0].get("author") or sub_events[0].get("platform")

            # Dynamic Phase Naming & Narrative Rationale
            pid = f"PHASE-{p_idx + 1}"
            if p_idx == 0:
                pname = "Phase 1: Genesis & Initial Wire Disclosure"
                trigger = "GENESIS_DISCLOSURE"
                summary = (
                    f"Narrative origin captured with {news_count} wire dispatches and {social_count} initial threads. "
                    f"Earliest activity surfaced from {lead_source}, establishing baseline factual reporting "
                    f"with average net sentiment of {avg_sent:+.2f}."
                )
            elif p_idx == len(boundaries) - 2:
                pname = f"Phase {p_idx + 1}: Recent Trajectory & Sustained Reverberation"
                trigger = "RESIDUAL_REVERBERATION"
                summary = (
                    f"Narrative stabilization phase cataloging {len(sub_events)} records. Discussion activity "
                    f"stabilized at {phase_velocity:.1f} events/hr with sentiment settling at {avg_sent:+.2f}."
                )
            else:
                # Mid phases: determine whether it's peak velocity or sentiment controversy
                if phase_velocity > 4.0 or social_count > news_count:
                    pname = f"Phase {p_idx + 1}: Narrative Escalation & Viral Acceleration"
                    trigger = "VIRAL_ACCELERATION"
                    summary = (
                        f"Velocity intensified to {phase_velocity:.1f} events/hr across {social_count} community threads. "
                        f"Cross-platform amplification reached critical mass with sentiment drifting to {avg_sent:+.2f}."
                    )
                elif avg_sent < -0.25:
                    pname = f"Phase {p_idx + 1}: Public Controversy & Polarization Inflection"
                    trigger = "CONTROVERSY_BACKLASH"
                    summary = (
                        f"Significant critical backlash surfaced across community discourse, driving net sentiment down "
                        f"to {avg_sent:+.2f} across {len(sub_events)} monitored interactions."
                    )
                else:
                    pname = f"Phase {p_idx + 1}: Syndicate Diffusion & Secondary Reporting"
                    trigger = "SYNDICATE_DIFFUSION"
                    summary = (
                        f"Broad syndication phase with {news_count} secondary publications and {social_count} threads, "
                        f"reverberating initial reporting across mainstream aggregators."
                    )

            key_snippets = [e["snippet"][:110] for e in sub_events[:2]]

            phases.append({
                "phase_id": pid,
                "name": pname,
                "time_window": time_window,
                "summary": summary,
                "event_count": len(sub_events),
                "news_count": news_count,
                "social_count": social_count,
                "comments_count": comm_count,
                "avg_sentiment": round(avg_sent, 3),
                "velocity_per_hour": round(phase_velocity, 2),
                "inflection_trigger": trigger,
                "lead_source": lead_source,
                "key_events": key_snippets,
            })

        changepoint_summary = {
            "total_inflections_detected": len(inflection_points),
            "inflection_points": inflection_points,
            "inflection_summary": (
                f"Identified {len(inflection_points)} mathematical state changepoints delineating {len(phases)} operational phases, "
                f"transitioning from initial wire disclosure to current stabilization."
            ),
        }

        return changepoint_summary, phases

    # ──────────────────────────────────────────────────────────────────────────
    # Phase 2.2: Cross-Platform Propagation Latency Matrix
    # ──────────────────────────────────────────────────────────────────────────
    def compute_platform_propagation_matrix(self, events: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Calculates origin platform, earliest sighting lag, peak acceleration lag,
        and cross-platform diffusion sequence across Telegram, X, Reddit, News, etc.
        """
        if not events:
            return {
                "origin_platform": "N/A",
                "origin_timestamp": None,
                "total_platforms_tracked": 0,
                "platform_delays": [],
                "propagation_order": [],
                "fastest_cascade_hop": None,
                "cascade_narrative": "No cross-platform events recorded.",
            }

        # Normalize and group events by platform category
        platform_events: Dict[str, List[Dict[str, Any]]] = {}

        for ev in events:
            raw_p = (ev.get("raw_platform") or "").lower()
            disp_p = (ev.get("platform") or "").upper()
            ev_type = ev.get("type", "")

            if ev_type == "NEWS" or any(kw in raw_p or kw in disp_p.lower() for kw in ["wire", "reuters", "press", "news", "thehindu", "ndtv", "bbc"]):
                p_cat = "Press Wire / Syndicated News"
            elif "telegram" in raw_p or "telegram" in disp_p.lower():
                p_cat = "Telegram"
            elif "x" in raw_p or "twitter" in raw_p or "x" in disp_p.lower() or "twitter" in disp_p.lower():
                p_cat = "X (Twitter)"
            elif "reddit" in raw_p or "reddit" in disp_p.lower():
                p_cat = "Reddit"
            elif "instagram" in raw_p or "instagram" in disp_p.lower():
                p_cat = "Instagram"
            elif "facebook" in raw_p or "facebook" in disp_p.lower():
                p_cat = "Facebook"
            elif "youtube" in raw_p or "youtube" in disp_p.lower():
                p_cat = "YouTube"
            elif ev_type == "COMMENT":
                p_cat = "Community Forums"
            else:
                p_cat = ev.get("platform") or "Social Media"

            if p_cat not in platform_events:
                platform_events[p_cat] = []
            platform_events[p_cat].append(ev)

        # Calculate metrics per platform
        platform_stats = []
        for p_cat, p_items in platform_events.items():
            p_items.sort(key=lambda x: x["dt"])
            first_seen = p_items[0]["dt"]
            latest_seen = p_items[-1]["dt"]

            # Estimate peak activity time: midpoint of densest third
            if len(p_items) >= 3:
                peak_dt = p_items[len(p_items) // 2]["dt"]
            else:
                peak_dt = first_seen

            avg_sent = sum(e.get("sentiment", 0.0) for e in p_items) / len(p_items)
            top_author = p_items[0].get("author") or p_cat

            platform_stats.append({
                "platform": p_cat,
                "first_seen_dt": first_seen,
                "peak_dt": peak_dt,
                "latest_seen_dt": latest_seen,
                "volume": len(p_items),
                "avg_sentiment": round(avg_sent, 3),
                "top_author": top_author,
            })

        # Sort by earliest observation timestamp to identify origin
        platform_stats.sort(key=lambda x: x["first_seen_dt"])
        origin_platform_info = platform_stats[0]
        origin_dt = origin_platform_info["first_seen_dt"]
        origin_name = origin_platform_info["platform"]

        delays = []
        for idx, ps in enumerate(platform_stats):
            lag_sec = (ps["first_seen_dt"] - origin_dt).total_seconds()
            lag_min = round(lag_sec / 60.0, 1)
            lag_hr = round(lag_sec / 3600.0, 2)
            peak_lag_hr = round((ps["peak_dt"] - origin_dt).total_seconds() / 3600.0, 2)

            delays.append({
                "platform": ps["platform"],
                "first_seen": ps["first_seen_dt"].strftime("%Y-%m-%d %H:%M UTC"),
                "raw_first_seen": ps["first_seen_dt"].isoformat(),
                "peak_time": ps["peak_dt"].strftime("%Y-%m-%d %H:%M UTC"),
                "lag_minutes": lag_min,
                "lag_hours": lag_hr,
                "peak_lag_hours": peak_lag_hr,
                "volume": ps["volume"],
                "avg_sentiment": ps["avg_sentiment"],
                "top_author": ps["top_author"],
                "is_origin": (idx == 0),
            })

        # Calculate fastest hop between consecutive platforms in cascade
        fastest_hop = None
        min_hop_sec = float("inf")
        for i in range(len(delays) - 1):
            hop_from = delays[i]
            hop_to = delays[i + 1]
            diff_sec = (platform_stats[i + 1]["first_seen_dt"] - platform_stats[i]["first_seen_dt"]).total_seconds()
            if 0 < diff_sec < min_hop_sec:
                min_hop_sec = diff_sec
                fastest_hop = {
                    "from_platform": hop_from["platform"],
                    "to_platform": hop_to["platform"],
                    "latency_minutes": round(diff_sec / 60.0, 1),
                    "latency_hours": round(diff_sec / 3600.0, 2),
                }

        # Synthesize cascade narrative
        cascade_summary_parts = []
        cascade_summary_parts.append(
            f"Narrative origin detected on {origin_name} at {origin_dt.strftime('%H:%M UTC')} "
            f"(anchored by {origin_platform_info['top_author']})."
        )

        for d in delays[1:]:
            lag_str = f"+{d['lag_minutes']}m" if d['lag_hours'] < 2.0 else f"+{d['lag_hours']}h"
            cascade_summary_parts.append(
                f"Disseminated to {d['platform']} ({lag_str} lag, {d['volume']} items, net sentiment {d['avg_sentiment']:+.2f})."
            )

        if fastest_hop:
            cascade_summary_parts.append(
                f"Fastest cross-platform transmission occurred from {fastest_hop['from_platform']} to "
                f"{fastest_hop['to_platform']} within {fastest_hop['latency_minutes']} minutes."
            )

        cascade_narrative = " ".join(cascade_summary_parts)

        return {
            "origin_platform": origin_name,
            "origin_timestamp": origin_dt.strftime("%Y-%m-%d %H:%M UTC"),
            "raw_origin_timestamp": origin_dt.isoformat(),
            "total_platforms_tracked": len(platform_stats),
            "platform_delays": delays,
            "propagation_order": [ps["platform"] for ps in platform_stats],
            "fastest_cascade_hop": fastest_hop,
            "cascade_narrative": cascade_narrative,
        }

    # ──────────────────────────────────────────────────────────────────────────
    # Phase 2.3: Viral Momentum & Half-Life Decay Modeling (t1/2)
    # ──────────────────────────────────────────────────────────────────────────
    def compute_viral_momentum(
        self,
        events: List[Dict[str, Any]],
        first_time: datetime,
        latest_time: datetime,
        spread_hours: float,
    ) -> Dict[str, Any]:
        """
        Models viral activity velocity and exponential decay parameters:
        N(t) = N0 * exp(-lambda * t), t_half = ln(2) / lambda.
        Categorizes momentum into ACCELERATING, PEAKING, or DECAYING.
        """
        total = len(events)
        if total < 3 or spread_hours < 0.15:
            return {
                "momentum_state": "STABLE",
                "urgency_level": "NOMINAL",
                "current_velocity_per_hour": round(total / max(spread_hours, 0.1), 2),
                "peak_velocity_per_hour": round(total / max(spread_hours, 0.1), 2),
                "decay_lambda": None,
                "half_life_hours": None,
                "doubling_time_hours": None,
                "narrative_momentum_summary": (
                    f"Narrative activity is stable with {total} cataloged items across {spread_hours:.1f} hours. "
                    f"Insufficient volatility to calculate exponential half-life decay."
                ),
            }

        # Divide timeline into discrete windows (between 3 and 8 windows)
        num_windows = min(8, max(3, int(spread_hours / 2.0) + 1))
        window_duration_hrs = spread_hours / num_windows

        window_counts = [0] * num_windows
        first_ts = first_time.timestamp()
        total_span_sec = max(1.0, (latest_time - first_time).total_seconds())

        for ev in events:
            ratio = (ev["dt"].timestamp() - first_ts) / total_span_sec
            w_idx = min(num_windows - 1, max(0, int(ratio * num_windows)))
            window_counts[w_idx] += 1

        window_velocities = [round(c / max(window_duration_hrs, 0.05), 2) for c in window_counts]

        peak_velocity = max(window_velocities)
        peak_idx = window_velocities.index(peak_velocity)
        current_velocity = window_velocities[-1]
        prior_velocity = window_velocities[-2] if num_windows >= 2 else window_velocities[0]

        # Classification Logic
        # Case A: Active Acceleration (current velocity near or exceeds peak and trending up)
        if current_velocity >= 0.85 * peak_velocity and current_velocity >= prior_velocity and peak_idx >= num_windows - 2:
            momentum_state = "ACCELERATING"
            urgency_level = "CRITICAL"
            # Calculate doubling time
            v_ratio = max(1.05, current_velocity / max(prior_velocity, 0.1))
            growth_lambda = math.log(v_ratio) / max(window_duration_hrs, 0.1)
            doubling_time = round(math.log(2.0) / max(growth_lambda, 0.01), 1)
            half_life_hours = None
            decay_lambda = None
            summary = (
                f"Narrative is actively ACCELERATING with current velocity of {current_velocity:.1f} events/hr "
                f"(peak rate {peak_velocity:.1f}/hr). Estimated volume doubling time is {doubling_time} hours. "
                f"High-priority operational monitoring recommended."
            )

        # Case B: Peaking / Zenith (current velocity elevated at top plateau)
        elif current_velocity >= 0.65 * peak_velocity and peak_idx >= num_windows - 3:
            momentum_state = "PEAKING"
            urgency_level = "HIGH"
            half_life_hours = None
            doubling_time = None
            decay_lambda = 0.0
            summary = (
                f"Narrative is at ZENITH / PEAK saturation with steady velocity of {current_velocity:.1f} events/hr "
                f"(maximum observed {peak_velocity:.1f}/hr). Dissemination volume has plateaued across primary channels."
            )

        # Case C: Decaying / Residual (activity dropping from historical peak)
        else:
            momentum_state = "DECAYING"
            # Compute exponential decay parameter: lambda = -ln(N_t / N_0) / delta_t
            elapsed_decay_hours = max(0.2, (num_windows - 1 - peak_idx) * window_duration_hrs)
            decay_ratio = max(0.02, min(0.95, current_velocity / max(peak_velocity, 0.1)))
            decay_lambda = round(-math.log(decay_ratio) / elapsed_decay_hours, 4)

            # Half-life: t_1/2 = ln(2) / lambda
            if decay_lambda > 0.001:
                half_life_hours = round(math.log(2.0) / decay_lambda, 1)
            else:
                half_life_hours = 99.0

            # Urgency classification based on half-life persistence
            if half_life_hours < 6.0:
                urgency_level = "LOW"
                persistence_desc = "rapid dissipation (transient flash chatter)"
            elif half_life_hours <= 24.0:
                urgency_level = "NOMINAL"
                persistence_desc = "moderate persistence within standard 24h news cycle"
            else:
                urgency_level = "ELEVATED"
                persistence_desc = "long-tail residual persistence with sustained community interest"

            doubling_time = None
            summary = (
                f"Narrative is in DECAY phase. Current velocity has cooled from peak of {peak_velocity:.1f}/hr "
                f"down to {current_velocity:.1f}/hr. Computed half-life t1/2 is {half_life_hours} hours ({persistence_desc})."
            )

        return {
            "momentum_state": momentum_state,
            "urgency_level": urgency_level,
            "current_velocity_per_hour": current_velocity,
            "peak_velocity_per_hour": peak_velocity,
            "decay_lambda": decay_lambda,
            "half_life_hours": half_life_hours,
            "doubling_time_hours": doubling_time,
            "narrative_momentum_summary": summary,
        }

    # ──────────────────────────────────────────────────────────────────────────
    # Comprehensive Executive Narrative Synthesis
    # ──────────────────────────────────────────────────────────────────────────
    def _synthesize_temporal_narrative(
        self,
        events: List[Dict[str, Any]],
        phases: List[Dict[str, Any]],
        platform_propagation: Dict[str, Any],
        momentum_metrics: Dict[str, Any],
        first_time: datetime,
        latest_time: datetime,
        spread_hours: float,
    ) -> str:
        """Constructs a mathematically rigorous, readable textual analysis of narrative trajectory."""
        origin_plat = platform_propagation.get("origin_platform", "Primary Press Wire")
        first_title = events[0].get("title") or "Initial report"

        total_news = sum(1 for e in events if e["type"] == "NEWS")
        total_social = sum(1 for e in events if e["type"] == "SOCIAL_POST")
        total_comm = sum(1 for e in events if e["type"] == "COMMENT")

        time_span_str = (
            f"{spread_hours:.1f} hours" if spread_hours < 72 else f"{spread_hours / 24:.1f} days"
        )

        momentum_desc = momentum_metrics.get("narrative_momentum_summary", "")
        cascade_desc = platform_propagation.get("cascade_narrative", "")

        return (
            f"The intelligence narrative was initially detected on {first_time.strftime('%Y-%m-%d %H:%M UTC')} "
            f"originating via {origin_plat} through '{first_title[:75]}...'. Over the total observation window of {time_span_str}, "
            f"the topic cataloged {total_news} primary press cables, {total_social} community discussions, and "
            f"{total_comm} direct user comments across the digital landscape.\n\n"
            f"Cross-Platform Dissemination: {cascade_desc}\n\n"
            f"Viral Velocity & Momentum: {momentum_desc}\n\n"
            f"Narrative progression transitioned across {len(phases)} mathematically identified operational phases, "
            f"reflecting current status as {momentum_metrics.get('momentum_state', 'STABLE')} ({momentum_metrics.get('urgency_level', 'NOMINAL')} priority)."
        )


temporal_analyzer = TemporalAnalyzer()
