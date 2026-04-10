import logging

from django.db import IntegrityError, transaction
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
        idempotency_key: str = "",
    ) -> dict[str, object]:
        idempotency_key = (idempotency_key or "").strip()
        existing_result = self._get_existing_result(
            agent=agent,
            owner=owner,
            trigger_source=trigger_source,
            idempotency_key=idempotency_key,
        )
        if existing_result is not None:
            return existing_result

        started_at = timezone.now()
        try:
            audit_log = EmbeddingRebuildAuditLog.objects.create(
                owner=owner,
                agent=agent,
                trigger_source=trigger_source,
                status=EmbeddingRebuildAuditLog.Status.RUNNING,
                started_at=started_at,
                idempotency_key=idempotency_key,
            )
        except IntegrityError:
            audit_log = EmbeddingRebuildAuditLog.objects.get(
                agent=agent,
                idempotency_key=idempotency_key,
            )
            return self._build_response(
                audit_log=audit_log,
                idempotent_replay=True,
                rebuild_in_progress=audit_log.status == EmbeddingRebuildAuditLog.Status.RUNNING,
            )
        logger.info(
            "embedding_rebuild_started agent_id=%s audit_id=%s trigger_source=%s idempotency_key=%s",
            agent.id,
            audit_log.id,
            trigger_source,
            idempotency_key or "none",
        )

        documents = list(agent.documents.order_by("created_at", "id"))
        if not documents:
            return self._handle_failure(
                audit_log=audit_log,
                agent=agent,
                current_document=None,
                exc=ValidationError(
                    "No documents are attached to this agent yet. Upload at least one document before rebuilding embeddings."
                ),
            )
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
            return self._build_response(audit_log=audit_log, vector_store=store_result)
        except ValidationError as exc:
            return self._handle_failure(
                audit_log=audit_log,
                agent=agent,
                current_document=current_document,
                exc=exc,
            )
        except Exception as exc:  # pragma: no cover - defensive path
            return self._handle_failure(
                audit_log=audit_log,
                agent=agent,
                current_document=current_document,
                exc=exc,
            )

    def _get_existing_result(self, *, agent, owner, trigger_source: str, idempotency_key: str):
        if idempotency_key:
            existing_log = (
                EmbeddingRebuildAuditLog.objects
                .filter(agent=agent, idempotency_key=idempotency_key)
                .order_by("-created_at")
                .first()
            )
            if existing_log is not None:
                return self._build_response(
                    audit_log=existing_log,
                    idempotent_replay=True,
                    rebuild_in_progress=existing_log.status == EmbeddingRebuildAuditLog.Status.RUNNING,
                )

        if trigger_source == EmbeddingRebuildAuditLog.TriggerSource.AUTOMATION:
            running_log = (
                EmbeddingRebuildAuditLog.objects
                .filter(
                    agent=agent,
                    trigger_source=EmbeddingRebuildAuditLog.TriggerSource.AUTOMATION,
                    status=EmbeddingRebuildAuditLog.Status.RUNNING,
                )
                .order_by("-created_at")
                .first()
            )
            if running_log is not None:
                return self._build_response(
                    audit_log=running_log,
                    idempotent_replay=True,
                    rebuild_in_progress=True,
                )

        return None

    def _build_response(
        self,
        *,
        audit_log,
        vector_store: dict[str, object] | None = None,
        idempotent_replay: bool = False,
        rebuild_in_progress: bool = False,
    ) -> dict[str, object]:
        if rebuild_in_progress:
            status_value = "accepted"
            message = (
                "An automation rebuild for this agent is already running, so this request reused "
                "the in-flight job instead of starting another one."
            )
        elif audit_log.status == EmbeddingRebuildAuditLog.Status.FAILED:
            status_value = "failed"
            message = audit_log.error_message or "Embedding rebuild failed."
        else:
            status_value = "ok"
            message = (
                "Embeddings were rebuilt explicitly so retrieval stays fresh after document "
                "changes and the indexing run remains observable."
            )

        return {
            "status": status_value,
            "message": message,
            "agent_id": str(audit_log.agent_id),
            "audit_log_id": str(audit_log.id),
            "trigger_source": audit_log.trigger_source,
            "documents_processed": audit_log.document_count,
            "embedding_count": audit_log.embedding_count,
            "started_at": audit_log.started_at,
            "completed_at": audit_log.completed_at,
            "idempotency_key": audit_log.idempotency_key,
            "idempotent_replay": idempotent_replay,
            "rebuild_in_progress": rebuild_in_progress,
            "vector_store": vector_store or self._vector_store_summary(audit_log),
            "why": (
                "RAG indexes must be rebuilt when source documents change; otherwise retrieval "
                "can serve stale chunks that no longer reflect the underlying content."
            ),
            "why_idempotency": (
                "Automation pipelines retry events, so rebuild operations need idempotency keys "
                "to avoid duplicate work while keeping the final vector index consistent."
            ),
        }

    def _vector_store_summary(self, audit_log) -> dict[str, object]:
        summary = {
            "agent_id": str(audit_log.agent_id),
            "record_count": audit_log.embedding_count,
            "operation": "replace",
        }
        base_path = getattr(self.vector_store, "base_path", None)
        if base_path is not None:
            summary["persist_path"] = str(base_path)
        return summary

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
        return self._build_response(audit_log=audit_log)
