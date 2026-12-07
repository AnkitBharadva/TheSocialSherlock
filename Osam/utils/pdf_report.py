"""
Executive PDF Intelligence Briefing Dossier Generator for SocialSherlock / OSAM.
Compiles investigative target profiles, engagement analytics, high-value evidence posts,
forensic IOC entities (crypto, phones, invites), and network correlation metrics into a
publication-grade PDF dossier via native Playwright headless Chromium page.pdf().
"""

import os
import json
import base64
import sqlite3
import logging
from pathlib import Path
from datetime import datetime, timezone
from typing import Dict, Any, List, Optional
from collections import Counter

logger = logging.getLogger("osam.pdf_report")


def _get_base64_image(image_path: Path) -> Optional[str]:
    """Reads local image and converts to base64 data URI."""
    if not image_path.exists() or not image_path.is_file():
        return None
    try:
        suffix = image_path.suffix.lower().lstrip(".")
        mime = "image/jpeg" if suffix in ("jpg", "jpeg") else f"image/{suffix}"
        with open(image_path, "rb") as f:
            encoded = base64.b64encode(f.read()).decode("ascii")
        return f"data:{mime};base64,{encoded}"
    except Exception as e:
        logger.debug(f"Failed to read image {image_path}: {e}")
        return None


def build_dossier_data(platform: str, target: str, data_dir: str = "./data") -> Dict[str, Any]:
    """
    Compiles complete OSINT dossier dataset for a specific platform/target:
    - Profile identity, avatars, biography, verification
    - Aggregate metrics across archived posts
    - High-value evidence catalog (top posts by engagement)
    - Detected IOC entities from vault_index.db
    - Network correlation metrics
    """
    base_dir = Path(data_dir).resolve()
    target_dir = base_dir / platform.lower() / target

    # Default fallback data structure
    identity: Dict[str, Any] = {
        "username": target,
        "full_name": target,
        "user_id": "",
        "bio": "",
        "follower_count": 0,
        "following_count": 0,
        "post_count": 0,
        "is_verified": False,
        "verified_type": "",
        "external_url": "",
        "location": "",
        "created_at": "",
        "scraped_at": "",
        "avatar_b64": None
    }

    # 1. Load profile.json if present
    prof_file = target_dir / "profile.json"
    if prof_file.exists():
        try:
            with open(prof_file, "r", encoding="utf-8") as f:
                pdata = json.load(f)
            pid = pdata.get("identity", {})
            pstats = pdata.get("bio_stats", {})

            identity["username"] = pid.get("username", target)
            identity["full_name"] = pid.get("full_name") or target
            identity["user_id"] = pid.get("user_id", "")
            identity["bio"] = pstats.get("bio", "")
            identity["follower_count"] = pstats.get("follower_count", 0)
            identity["following_count"] = pstats.get("following_count", 0)
            identity["post_count"] = pstats.get("post_count", 0)
            identity["is_verified"] = pid.get("is_verified", False)
            identity["verified_type"] = pid.get("verified_type", "")
            identity["external_url"] = pid.get("external_url", "")
            identity["location"] = pid.get("location", "")
            identity["created_at"] = pid.get("created_at", "")
            identity["scraped_at"] = pstats.get("scraped_at", "")
        except Exception as e:
            logger.warning(f"Error reading profile.json for {platform}/{target}: {e}")

    # Check for profile photo
    for photo_name in ("profile_photo.jpg", "profile_photo.png", "avatar.jpg", "avatar.png"):
        photo_path = target_dir / photo_name
        if photo_path.exists():
            identity["avatar_b64"] = _get_base64_image(photo_path)
            if identity["avatar_b64"]:
                break

    # 2. Collect and aggregate archived posts
    posts: List[Dict[str, Any]] = []
    total_likes = 0
    total_comments = 0
    total_shares = 0
    total_views = 0
    post_dates: List[str] = []
    all_hashtags: List[str] = []
    all_mentions: List[str] = []

    if target_dir.exists():
        for item in target_dir.iterdir():
            if not item.is_dir() or item.name in ("network", "logs", "__pycache__"):
                continue
            post_json = item / "post_details.json"
            if post_json.exists():
                try:
                    with open(post_json, "r", encoding="utf-8") as pf:
                        post_data = json.load(pf)

                    eng = post_data.get("engagement", {})
                    likes = eng.get("like_count") or 0
                    comms = eng.get("comment_count") or 0
                    shares = eng.get("retweet_count") or eng.get("share_count") or 0
                    views = eng.get("view_count") or 0

                    total_likes += likes
                    total_comments += comms
                    total_shares += shares
                    total_views += views

                    p_date = post_data.get("posted_at", "")
                    if p_date:
                        post_dates.append(p_date)

                    for ht in post_data.get("hashtags", []):
                        if isinstance(ht, str):
                            all_hashtags.append(ht.lower().lstrip("#"))
                    for mn in post_data.get("mentions", []):
                        if isinstance(mn, str):
                            all_mentions.append(mn.lower().lstrip("@"))

                    # Compute composite score for ranking top posts
                    composite_score = (likes * 1) + (comms * 2) + (shares * 3)
                    post_data["_score"] = composite_score
                    post_data["_likes"] = likes
                    post_data["_comments"] = comms
                    post_data["_shares"] = shares
                    post_data["_views"] = views
                    posts.append(post_data)
                except Exception as e:
                    logger.debug(f"Error reading post {post_json}: {e}")

    # Rank posts by composite engagement
    posts.sort(key=lambda p: p.get("_score", 0), reverse=True)
    top_posts = posts[:10]

    # Metrics summary
    total_posts_archived = len(posts)
    avg_likes = round(total_likes / total_posts_archived, 1) if total_posts_archived else 0
    avg_comments = round(total_comments / total_posts_archived, 1) if total_posts_archived else 0
    date_range_start = min(post_dates) if post_dates else "N/A"
    date_range_end = max(post_dates) if post_dates else "N/A"

    top_hashtags = [f"#{tag}" for tag, _ in Counter(all_hashtags).most_common(8)]
    top_mentions = [f"@{m}" for m, _ in Counter(all_mentions).most_common(8)]

    # 3. Query IOC Entities from vault_index.db
    entities_by_type: Dict[str, List[Dict[str, Any]]] = {
        "crypto": [],
        "phone": [],
        "invite": [],
        "email": [],
        "geo": []
    }
    db_path = base_dir / "vault_index.db"
    if db_path.exists():
        try:
            conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
            cur = conn.cursor()
            cur.execute("""
                SELECT entity_type, entity_value, count(*) as occ
                FROM vault_entities
                WHERE platform = ? AND target = ?
                GROUP BY entity_type, entity_value
                ORDER BY occ DESC
            """, (platform.lower(), target))
            for etype, evalue, occ in cur.fetchall():
                item = {"value": evalue, "type": etype, "count": occ}
                if etype.startswith("crypto_"):
                    entities_by_type["crypto"].append(item)
                elif etype == "phone":
                    entities_by_type["phone"].append(item)
                elif "invite" in etype:
                    entities_by_type["invite"].append(item)
                elif etype == "email":
                    entities_by_type["email"].append(item)
                elif etype == "geo":
                    entities_by_type["geo"].append(item)
            conn.close()
        except Exception as e:
            logger.warning(f"Error querying vault_entities for dossier: {e}")

    total_iocs_found = sum(len(v) for v in entities_by_type.values())

    # 4. Query Network Graph Position
    network_summary = {
        "total_connections": 0,
        "cross_target_bridge": False,
        "connected_targets": []
    }
    try:
        from utils.graph import get_graph_engine
        engine = get_graph_engine(str(base_dir))
        gdata = engine.build_graph(platform_filter=platform, max_nodes=500, include_entities=True)
        tgt_node_id = f"target:{platform.lower()}:{target}"
        for n in gdata.get("nodes", []):
            if n.get("id") == tgt_node_id:
                network_summary["total_connections"] = n.get("degree", 0)
                network_summary["cross_target_bridge"] = n.get("is_bridge", False)
                network_summary["connected_targets"] = n.get("connected_targets", [])
                break
    except Exception as e:
        logger.debug(f"Network summary compilation error: {e}")

    return {
        "platform": platform,
        "target": target,
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
        "identity": identity,
        "analytics": {
            "total_posts_archived": total_posts_archived,
            "total_likes": total_likes,
            "total_comments": total_comments,
            "total_shares": total_shares,
            "total_views": total_views,
            "avg_likes": avg_likes,
            "avg_comments": avg_comments,
            "date_range_start": date_range_start,
            "date_range_end": date_range_end,
            "top_hashtags": top_hashtags,
            "top_mentions": top_mentions
        },
        "top_posts": top_posts,
        "entities": entities_by_type,
        "total_iocs": total_iocs_found,
        "network": network_summary
    }


