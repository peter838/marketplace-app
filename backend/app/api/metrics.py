"""Metrics endpoint for Prometheus scraping."""
from fastapi import APIRouter, Response
from app.core.monitoring import metrics

router = APIRouter()


@router.get("/metrics")
async def prometheus_metrics():
    """Prometheus-compatible metrics endpoint."""
    return Response(
        content=metrics.export_prometheus(),
        media_type="text/plain; version=0.0.4; charset=utf-8"
    )
