from django.db.models import Avg, Count, Q
from django.db.models.functions import Coalesce

from agents.models import Agent


class AgentMetricsService:
    """Compute basic RAG observability metrics per owned agent."""

    def list_metrics_for_owner(self, owner) -> dict[str, object]:
        agents = (
            Agent.objects
            .filter(owner=owner)
            .annotate(
                total_queries=Count("query_logs", distinct=True),
                average_latency_ms=Coalesce(Avg("query_logs__latency_ms"), 0.0),
                rebuild_count=Count("embedding_rebuild_logs", distinct=True),
                feedback_count=Count("query_logs__feedback", distinct=True),
                thumbs_up_count=Count(
                    "query_logs__feedback",
                    filter=Q(query_logs__feedback__rating="thumbs_up"),
                    distinct=True,
                ),
                thumbs_down_count=Count(
                    "query_logs__feedback",
                    filter=Q(query_logs__feedback__rating="thumbs_down"),
                    distinct=True,
                ),
            )
            .order_by("name", "created_at")
        )

        items = [
            {
                "agent_id": str(agent.id),
                "agent_name": agent.name,
                "total_queries": agent.total_queries,
                "average_latency_ms": round(float(agent.average_latency_ms or 0), 2),
                "rebuild_count": agent.rebuild_count,
                "feedback_counts": {
                    "total": agent.feedback_count,
                    "thumbs_up": agent.thumbs_up_count,
                    "thumbs_down": agent.thumbs_down_count,
                },
            }
            for agent in agents
        ]

        return {
            "summary": {
                "agent_count": len(items),
                "total_queries": sum(item["total_queries"] for item in items),
                "total_rebuilds": sum(item["rebuild_count"] for item in items),
                "total_feedback": sum(item["feedback_counts"]["total"] for item in items),
            },
            "agents": items,
            "why_observability": (
                "Observability is essential in AI products because quality issues often come from "
                "retrieval freshness, latency, or user dissatisfaction rather than a single model output. "
                "These metrics make those patterns visible."
            ),
        }
