import logging

from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from agents.models import EmbeddingRebuildAuditLog

from .document_processing import DocumentProcessor


logger = logging.getLogger(__name__)


class EmbeddingRebuildService:
    """Rebuild all chunk embeddings for a single agent in one explicit operation."""

    def __init__(self, processor: DocumentProcessor | None = None) -> None:
        self.processor = processor or DocumentProcessor()
        self.vector_store = self.processor.vector_store

    def rebuild_agent_embeddings(
        self,
        *,
        agent,
        owner,
        trigger_source: str = EmbeddingRebuildAuditLog.TriggerSource.MANUAL,
    ) -> dict[str, object]:
        started_at = timezone.now()
        audit_log = EmbeddingRebuildAuditLog.objects.create(
            owner=owner,
            agent=agent,
            trigger_source=trigger_source,
            status=EmbeddingRebuildAuditLog.Status.RUNNING,
            started_at=started_at,
        )
        logger.info(
            "embedding_rebuild_started agent_id=%s audit_id=%s trigger_source=%s",
            agent.id,
            audit_log.id,
            trigger_source,
        )

        documents = list(agent.documents.order_by("created_at", "id"))
        prepared_documents: list[tuple[object, object]] = []
        current_document = None

        try:
            records = []
            for document in documents:
                current_document = document
                prepared = self.processor.prepare_embeddings(document)
                prepared_documents.append((document, prepared))
                records.extend(prepared.records)

            store_result = self.vector_store.replace_embeddings(str(agent.id), records)
            completed_at = timezone.now()

            with transaction.atomic():
                for document, prepared in prepared_documents:
                    self.processor.mark_embedded(document, prepared, processed_at=completed_at)

                audit_log.status = EmbeddingRebuildAuditLog.Status.SUCCEEDED
                audit_log.completed_at = completed_at
                audit_log.document_count = len(documents)
                audit_log.embedding_count = len(records)
                audit_log.error_message = ""
                audit_log.save(
                    update_fields=[
                        "status",
                        "completed_at",
                        "document_count",
                        "embedding_count",
                        "error_message",
                    ]
                )

            logger.info(
                "embedding_rebuild_completed agent_id=%s audit_id=%s documents=%s embeddings=%s",
                agent.id,
                audit_log.id,
                len(documents),
                len(records),
            )
            return {
                "status": "ok",
                "message": (
                    "Embeddings were rebuilt explicitly so retrieval stays fresh after document "
                    "changes and the indexing run remains observable."
                ),
                "agent_id": str(agent.id),
                "audit_log_id": str(audit_log.id),
                "trigger_source": trigger_source,
                "documents_processed": len(documents),
                "embedding_count": len(records),
                "started_at": audit_log.started_at,
                "completed_at": audit_log.completed_at,
                "vector_store": store_result,
                "why": (
                    "RAG indexes must be rebuilt when source documents change; otherwise retrieval "
                    "can serve stale chunks that no longer reflect the underlying content."
                ),
            }
        except ValidationError as exc:
            return self._handle_failure(
                audit_log=audit_log,
                agent=agent,
                current_document=current_document,
                exc=exc,
            )
        except Exception as exc:  # pragma: no cover - defensive path
            self._handle_failure(
                audit_log=audit_log,
                agent=agent,
                current_document=current_document,
                exc=exc,
            )
            raise

    def _handle_failure(self, *, audit_log, agent, current_document, exc):
        if current_document is not None:
            self.processor.mark_failed(current_document, exc)

        completed_at = timezone.now()
        error_message = self.processor._format_error(exc)
        audit_log.status = EmbeddingRebuildAuditLog.Status.FAILED
        audit_log.completed_at = completed_at
        audit_log.error_message = error_message
        audit_log.save(update_fields=["status", "completed_at", "error_message"])

        logger.warning(
            "embedding_rebuild_failed agent_id=%s audit_id=%s error=%s",
            agent.id,
            audit_log.id,
            error_message,
        )
        raise ValidationError(error_message)
