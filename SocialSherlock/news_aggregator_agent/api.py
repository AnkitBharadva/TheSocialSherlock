"""
FastAPI REST Service for News Aggregator & Ground Truth Engine.
Provides HTTP API endpoints for discovery, story clustering, HITL review, and graph visualization.
"""

from __future__ import annotations
from pathlib import Path
from typing import List, Optional, Dict, Any
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import HTMLResponse, FileResponse
from pydantic import BaseModel, Field

from news_aggregator_agent.pipeline import NewsAggregatorAgent
from news_aggregator_agent.models.hitl import ReviewStatus, ReviewItemType
from news_aggregator_agent.graph.exporter import GraphExporter

from fastapi.middleware.cors import CORSMiddleware

from news_aggregator_agent.utils.network_security import is_safe_external_url

app = FastAPI(
    title="Trinetra News Aggregator & Ground Truth Knowledge Graph Engine",
    description="Phase 1 Hardening Implementation: Multi-feed Ingestion, MinHash Deduplication, Coref/NER, Retrieve-and-Rerank Entity Linking, OSINT Handle Resolution, and Bi-Temporal Knowledge Graph.",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:8000",
        "http://127.0.0.1:8000",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize agent instance
agent = NewsAggregatorAgent()
DASHBOARD_FILE = Path(__file__).parent / "dashboard.html"


class IngestTopicRequest(BaseModel):
    topic: str = Field(..., description="Search topic or news query, e.g. 'Artificial Intelligence Regulation'")
    limit: int = Field(default=15, ge=1, le=50, description="Max articles to fetch")
    concurrency: int = Field(default=5, ge=1, le=10, description="Extraction concurrency")


class IngestUrlsRequest(BaseModel):
    urls: List[str] = Field(..., description="List of direct article URLs to ingest")
    source_name: str = Field(default="DirectAPI", description="Source label")


class ReviewDecisionRequest(BaseModel):
    item_id: str = Field(..., description="HITL review item ID")
    decision: str = Field(..., description="'approve' or 'reject'")
    reviewer_id: str = Field(default="analyst_1", description="Reviewer identifier")
    notes_or_reason: Optional[str] = Field(default=None, description="Reviewer justification")


@app.get("/", response_class=HTMLResponse)
def get_dashboard_root():
    """Serve the interactive visual dashboard on the root route."""
    if DASHBOARD_FILE.exists():
        return FileResponse(DASHBOARD_FILE)
    return HTMLResponse("<h1>Trinetra News Aggregator API Online</h1><p><a href='/docs'>Swagger API Docs</a></p>")


@app.get("/dashboard", response_class=HTMLResponse)
def get_dashboard_page():
    """Serve the interactive visual dashboard."""
    if DASHBOARD_FILE.exists():
        return FileResponse(DASHBOARD_FILE)
    return HTMLResponse("<h1>Dashboard file not found</h1>")


class IngestFeedRequest(BaseModel):
    feed_url: str = Field(..., description="RSS feed URL to ingest, e.g. 'https://www.indiatoday.in/rss/home'")
    limit: int = Field(default=20, ge=1, le=100, description="Max articles to fetch")
    concurrency: int = Field(default=5, ge=1, le=10, description="Extraction concurrency")


@app.post("/api/ingest/feed")
async def ingest_feed(req: IngestFeedRequest):
    """Run full-pipeline news ingestion directly from a specified RSS feed URL."""
    is_safe, err_msg = is_safe_external_url(req.feed_url)
    if not is_safe:
        raise HTTPException(status_code=400, detail=f"Invalid or prohibited feed URL: {err_msg}")

    try:
        result = await agent.run_feed_discovery(
            feed_url=req.feed_url,
            limit=req.limit,
            concurrency=req.concurrency
        )
        return result
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@app.post("/api/ingest/topic")
async def ingest_topic(req: IngestTopicRequest):
    """Run full-pipeline news discovery on a specified topic."""
    try:
        result = await agent.run_topic_discovery(
            topic=req.topic,
            limit=req.limit,
            concurrency=req.concurrency
        )
        return result
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


class DeepDiveClusterRequest(BaseModel):
    cluster_id: str = Field(..., description="Story Cluster ID to execute deep dive and OSINT profiling on")


class DeepDiveEntityRequest(BaseModel):
    entity_id: str = Field(..., description="Entity ID to profile across all OSINT platforms")


@app.post("/api/deepdive/cluster")
async def deep_dive_cluster(req: DeepDiveClusterRequest):
    """Execute autonomous deep-dive scout and multi-platform OSINT profiling on a story cluster."""
    try:
        res = await agent.run_cluster_deep_dive(req.cluster_id)
        return res
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@app.post("/api/deepdive/entity")
async def deep_dive_entity(req: DeepDiveEntityRequest):
    """Run multi-platform OSINT footprint profiling for a specific entity."""
    try:
        res = await agent.run_entity_profiling(req.entity_id)
        return res
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@app.get("/api/entities/{entity_id:path}/dossier")
def get_entity_dossier(entity_id: str):
    """Retrieve full 360-degree consolidated intelligence dossier for an entity."""
    dossier = agent.storage.get_entity_dossier(entity_id)
    if not dossier:
        raise HTTPException(status_code=404, detail=f"Entity '{entity_id}' not found")
    return dossier


@app.get("/api/entities")
def get_entities():
    """Retrieve all confirmed and provisioned entities directly from SQLite database."""
    return agent.storage.get_all_entities()


@app.get("/api/articles")
def get_articles(limit: int = Query(100, ge=1, le=500)):
    """Retrieve all ingested articles with full body text, publish dates, and metadata from DB."""
    return agent.storage.get_all_articles(limit=limit)


@app.get("/api/clusters")
def get_clusters():
    """Retrieve all story clusters directly from SQLite database."""
    return agent.storage.get_all_clusters()


@app.get("/api/handles")
def get_handles():
    """Retrieve all verified and candidate OSINT social handles."""
    return agent.storage.get_all_handles()


@app.get("/api/edges")
def get_edges():
    """Retrieve all bi-temporal graph edges."""
    return agent.storage.get_all_edges()


@app.get("/api/db/stats")
def get_db_stats():
    """Retrieve total row counts across all SQLite tables."""
    return agent.storage.get_db_stats()


@app.get("/api/hitl/pending")
def get_pending_review_items(limit: int = Query(50, ge=1, le=100)):
    """Get active Human-in-the-Loop review queue items."""
    items = agent.review_queue.get_pending_items(limit=limit)
    return items


@app.post("/api/hitl/review")
def submit_review_decision(req: ReviewDecisionRequest):
    """
    Submit reviewer approval or rejection.
    Rejections immediately write negative constraints (sameAs = false).
    """
    decision = req.decision.lower().strip()
    if decision == "approve":
        item = agent.review_queue.approve_item(
            item_id=req.item_id,
            reviewer_id=req.reviewer_id,
            notes=req.notes_or_reason
        )
    elif decision == "reject":
        item = agent.review_queue.reject_item(
            item_id=req.item_id,
            reviewer_id=req.reviewer_id,
            reason=req.notes_or_reason
        )
    else:
        raise HTTPException(status_code=400, detail="Decision must be 'approve' or 'reject'")

    if not item:
        raise HTTPException(status_code=404, detail="Review item not found")

    return {"status": "success", "item": item}


@app.get("/api/graph/cytoscape")
def get_graph_cytoscape():
    """Export graph in Cytoscape.js format for dashboard visualization."""
    return GraphExporter.to_cytoscape_json(agent.knowledge_graph)


@app.get("/api/graph/snapshot")
def get_graph_snapshot():
    """Export complete Bi-Temporal Graph snapshot."""
    return agent.knowledge_graph.export_snapshot()


@app.get("/api/export/cypher")
def export_cypher():
    """Export Neo4j Cypher statements for graph DB ingestion."""
    return {"statements": GraphExporter.to_cypher_statements(agent.knowledge_graph)}


@app.get("/api/export/d3")
def export_d3():
    """Export D3.js force-directed graph JSON."""
    return GraphExporter.to_d3_json(agent.knowledge_graph)


@app.post("/api/db/clear")
def clear_database():
    """Clear all records from database and reset in-memory knowledge graph."""
    agent.reset_all_data()
    return {"status": "success", "message": "All data cleared successfully", "stats": agent.storage.get_db_stats()}


class OSINTResolveRequest(BaseModel):
    name: str = Field(..., description="Entity name to discover OSINT footprint for")
    entity_type: str = Field(default="PERSON", description="Entity type: PERSON, ORG, or POLITICAL_PARTY")
    official_website: Optional[str] = Field(default=None, description="Optional official website URL")
    article_text: Optional[str] = Field(default=None, description="Optional contextual news text")


@app.post("/api/osint/resolve")
async def resolve_osint_handles(req: OSINTResolveRequest):
    """
    On-demand interactive OSINT handle resolution across all 12 India-scoped connectors,
    Social Searcher, Google KG, ECI Form-26, PIB, and website footers.
    """
    from news_aggregator_agent.models.entity import CanonicalEntity, EntityType
    try:
        e_type = EntityType(req.entity_type.upper())
    except ValueError:
        e_type = EntityType.PERSON

    if req.official_website:
        is_safe, err_msg = is_safe_external_url(req.official_website)
        if not is_safe:
            raise HTTPException(status_code=400, detail=f"Invalid or prohibited official website URL: {err_msg}")

    slug = CanonicalEntity.slugify(req.name)
    temp_entity = CanonicalEntity(
        entity_id=f"entity://{e_type.value.lower()}/{slug}",
        canonical_slug=slug,
        canonical_name=req.name,
        entity_type=e_type,
        status="confirmed",
        confidence_score=0.95
    )

    handles, contacts = await agent.handle_resolver.resolve_entity_handles(
        entity=temp_entity,
        official_website=req.official_website,
        article_text=req.article_text,
        auto_generate_footprint=True
    )

    # 1. Save entity first so SQLite foreign key constraints are satisfied
    agent.storage.save_entity(temp_entity)
    agent.knowledge_graph.add_entity(temp_entity)

    # 2. Persist resolved handles
    for h in handles:
        agent.storage.save_handle(h)
        agent.knowledge_graph.add_handle(h, link_to_entity=True)
        handle_str = f"{h.platform.value}:@{h.handle_name} ({h.scope.value})"
        if handle_str not in temp_entity.social_handles:
            temp_entity.social_handles.append(handle_str)

    # 3. Update entity with social handles list and platform map
    agent.storage.save_entity(temp_entity)

    return {
        "status": "success",
        "entity": temp_entity.model_dump(),
        "handles": [h.model_dump() for h in handles],
        "contact_points": [c.model_dump() for c in contacts],
        "platform_handles_map": temp_entity.platform_handles_map,
        "transliteration_variants": temp_entity.transliteration_variants
    }


@app.get("/api/audit")
def get_audit_log(limit: int = Query(50, ge=1, le=200)):
    """Retrieve recent persistent audit log entries."""
    db_logs = agent.storage.get_audit_logs(limit=limit)
    if db_logs:
        return db_logs
    logs = agent.feedback_manager.audit_log
    return logs[-limit:]
