import io
import logging
import re
import threading
from dataclasses import dataclass
from pathlib import Path

from django.utils import timezone
from rest_framework.exceptions import ValidationError

from .chunking import DocumentChunker
from .embeddings import EmbeddingService
from .storage import download_document_from_s3
from .vector_store import ChromaVectorStore, ChunkEmbeddingRecord, VectorStore

try:
    from pypdf import PdfReader
except Exception:  # pragma: no cover - explicit runtime check below
    PdfReader = None


@dataclass(frozen=True)
class PreparedDocumentEmbeddings:
    bucket: str
    key: str
    normalized_text: str
    chunks: list[object]
    embeddings: list[object]
    records: list[ChunkEmbeddingRecord]


class DocumentProcessor:
    """Download, extract, chunk, and embed documents for retrieval."""

    def __init__(
        self,
        chunker: DocumentChunker | None = None,
        embedding_service: EmbeddingService | None = None,
        vector_store: VectorStore | None = None,
    ) -> None:
        self.chunker = chunker or DocumentChunker()
        self.embedding_service = embedding_service or EmbeddingService()
        self.vector_store = vector_store or ChromaVectorStore()

    def process(self, document) -> dict[str, object]:
        self.mark_processing(document)

        try:
            prepared = self.prepare_embeddings(document)
            store_result = self.vector_store.upsert_embeddings(
                agent_id=str(document.agent_id),
                records=prepared.records,
            )
        except ValidationError as exc:
            self.mark_failed(document, exc)
            raise
        except Exception as exc:
            self.mark_failed(document, exc)
            raise ValidationError(self._format_error(exc))

        processed_at = timezone.now()
        self.mark_embedded(document, prepared, processed_at=processed_at)

        return self.build_result_payload(
            document=document,
            prepared=prepared,
            store_result=store_result,
        )

    def mark_processing(self, document) -> None:
        document.status = document.Status.PROCESSING
        document.processing_error = None
        document.chunk_count = 0
        document.embedding_model = ""
        document.embedding_dimension = 0
        document.embeddings_generated_at = None
        document.save(
            update_fields=[
                "status",
                "processing_error",
                "chunk_count",
                "embedding_model",
                "embedding_dimension",
                "embeddings_generated_at",
                "updated_at",
            ]
        )

    def prepare_embeddings(self, document) -> PreparedDocumentEmbeddings:
        file_reference = (getattr(document.file, "name", "") or "").strip()
        if not file_reference:
            raise ValidationError(
                "This document is missing its stored file reference. Re-upload it before processing."
            )

        payload, bucket, key = download_document_from_s3(file_reference=document.file.name)
        extracted_text = self._extract_text(document, payload)
        normalized_text = self._normalize_text(extracted_text)
        if not normalized_text:
            raise ValidationError("No extractable text found in the document.")

        chunks = self.chunker.chunk_text(normalized_text)
        if not chunks:
            raise ValidationError("Chunking produced no retrievable text windows.")

        try:
            embeddings = self.embedding_service.embed_chunks(chunks)
        except ValidationError:
            raise
        except Exception as exc:
            raise ValidationError(
                "Embedding generation failed. Verify the embedding model is installed and available."
            ) from exc

        if not embeddings:
            raise ValidationError(
                "Embedding generation returned no vectors. Verify the embedding model is available and try again."
            )
        if len(embeddings) != len(chunks):
            raise ValidationError("Embedding generation returned an unexpected chunk count.")

        records = [
            ChunkEmbeddingRecord(
                agent_id=str(document.agent_id),
                document_id=str(document.id),
                chunk_index=embedding.chunk_index,
                chunk_text=embedding.text,
                embedding=embedding.embedding,
                token_count=embedding.token_count,
                overlap_tokens=embedding.overlap_tokens,
                source_unit_start=embedding.source_unit_start,
                source_unit_end=embedding.source_unit_end,
                model_name=embedding.model_name,
                embedding_dimension=embedding.dimension,
            )
            for embedding in embeddings
        ]

        return PreparedDocumentEmbeddings(
            bucket=bucket,
            key=key,
            normalized_text=normalized_text,
            chunks=chunks,
            embeddings=embeddings,
            records=records,
        )

    def mark_embedded(
        self,
        document,
        prepared: PreparedDocumentEmbeddings,
        *,
        processed_at=None,
    ) -> None:
        processed_at = processed_at or timezone.now()
        embedding_dimension = prepared.embeddings[0].dimension if prepared.embeddings else 0
        document.status = document.Status.EMBEDDED
        document.extracted_text = prepared.normalized_text
        document.text_extracted_at = processed_at
        document.chunk_count = len(prepared.chunks)
        document.embedding_model = self.embedding_service.model_name
        document.embedding_dimension = embedding_dimension
        document.embeddings_generated_at = processed_at
        document.processing_error = None
        document.save(
            update_fields=[
                "status",
                "extracted_text",
                "text_extracted_at",
                "chunk_count",
                "embedding_model",
                "embedding_dimension",
                "embeddings_generated_at",
                "processing_error",
                "updated_at",
            ]
        )

    def mark_failed(self, document, exc: ValidationError | Exception) -> None:
        document.status = document.Status.FAILED
        document.processing_error = self._format_error(exc)
        document.chunk_count = 0
        document.embedding_model = ""
        document.embedding_dimension = 0
        document.embeddings_generated_at = None
        document.save(
            update_fields=[
                "status",
                "processing_error",
                "chunk_count",
                "embedding_model",
                "embedding_dimension",
                "embeddings_generated_at",
                "updated_at",
            ]
        )

    def build_result_payload(
        self,
        *,
        document,
        prepared: PreparedDocumentEmbeddings,
        store_result: dict[str, object],
    ) -> dict[str, object]:
        embedding_dimension = prepared.embeddings[0].dimension if prepared.embeddings else 0
        return {
            "document_id": str(document.id),
            "status": document.status,
            "storage_bucket": prepared.bucket,
            "storage_key": prepared.key,
            "characters_extracted": len(prepared.normalized_text),
            "chunk_count": len(prepared.chunks),
            "chunking": {
                "target_tokens": self.chunker.config.target_tokens,
                "overlap_tokens": self.chunker.config.overlap_tokens,
            },
            "chunks": [chunk.to_dict() for chunk in prepared.chunks],
            "embedding_count": len(prepared.embeddings),
            "embedding_model": self.embedding_service.model_name,
            "embedding_dimension": embedding_dimension,
            "embeddings": [embedding.to_dict() for embedding in prepared.embeddings],
            "ready_for_embedding": False,
            "embedded": True,
            "vector_store": store_result,
            "metadata_fields": [
                "agent_id",
                "document_id",
                "chunk_text",
                "chunk_index",
            ],
        }

    def _extract_text(self, document, payload: bytes) -> str:
        title_extension = Path(document.title or "").suffix.lower()
        file_extension = Path(document.file.name).suffix.lower()
        extension = title_extension or file_extension
        mime_type = (document.mime_type or "").lower()

        if mime_type == "text/plain" or extension == ".txt":
            return payload.decode("utf-8", errors="ignore")

        if mime_type == "application/pdf" or extension == ".pdf":
            return self._extract_pdf_text(payload)

        raise ValidationError("Only PDF and TXT documents are supported by the ingestion pipeline.")

    def _extract_pdf_text(self, payload: bytes) -> str:
        if PdfReader is None:
            raise ValidationError(
                "PDF extraction requires pypdf. Install pypdf in the control-plane environment."
            )

        reader = PdfReader(io.BytesIO(payload))
        pages = [page.extract_text() or "" for page in reader.pages]
        return "\n".join(pages)

    def _normalize_text(self, raw_text: str) -> str:
        text = raw_text.replace("\x00", "")
        text = text.replace("\r\n", "\n").replace("\r", "\n")
        text = re.sub(r"[ \t]+", " ", text)
        text = "\n".join(line.strip() for line in text.split("\n"))
        text = re.sub(r"\n{3,}", "\n\n", text)
        return text.strip()

    def _format_error(self, exc: ValidationError) -> str:
        detail = getattr(exc, "detail", exc)
        if isinstance(detail, list):
            return " ".join(str(item) for item in detail)
        return str(detail)


logger = logging.getLogger(__name__)


def _process_document_in_background(document_id: str) -> None:
    # Local background worker for dev/test. In production this should be a real queue worker.
    from agents.models import Document

    document = Document.objects.filter(id=document_id).first()
    if not document:
        logger.warning("Document %s not found for background processing", document_id)
        return

    processor = DocumentProcessor()
    try:
        processor.process(document)
    except ValidationError as exc:
        logger.warning("Document %s processing failed: %s", document_id, exc)
    except Exception as exc:  # pragma: no cover
        document.status = document.Status.FAILED
        document.processing_error = str(exc)
        document.save(update_fields=["status", "processing_error", "updated_at"])
        logger.exception("Unexpected processing error for document %s", document_id)


def queue_document_processing(document_id: str) -> None:
    worker = threading.Thread(
        target=_process_document_in_background,
        args=(str(document_id),),
        daemon=True,
    )
    worker.start()
