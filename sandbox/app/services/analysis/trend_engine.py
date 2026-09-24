"""
Trinetra // Trend Intelligence Engine Alias & Legacy Compatibility Layer.
Redirects to the production-grade SemanticTrendEngine.
"""
from app.services.analysis.semantic_trend_engine import (
    global_semantic_engine as global_trend_engine,
    SemanticTrendEngine as TrendIntelligenceEngine,
)

__all__ = ["global_trend_engine", "TrendIntelligenceEngine"]