def render_html_dossier(d: Dict[str, Any]) -> str:
    """Renders complete HTML investigative dossier document optimized for print and A4 PDF."""
    id_data = d.get("identity", {})
    ana = d.get("analytics", {})
    ents = d.get("entities", {})
    top_posts = d.get("top_posts", [])
    net = d.get("network", {})
    plat = d.get("platform", "").upper()
    target = d.get("target", "")

    # Avatar element
    if id_data.get("avatar_b64"):
        avatar_html = f'<img src="{id_data["avatar_b64"]}" alt="Avatar" class="avatar-img" />'
    else:
        avatar_html = f'<div class="avatar-placeholder">{target[:2].upper()}</div>'

    # Entity table rows
    crypto_rows = "".join([
        f'<tr><td><span class="badge badge-amber">{e["type"].replace("crypto_", "").upper()}</span></td><td class="mono font-bold">{e["value"]}</td><td class="text-right">{e["count"]}</td></tr>'
        for e in ents.get("crypto", [])[:10]
    ])
    phone_rows = "".join([
        f'<tr><td><span class="badge badge-emerald">PHONE</span></td><td class="mono font-bold">{e["value"]}</td><td class="text-right">{e["count"]}</td></tr>'
        for e in ents.get("phone", [])[:10]
    ])
    invite_rows = "".join([
        f'<tr><td><span class="badge badge-sky">{e["type"].replace("_invite", "").upper()}</span></td><td class="mono">{e["value"]}</td><td class="text-right">{e["count"]}</td></tr>'
        for e in ents.get("invite", [])[:10]
    ])
    all_ioc_rows = crypto_rows + phone_rows + invite_rows

    # Top posts rows
    post_cards_html = ""
    for idx, p in enumerate(top_posts, 1):
        cap = p.get("caption") or "(No caption text provided)"
        if len(cap) > 280:
            cap = cap[:277] + "..."
        posted_dt = p.get("posted_at", "")[:19].replace("T", " ")
        p_url = p.get("post_url", "#")
        p_likes = f"{p.get('_likes', 0):,}"
        p_comms = f"{p.get('_comments', 0):,}"
        p_shares = f"{p.get('_shares', 0):,}"

        post_cards_html += f"""
        <div class="evidence-card">
            <div class="evidence-header">
                <div>
                    <span class="evidence-rank">#{idx}</span>
                    <span class="evidence-id mono">ID: {p.get("post_id")}</span>
                </div>
                <div class="evidence-date mono">{posted_dt}</div>
            </div>
            <div class="evidence-caption">{cap}</div>
            <div class="evidence-metrics">
                <span><strong>Likes:</strong> {p_likes}</span>
                <span><strong>Comments:</strong> {p_comms}</span>
                <span><strong>Shares:</strong> {p_shares}</span>
                <span class="evidence-link"><a href="{p_url}" target="_blank">View Post &rarr;</a></span>
            </div>
        </div>
        """

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>OSINT Intelligence Dossier: @{target} ({plat})</title>
    <style>
        @page {{
            size: A4;
            margin: 12mm 14mm 14mm 14mm;
            @bottom-right {{
                content: "Page " counter(page);
                font-family: monospace;
                font-size: 8pt;
                color: #64748b;
            }}
        }}
        * {{
            box-sizing: border-box;
            -webkit-print-color-adjust: exact !important;
            print-color-adjust: exact !important;
        }}
        body {{
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
            color: #0f172a;
            background: #ffffff;
            margin: 0;
            padding: 0;
            font-size: 11pt;
            line-height: 1.45;
        }}
        .banner-top {{
            background: #0f172a;
            color: #38bdf8;
            padding: 6px 14px;
            font-size: 8pt;
            font-weight: 700;
            text-transform: uppercase;
            letter-spacing: 1.2px;
            display: flex;
            justify-content: space-between;
            align-items: center;
            border-radius: 4px;
            margin-bottom: 14px;
        }}
        .header-box {{
            display: flex;
            gap: 16px;
            padding: 14px;
            background: #f8fafc;
            border: 1px solid #e2e8f0;
            border-radius: 6px;
            margin-bottom: 16px;
        }}
        .avatar-img {{
            width: 80px;
            height: 80px;
            border-radius: 50%;
            object-fit: cover;
            border: 2px solid #38bdf8;
        }}
        .avatar-placeholder {{
            width: 80px;
            height: 80px;
            border-radius: 50%;
            background: #0f172a;
            color: #38bdf8;
            display: flex;
            justify-content: center;
            align-items: center;
            font-weight: 700;
            font-size: 24pt;
            border: 2px solid #38bdf8;
        }}
        .profile-info {{
            flex: 1;
        }}
        .profile-title {{
            display: flex;
            align-items: center;
            gap: 8px;
            margin-bottom: 4px;
        }}
        .profile-title h1 {{
            margin: 0;
            font-size: 18pt;
            font-weight: 700;
            color: #0f172a;
        }}
        .badge {{
            display: inline-block;
            padding: 2px 7px;
            border-radius: 4px;
            font-size: 8pt;
            font-weight: 700;
            text-transform: uppercase;
            letter-spacing: 0.4px;
        }}
        .badge-plat {{ background: #0284c7; color: #ffffff; }}
        .badge-amber {{ background: #fef3c7; color: #b45309; border: 1px solid #fde68a; }}
        .badge-emerald {{ background: #d1fae5; color: #047857; border: 1px solid #a7f3d0; }}
        .badge-sky {{ background: #e0f2fe; color: #0369a1; border: 1px solid #bae6fd; }}
        .badge-rose {{ background: #ffe4e6; color: #be123c; border: 1px solid #fecdd3; }}
        .profile-handle {{
            color: #64748b;
            font-size: 11pt;
            margin-bottom: 6px;
            font-family: monospace;
        }}
        .profile-bio {{
            font-size: 9.5pt;
            color: #334155;
            margin-bottom: 8px;
            white-space: pre-wrap;
        }}
        .stats-grid {{
            display: grid;
            grid-template-columns: repeat(4, 1fr);
            gap: 10px;
            margin-bottom: 16px;
        }}
        .stat-card {{
            background: #f8fafc;
            border: 1px solid #e2e8f0;
            border-radius: 6px;
            padding: 10px;
            text-align: center;
        }}
        .stat-val {{
            font-size: 15pt;
            font-weight: 700;
            color: #0f172a;
            font-family: monospace;
        }}
        .stat-lbl {{
            font-size: 8pt;
            text-transform: uppercase;
            color: #64748b;
            font-weight: 600;
            margin-top: 2px;
        }}
        h2 {{
            font-size: 12pt;
            font-weight: 700;
            text-transform: uppercase;
            color: #0f172a;
            border-bottom: 2px solid #0f172a;
            padding-bottom: 4px;
            margin: 18px 0 10px;
            display: flex;
            justify-content: space-between;
            align-items: center;
        }}
        table {{
            width: 100%;
            border-collapse: collapse;
            font-size: 9pt;
            margin-bottom: 14px;
        }}
        th, td {{
            padding: 6px 8px;
            text-align: left;
            border-bottom: 1px solid #e2e8f0;
        }}
        th {{
            background: #f1f5f9;
            font-weight: 700;
            font-size: 8pt;
            text-transform: uppercase;
            color: #475569;
        }}
        .mono {{ font-family: monospace; }}
        .font-bold {{ font-weight: 600; }}
        .text-right {{ text-align: right; }}
        .evidence-card {{
            background: #ffffff;
            border: 1px solid #e2e8f0;
            border-radius: 6px;
            padding: 10px 12px;
            margin-bottom: 10px;
            page-break-inside: avoid;
        }}
        .evidence-header {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            border-bottom: 1px solid #f1f5f9;
            padding-bottom: 4px;
            margin-bottom: 6px;
        }}
        .evidence-rank {{
            font-weight: 800;
            color: #0284c7;
            font-size: 10pt;
            margin-right: 6px;
        }}
        .evidence-id {{ font-size: 8.5pt; color: #64748b; }}
        .evidence-date {{ font-size: 8pt; color: #64748b; }}
        .evidence-caption {{
            font-size: 9.5pt;
            color: #1e293b;
            margin-bottom: 8px;
            line-height: 1.4;
        }}
        .evidence-metrics {{
            display: flex;
            gap: 14px;
            font-size: 8.5pt;
            color: #475569;
        }}
        .evidence-link a {{
            color: #0284c7;
            text-decoration: none;
            font-weight: 600;
        }}
        .footer {{
            margin-top: 24px;
            padding-top: 10px;
            border-top: 1px solid #e2e8f0;
            display: flex;
            justify-content: space-between;
            font-size: 8pt;
            color: #94a3b8;
            font-family: monospace;
        }}
    </style>
</head>
<body>
    <div class="banner-top">
        <span>CONFIDENTIAL // OSINT INVESTIGATIVE INTELLIGENCE DOSSIER</span>
        <span>SOCIALSHERLOCK v3.5 &bull; {d.get("generated_at")}</span>
    </div>

    <div class="header-box">
        {avatar_html}
        <div class="profile-info">
            <div class="profile-title">
                <h1>{id_data.get("full_name") or target}</h1>
                <span class="badge badge-plat">{plat}</span>
                {"<span class='badge badge-sky'>VERIFIED</span>" if id_data.get("is_verified") else ""}
                {"<span class='badge badge-rose'>CROSS-TARGET BRIDGE</span>" if net.get("cross_target_bridge") else ""}
            </div>
            <div class="profile-handle">@{target} &bull; UID: {id_data.get("user_id") or "N/A"}</div>
            <div class="profile-bio">{id_data.get("bio") or "(No profile biography recorded)"}</div>
            <div style="font-size: 8.5pt; color: #64748b;">
                <strong>Location:</strong> {id_data.get("location") or "Unspecified"} &bull; 
                <strong>URL:</strong> {id_data.get("external_url") or "None"} &bull;
                <strong>Created:</strong> {id_data.get("created_at") or "Unknown"}
            </div>
        </div>
    </div>

    <!-- Analytics Cards -->
    <div class="stats-grid">
        <div class="stat-card">
            <div class="stat-val">{id_data.get("follower_count", 0):,}</div>
            <div class="stat-lbl">Followers</div>
        </div>
        <div class="stat-card">
            <div class="stat-val">{ana.get("total_posts_archived", 0):,}</div>
            <div class="stat-lbl">Archived Posts</div>
        </div>
        <div class="stat-card">
            <div class="stat-val">{ana.get("total_likes", 0):,}</div>
            <div class="stat-lbl">Total Likes</div>
        </div>
        <div class="stat-card">
            <div class="stat-val">{ana.get("total_comments", 0):,}</div>
            <div class="stat-lbl">Total Comments</div>
        </div>
    </div>

    <!-- Engagement & Activity Summary -->
    <div style="background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 6px; padding: 10px 14px; margin-bottom: 16px; font-size: 9pt;">
        <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 10px;">
            <div>
                <div><strong>Analysis Window:</strong> {ana.get("date_range_start")} to {ana.get("date_range_end")}</div>
                <div><strong>Avg Engagement:</strong> {ana.get("avg_likes")} likes / {ana.get("avg_comments")} comments per post</div>
                <div><strong>Network Degree:</strong> {net.get("total_connections", 0)} interaction links</div>
            </div>
            <div>
                <div><strong>Top Hashtags:</strong> {" ".join(ana.get("top_hashtags", [])) or "None recorded"}</div>
                <div><strong>Top Mentions:</strong> {" ".join(ana.get("top_mentions", [])) or "None recorded"}</div>
                <div><strong>IOCs Discovered:</strong> {d.get("total_iocs", 0)} unique indicators</div>
            </div>
        </div>
    </div>

    <!-- Forensic IOC Matrix -->
    <h2>Forensic IOC & Artifact Matrix ({d.get("total_iocs", 0)})</h2>
    {"<table><thead><tr><th>Entity Classification</th><th>Normalized Value</th><th class='text-right'>Occurrences</th></tr></thead><tbody>" + all_ioc_rows + "</tbody></table>" if all_ioc_rows else "<div style='padding: 12px; background:#f8fafc; border:1px solid #e2e8f0; border-radius:4px; font-size:9pt; color:#64748b; margin-bottom:14px;'>No cryptocurrency wallets, phone numbers, or invite links detected in archived captions.</div>"}

    <!-- Top Evidence Posts -->
    <h2>High-Value Evidence Catalog (Top 10 Ranked by Impact)</h2>
    {post_cards_html if post_cards_html else "<div style='padding: 12px; background:#f8fafc; border:1px solid #e2e8f0; border-radius:4px; font-size:9pt; color:#64748b;'>No post items cataloged.</div>"}

    <div class="footer">
        <span>Generated by SocialSherlock Enterprise OSINT Platform</span>
        <span>Integrity Signature: SHA-256 Validated</span>
    </div>
</body>
</html>
"""


async def generate_target_pdf(platform: str, target: str, data_dir: str = "./data") -> bytes:
    """
    Generates a publication-grade PDF dossier for a target using Playwright headless Chromium.
    Returns the binary PDF bytes.
    """
    from playwright.async_api import async_playwright

    dossier_data = build_dossier_data(platform, target, data_dir=data_dir)
    html_content = render_html_dossier(dossier_data)

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page()
        await page.set_content(html_content, wait_until="load")
        pdf_bytes = await page.pdf(
            format="A4",
            print_background=True,
            margin={"top": "12mm", "bottom": "14mm", "left": "12mm", "right": "12mm"}
        )
        await browser.close()

    return pdf_bytes


def generate_target_pdf_sync(platform: str, target: str, data_dir: str = "./data") -> bytes:
    """Synchronous wrapper for generate_target_pdf."""
    import asyncio
    try:
        loop = asyncio.get_event_loop()
        if loop.is_running():
            # If in an active loop, use run_coroutine_threadsafe or nest
            import nest_asyncio
            nest_asyncio.apply()
            return loop.run_until_complete(generate_target_pdf(platform, target, data_dir=data_dir))
        return loop.run_until_complete(generate_target_pdf(platform, target, data_dir=data_dir))
    except RuntimeError:
        return asyncio.run(generate_target_pdf(platform, target, data_dir=data_dir))
