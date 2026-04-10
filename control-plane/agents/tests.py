import hashlib
import hmac
import json
from pathlib import Path
import shutil
import time
from unittest.mock import patch
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from .models import Agent, Document, EmbeddingRebuildAuditLog, QueryFeedback, QueryLog
from .services.chunking import DocumentChunker
from .services.embeddings import EmbeddingRecord, EmbeddingService
from .services.vector_store import ChunkEmbeddingRecord, ChromaVectorStore, LocalFileVectorStore


class AuthAndOwnershipTests(APITestCase):
    def setUp(self):
        self.user_a = get_user_model().objects.create_user(
            username="alice", password="password123"
        )
        self.user_b = get_user_model().objects.create_user(
            username="bob", password="password123"
        )

        self.agent_a = Agent.objects.create(name="Agent A", owner=self.user_a)
        self.agent_b = Agent.objects.create(name="Agent B", owner=self.user_b)

    def _login(self, username, password):
        response = self.client.post(
            reverse("token_obtain_pair"),
            {"username": username, "password": password},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        return response.data["access"]

    def test_agent_list_requires_authentication(self):
        response = self.client.get("/api/agents/")
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_user_only_sees_owned_agents(self):
        token = self._login("alice", "password123")
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")

        response = self.client.get("/api/agents/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["id"], str(self.agent_a.id))

    def test_cross_tenant_access_returns_404(self):
        token = self._login("alice", "password123")
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")

        response = self.client.get(f"/api/agents/{self.agent_b.id}/")
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_create_agent_assigns_request_user_as_owner(self):
        token = self._login("alice", "password123")
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")

        response = self.client.post(
            "/api/agents/",
            {"name": "Created by Alice", "description": "test agent"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        created = Agent.objects.get(id=response.data["id"])
        self.assertEqual(created.owner, self.user_a)

    def test_signup_endpoint_creates_user(self):
        response = self.client.post(
            "/api/auth/signup/",
            {
                "username": "newuser",
                "password": "newpassword123",
                "email": "newuser@example.com",
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["username"], "newuser")

        login_response = self.client.post(
            reverse("token_obtain_pair"),
            {"username": "newuser", "password": "newpassword123"},
            format="json",
        )
        self.assertEqual(login_response.status_code, status.HTTP_200_OK)


class DocumentIngestionTests(APITestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username="analyst", password="password123"
        )
        self.other_user = get_user_model().objects.create_user(
            username="intruder", password="password123"
        )
        self.agent = Agent.objects.create(name="Docs Agent", owner=self.user)

    def _login(self, username="analyst", password="password123"):
        response = self.client.post(
            reverse("token_obtain_pair"),
            {"username": username, "password": password},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {response.data['access']}")

    def _build_prepared_embeddings(self, document, chunk_index=0):
        from agents.services.document_processing import PreparedDocumentEmbeddings

        embedding = EmbeddingRecord(
            chunk_index=chunk_index,
            text=f"chunk for {document.title}",
            token_count=12,
            overlap_tokens=2,
            source_unit_start=0,
            source_unit_end=1,
            embedding=[0.1, 0.2, 0.3],
            model_name="sentence-transformers/test-local-model",
            dimension=3,
        )
        return PreparedDocumentEmbeddings(
            bucket="docs-bucket",
            key=f"agent-123/documents/{document.id}.txt",
            normalized_text=f"Normalized text for {document.title}",
            chunks=[],
            embeddings=[embedding],
            records=[
                ChunkEmbeddingRecord(
                    agent_id=str(document.agent_id),
                    document_id=str(document.id),
                    chunk_index=chunk_index,
                    chunk_text=embedding.text,
                    embedding=embedding.embedding,
                    token_count=embedding.token_count,
                    overlap_tokens=embedding.overlap_tokens,
                    source_unit_start=embedding.source_unit_start,
                    source_unit_end=embedding.source_unit_end,
                    model_name=embedding.model_name,
                    embedding_dimension=embedding.dimension,
                )
            ],
        )

    def _signed_webhook_headers(self, raw_body: bytes, secret: str):
        timestamp = str(int(time.time()))
        signature = "sha256=" + hmac.new(
            secret.encode("utf-8"),
            timestamp.encode("utf-8") + b"." + raw_body,
            hashlib.sha256,
        ).hexdigest()
        return {
            "HTTP_X_AUTORAG_TIMESTAMP": timestamp,
            "HTTP_X_AUTORAG_SIGNATURE": signature,
        }

    @patch("agents.views_documents.queue_document_processing")
    @patch("agents.serializers.upload_document_to_s3")
    def test_document_upload_stays_uploaded_after_s3_persist(
        self,
        upload_document_to_s3,
        queue_document_processing,
    ):
        upload_document_to_s3.return_value = (
            "docs-bucket",
            "agent-123/documents/test.txt",
            "s3://docs-bucket/agent-123/documents/test.txt",
        )
        queue_document_processing.return_value = None
        self._login()

        uploaded = SimpleUploadedFile(
            "notes.txt",
            b"Line one\n\nLine two",
            content_type="text/plain",
        )

        response = self.client.post(
            "/api/documents/",
            {"title": "Team Notes", "agent_id": str(self.agent.id), "file": uploaded},
            format="multipart",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        document = Document.objects.get(id=response.data["id"])
        self.assertEqual(document.status, Document.Status.UPLOADED)
        self.assertEqual(document.file.name, "docs-bucket/agent-123/documents/test.txt")

    @patch("agents.services.document_processing.EmbeddingService.embed_chunks")
    @patch("agents.services.document_processing.ChromaVectorStore.upsert_embeddings")
    @patch("agents.services.document_processing.download_document_from_s3")
    def test_processing_endpoint_extracts_and_normalizes_text(
        self,
        download_document_from_s3,
        upsert_embeddings,
        embed_chunks,
    ):
        download_document_from_s3.return_value = (
            b"  First line  \r\n\r\nSecond\t\tline  \r\n\r\n\r\nThird line  ",
            "docs-bucket",
            "agent-123/documents/test.txt",
        )
        upsert_embeddings.return_value = {
            "index_type": "chromadb",
            "collection_name": f"agent-{str(self.agent.id)}",
            "persist_path": "C:/tmp/chroma",
            "record_count": 1,
            "agent_id": str(self.agent.id),
            "metric": "cosine",
        }
        embed_chunks.side_effect = lambda chunks: [
            EmbeddingRecord(
                chunk_index=chunk.index,
                text=chunk.text,
                token_count=chunk.token_count,
                overlap_tokens=chunk.overlap_tokens,
                source_unit_start=chunk.source_unit_start,
                source_unit_end=chunk.source_unit_end,
                embedding=[0.1, 0.2, 0.3],
                model_name="sentence-transformers/test-local-model",
                dimension=3,
            )
            for chunk in chunks
        ]
        self._login()
        document = Document.objects.create(
            owner=self.user,
            agent=self.agent,
            title="notes.txt",
            content_hash="abc123",
            mime_type="text/plain",
            size_bytes=42,
            status=Document.Status.UPLOADED,
            file="docs-bucket/agent-123/documents/test.txt",
        )

        response = self.client.post(f"/api/documents/{document.id}/process/")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        document.refresh_from_db()
        self.assertEqual(document.status, Document.Status.EMBEDDED)
        self.assertEqual(document.extracted_text, "First line\n\nSecond line\n\nThird line")
        self.assertIsNotNone(document.text_extracted_at)
        self.assertEqual(document.chunk_count, 1)
        self.assertEqual(document.embedding_dimension, 3)
        self.assertEqual(
            document.embedding_model,
            "sentence-transformers/all-MiniLM-L6-v2",
        )
        self.assertIsNotNone(document.embeddings_generated_at)
        self.assertIsNone(document.processing_error)
        self.assertEqual(response.data["chunk_count"], 1)
        self.assertEqual(response.data["embedding_count"], 1)
        self.assertEqual(response.data["embedding_dimension"], 3)
        self.assertTrue(response.data["embedded"])
        self.assertFalse(response.data["ready_for_embedding"])
        self.assertEqual(response.data["vector_store"]["index_type"], "chromadb")
        self.assertEqual(response.data["vector_store"]["metric"], "cosine")

    def test_processing_endpoint_preserves_owner_isolation(self):
        self._login(username="intruder")
        document = Document.objects.create(
            owner=self.user,
            agent=self.agent,
            title="notes.txt",
            content_hash="abc123",
            mime_type="text/plain",
            size_bytes=42,
            status=Document.Status.UPLOADED,
            file="docs-bucket/agent-123/documents/test.txt",
        )

        response = self.client.post(f"/api/documents/{document.id}/process/")

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_processing_endpoint_returns_structured_failure_for_missing_file_reference(self):
        self._login()
        document = Document.objects.create(
            owner=self.user,
            agent=self.agent,
            title="missing.txt",
            content_hash="missing-hash",
            mime_type="text/plain",
            size_bytes=0,
            status=Document.Status.UPLOADED,
            file="",
        )

        response = self.client.post(f"/api/documents/{document.id}/process/")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data["status"], "failed")
        self.assertIn("missing its stored file reference", response.data["detail"])
        document.refresh_from_db()
        self.assertEqual(document.status, Document.Status.FAILED)

    @patch("agents.services.embedding_rebuild.DocumentProcessor.prepare_embeddings")
    @patch("agents.services.vector_store.ChromaVectorStore.replace_embeddings")
    def test_rebuild_embeddings_endpoint_reindexes_agent_documents_and_writes_audit_log(
        self,
        replace_embeddings,
        prepare_embeddings,
    ):
        self._login()
        documents = [
            Document.objects.create(
                owner=self.user,
                agent=self.agent,
                title=f"notes-{index}.txt",
                content_hash=f"hash-{index}",
                mime_type="text/plain",
                size_bytes=42,
                status=Document.Status.UPLOADED,
                file=f"docs-bucket/agent-123/documents/{index}.txt",
            )
            for index in range(2)
        ]
        prepare_embeddings.side_effect = [
            self._build_prepared_embeddings(documents[0], 0),
            self._build_prepared_embeddings(documents[1], 1),
        ]
        replace_embeddings.return_value = {
            "index_type": "chromadb",
            "collection_name": f"agent-{self.agent.id}",
            "persist_path": "C:/tmp/chroma",
            "record_count": 2,
            "agent_id": str(self.agent.id),
            "metric": "cosine",
            "operation": "replace",
        }

        response = self.client.post(
            f"/api/agents/{self.agent.id}/rebuild-embeddings/",
            {"trigger_source": "manual"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["status"], "ok")
        self.assertEqual(response.data["documents_processed"], 2)
        self.assertEqual(response.data["embedding_count"], 2)
        self.assertEqual(response.data["trigger_source"], "manual")
        self.assertEqual(response.data["vector_store"]["operation"], "replace")
        replace_embeddings.assert_called_once()
        args, kwargs = replace_embeddings.call_args
        self.assertEqual(args[0], str(self.agent.id))
        self.assertEqual(len(args[1]), 2)

        for document in documents:
            document.refresh_from_db()
            self.assertEqual(document.status, Document.Status.EMBEDDED)
            self.assertEqual(document.embedding_dimension, 3)
            self.assertEqual(
                document.embedding_model,
                "sentence-transformers/all-MiniLM-L6-v2",
            )
            self.assertIsNotNone(document.embeddings_generated_at)
            self.assertIsNone(document.processing_error)

        audit_log = EmbeddingRebuildAuditLog.objects.get(agent=self.agent)
        self.assertEqual(audit_log.owner, self.user)
        self.assertEqual(audit_log.trigger_source, EmbeddingRebuildAuditLog.TriggerSource.MANUAL)
        self.assertEqual(audit_log.status, EmbeddingRebuildAuditLog.Status.SUCCEEDED)
        self.assertEqual(audit_log.document_count, 2)
        self.assertEqual(audit_log.embedding_count, 2)
        self.assertIsNotNone(audit_log.completed_at)

    @patch("agents.services.embedding_rebuild.DocumentProcessor.prepare_embeddings")
    def test_rebuild_embeddings_endpoint_records_failures_in_audit_log(self, prepare_embeddings):
        self._login()
        document = Document.objects.create(
            owner=self.user,
            agent=self.agent,
            title="broken.txt",
            content_hash="broken-hash",
            mime_type="text/plain",
            size_bytes=42,
            status=Document.Status.UPLOADED,
            file="docs-bucket/agent-123/documents/broken.txt",
        )
        prepare_embeddings.side_effect = Exception("embedding backend unavailable")

        response = self.client.post(
            f"/api/agents/{self.agent.id}/rebuild-embeddings/",
            {"trigger_source": "automation"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        document.refresh_from_db()
        self.assertEqual(document.status, Document.Status.FAILED)
        self.assertEqual(document.processing_error, "embedding backend unavailable")

        audit_log = EmbeddingRebuildAuditLog.objects.get(agent=self.agent)
        self.assertEqual(audit_log.trigger_source, EmbeddingRebuildAuditLog.TriggerSource.AUTOMATION)
        self.assertEqual(audit_log.status, EmbeddingRebuildAuditLog.Status.FAILED)
        self.assertEqual(audit_log.error_message, "embedding backend unavailable")
        self.assertIsNotNone(audit_log.completed_at)

    def test_rebuild_embeddings_endpoint_fails_cleanly_when_agent_has_no_documents(self):
        self._login()

        response = self.client.post(
            f"/api/agents/{self.agent.id}/rebuild-embeddings/",
            {"trigger_source": "manual"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data["status"], "failed")
        self.assertIn("No documents are attached", response.data["message"])
        self.assertIn("why_resilience", response.data)

        audit_log = EmbeddingRebuildAuditLog.objects.get(agent=self.agent)
        self.assertEqual(audit_log.status, EmbeddingRebuildAuditLog.Status.FAILED)
        self.assertIn("No documents are attached", audit_log.error_message)

    @patch.dict("os.environ", {"AUTORAG_WEBHOOK_SECRET": "test-webhook-secret"}, clear=False)
    @patch("agents.services.embedding_rebuild.DocumentProcessor.prepare_embeddings")
    @patch("agents.services.vector_store.ChromaVectorStore.replace_embeddings")
    def test_webhook_rebuild_accepts_signed_payload_for_target_agent(
        self,
        replace_embeddings,
        prepare_embeddings,
    ):
        document = Document.objects.create(
            owner=self.user,
            agent=self.agent,
            title="webhook.txt",
            content_hash="webhook-hash",
            mime_type="text/plain",
            size_bytes=42,
            status=Document.Status.UPLOADED,
            file="docs-bucket/agent-123/documents/webhook.txt",
        )
        prepare_embeddings.return_value = self._build_prepared_embeddings(document, 0)
        replace_embeddings.return_value = {
            "index_type": "chromadb",
            "collection_name": f"agent-{self.agent.id}",
            "persist_path": "C:/tmp/chroma",
            "record_count": 1,
            "agent_id": str(self.agent.id),
            "metric": "cosine",
            "operation": "replace",
        }
        payload = {
            "agent_id": str(self.agent.id),
            "idempotency_key": "webhook-event-001",
        }
        raw_body = json.dumps(payload).encode("utf-8")
        headers = self._signed_webhook_headers(raw_body, "test-webhook-secret")

        response = self.client.generic(
            "POST",
            "/api/agents/rebuild-webhook/",
            data=raw_body,
            content_type="application/json",
            **headers,
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.json()["status"], "ok")
        self.assertEqual(response.json()["trigger_source"], "automation")
        self.assertEqual(response.json()["authentication_mode"], "signature")
        self.assertEqual(response.json()["documents_processed"], 1)
        self.assertEqual(response.json()["embedding_count"], 1)
        self.assertEqual(response.json()["idempotency_key"], "webhook-event-001")
        self.assertFalse(response.json()["idempotent_replay"])
        self.assertIn("why_webhook_security", response.json())

        audit_log = EmbeddingRebuildAuditLog.objects.get(agent=self.agent, idempotency_key="webhook-event-001")
        self.assertEqual(audit_log.trigger_source, EmbeddingRebuildAuditLog.TriggerSource.AUTOMATION)
        self.assertEqual(audit_log.status, EmbeddingRebuildAuditLog.Status.SUCCEEDED)

    def test_webhook_rebuild_rejects_agent_key_for_wrong_agent(self):
        other_agent = Agent.objects.create(name="Other Agent", owner=self.user)
        raw_key = self.agent.generate_api_key()

        response = self.client.post(
            "/api/agents/rebuild-webhook/",
            {
                "agent_id": str(other_agent.id),
                "idempotency_key": "webhook-event-002",
            },
            format="json",
            HTTP_X_AGENT_KEY=raw_key,
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertIn("wrong agent", response.json()["detail"].lower())

    def test_webhook_rebuild_rejects_invalid_payload_with_structured_errors(self):
        response = self.client.post(
            "/api/agents/rebuild-webhook/",
            {
                "agent_id": str(self.agent.id),
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.json()["detail"], "Invalid automation rebuild request.")
        self.assertIn("idempotency_key", response.json()["errors"])

    @patch.dict("os.environ", {"AUTORAG_WEBHOOK_SECRET": "test-webhook-secret"}, clear=False)
    @patch("agents.services.embedding_rebuild.DocumentProcessor.prepare_embeddings")
    @patch("agents.services.vector_store.ChromaVectorStore.replace_embeddings")
    def test_webhook_rebuild_reuses_existing_result_for_same_idempotency_key(
        self,
        replace_embeddings,
        prepare_embeddings,
    ):
        document = Document.objects.create(
            owner=self.user,
            agent=self.agent,
            title="repeat.txt",
            content_hash="repeat-hash",
            mime_type="text/plain",
            size_bytes=42,
            status=Document.Status.UPLOADED,
            file="docs-bucket/agent-123/documents/repeat.txt",
        )
        prepare_embeddings.return_value = self._build_prepared_embeddings(document, 0)
        replace_embeddings.return_value = {
            "index_type": "chromadb",
            "collection_name": f"agent-{self.agent.id}",
            "persist_path": "C:/tmp/chroma",
            "record_count": 1,
            "agent_id": str(self.agent.id),
            "metric": "cosine",
            "operation": "replace",
        }
        payload = {
            "agent_id": str(self.agent.id),
            "idempotency_key": "webhook-event-repeat",
        }
        raw_body = json.dumps(payload).encode("utf-8")
        headers = self._signed_webhook_headers(raw_body, "test-webhook-secret")

        first_response = self.client.generic(
            "POST",
            "/api/agents/rebuild-webhook/",
            data=raw_body,
            content_type="application/json",
            **headers,
        )
        second_response = self.client.generic(
            "POST",
            "/api/agents/rebuild-webhook/",
            data=raw_body,
            content_type="application/json",
            **headers,
        )

        self.assertEqual(first_response.status_code, status.HTTP_200_OK)
        self.assertEqual(second_response.status_code, status.HTTP_200_OK)
        self.assertFalse(first_response.json()["idempotent_replay"])
        self.assertTrue(second_response.json()["idempotent_replay"])
        self.assertEqual(second_response.json()["documents_processed"], 1)
        self.assertEqual(second_response.json()["embedding_count"], 1)
        self.assertEqual(
            EmbeddingRebuildAuditLog.objects.filter(
                agent=self.agent,
                idempotency_key="webhook-event-repeat",
            ).count(),
            1,
        )
        prepare_embeddings.assert_called_once()
        replace_embeddings.assert_called_once()


class FeedbackAndMetricsTests(APITestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username="metrics-user", password="password123"
        )
        self.other_user = get_user_model().objects.create_user(
            username="other-user", password="password123"
        )
        self.agent_a = Agent.objects.create(name="Metrics Agent A", owner=self.user)
        self.agent_b = Agent.objects.create(name="Metrics Agent B", owner=self.user)
        self.agent_other = Agent.objects.create(name="Other Agent", owner=self.other_user)

    def _login(self, username="metrics-user", password="password123"):
        response = self.client.post(
            reverse("token_obtain_pair"),
            {"username": username, "password": password},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {response.data['access']}")

    def test_feedback_endpoint_creates_or_updates_feedback_for_query_log(self):
        self._login()
        query_log = QueryLog.objects.create(
            owner=self.user,
            agent=self.agent_a,
            query_text="How fresh is the index?",
            retrieved_document_ids=["doc-1"],
            output_text="It is fresh.",
            latency_ms=85,
            model_name="mock-model",
            token_usage={},
            success=True,
            error_message=None,
            trace_id="trace-1",
        )

        create_response = self.client.post(
            f"/api/queries/{query_log.id}/feedback/",
            {"rating": "thumbs_up", "comment": "Helpful answer."},
            format="json",
        )

        self.assertEqual(create_response.status_code, status.HTTP_200_OK)
        self.assertEqual(create_response.data["rating"], "thumbs_up")
        self.assertEqual(create_response.data["comment"], "Helpful answer.")
        self.assertIn("why_feedback", create_response.data)
        self.assertEqual(QueryFeedback.objects.filter(query_log=query_log).count(), 1)

        update_response = self.client.post(
            f"/api/queries/{query_log.id}/feedback/",
            {"rating": "thumbs_down", "comment": "Grounding was weak."},
            format="json",
        )

        self.assertEqual(update_response.status_code, status.HTTP_200_OK)
        feedback = QueryFeedback.objects.get(query_log=query_log)
        self.assertEqual(feedback.rating, "thumbs_down")
        self.assertEqual(feedback.comment, "Grounding was weak.")
        self.assertEqual(QueryFeedback.objects.filter(query_log=query_log).count(), 1)

    def test_feedback_endpoint_preserves_owner_isolation(self):
        self._login(username="other-user")
        query_log = QueryLog.objects.create(
            owner=self.user,
            agent=self.agent_a,
            query_text="Private query",
            retrieved_document_ids=[],
            output_text="Private answer",
            latency_ms=90,
            model_name="mock-model",
            token_usage={},
            success=True,
            error_message=None,
            trace_id="trace-private",
        )

        response = self.client.post(
            f"/api/queries/{query_log.id}/feedback/",
            {"rating": "thumbs_up"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_agent_metrics_endpoint_aggregates_queries_rebuilds_and_feedback(self):
        self._login()

        log_a1 = QueryLog.objects.create(
            owner=self.user,
            agent=self.agent_a,
            query_text="Question A1",
            retrieved_document_ids=["doc-a1"],
            output_text="Answer A1",
            latency_ms=100,
            model_name="mock-model",
            token_usage={},
            success=True,
            error_message=None,
            trace_id="trace-a1",
        )
        log_a2 = QueryLog.objects.create(
            owner=self.user,
            agent=self.agent_a,
            query_text="Question A2",
            retrieved_document_ids=["doc-a2"],
            output_text="Answer A2",
            latency_ms=300,
            model_name="mock-model",
            token_usage={},
            success=True,
            error_message=None,
            trace_id="trace-a2",
        )
        log_b1 = QueryLog.objects.create(
            owner=self.user,
            agent=self.agent_b,
            query_text="Question B1",
            retrieved_document_ids=["doc-b1"],
            output_text="Answer B1",
            latency_ms=200,
            model_name="mock-model",
            token_usage={},
            success=True,
            error_message=None,
            trace_id="trace-b1",
        )
        QueryLog.objects.create(
            owner=self.other_user,
            agent=self.agent_other,
            query_text="Other question",
            retrieved_document_ids=[],
            output_text="Other answer",
            latency_ms=999,
            model_name="mock-model",
            token_usage={},
            success=True,
            error_message=None,
            trace_id="trace-other",
        )

        QueryFeedback.objects.create(owner=self.user, query_log=log_a1, rating="thumbs_up", comment="Good")
        QueryFeedback.objects.create(owner=self.user, query_log=log_a2, rating="thumbs_down", comment="Bad")
        QueryFeedback.objects.create(owner=self.user, query_log=log_b1, rating="thumbs_up", comment="")

        EmbeddingRebuildAuditLog.objects.create(
            owner=self.user,
            agent=self.agent_a,
            trigger_source=EmbeddingRebuildAuditLog.TriggerSource.MANUAL,
            status=EmbeddingRebuildAuditLog.Status.SUCCEEDED,
            started_at=log_a1.created_at,
            completed_at=log_a1.created_at,
            document_count=1,
            embedding_count=2,
        )
        EmbeddingRebuildAuditLog.objects.create(
            owner=self.user,
            agent=self.agent_a,
            trigger_source=EmbeddingRebuildAuditLog.TriggerSource.AUTOMATION,
            status=EmbeddingRebuildAuditLog.Status.SUCCEEDED,
            started_at=log_a2.created_at,
            completed_at=log_a2.created_at,
            document_count=1,
            embedding_count=2,
        )
        EmbeddingRebuildAuditLog.objects.create(
            owner=self.user,
            agent=self.agent_b,
            trigger_source=EmbeddingRebuildAuditLog.TriggerSource.MANUAL,
            status=EmbeddingRebuildAuditLog.Status.SUCCEEDED,
            started_at=log_b1.created_at,
            completed_at=log_b1.created_at,
            document_count=1,
            embedding_count=1,
        )

        response = self.client.get("/api/metrics/agents/")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        payload = response.json()
        self.assertEqual(payload["summary"]["agent_count"], 2)
        self.assertEqual(payload["summary"]["total_queries"], 3)
        self.assertEqual(payload["summary"]["total_rebuilds"], 3)
        self.assertEqual(payload["summary"]["total_feedback"], 3)
        self.assertIn("why_observability", payload)

        metrics_by_agent = {item["agent_name"]: item for item in payload["agents"]}
        self.assertEqual(metrics_by_agent["Metrics Agent A"]["total_queries"], 2)
        self.assertEqual(metrics_by_agent["Metrics Agent A"]["average_latency_ms"], 200.0)
        self.assertEqual(metrics_by_agent["Metrics Agent A"]["rebuild_count"], 2)
        self.assertEqual(metrics_by_agent["Metrics Agent A"]["feedback_counts"]["thumbs_up"], 1)
        self.assertEqual(metrics_by_agent["Metrics Agent A"]["feedback_counts"]["thumbs_down"], 1)
        self.assertEqual(metrics_by_agent["Metrics Agent B"]["total_queries"], 1)
        self.assertEqual(metrics_by_agent["Metrics Agent B"]["average_latency_ms"], 200.0)
        self.assertEqual(metrics_by_agent["Metrics Agent B"]["feedback_counts"]["total"], 1)


class QueryExecutionTests(APITestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username="query-user", password="password123"
        )
        self.agent = Agent.objects.create(name="Query Agent", owner=self.user)
        self.raw_key = self.agent.generate_api_key()

    def _post_query(self, payload):
        return self.client.post(
            "/api/query/",
            payload,
            format="json",
            HTTP_X_AGENT_KEY=self.raw_key,
        )

    def test_secure_query_logs_graceful_no_context_results(self):
        runtime_payload = {
            "mode": "rag_generation",
            "result": {
                "status": "no_context",
                "answer": "No evidence available yet.",
                "retrieved_chunks": [],
                "generation": {"model": "llama3.2", "done": False},
                "latency": {"total_ms": 14},
                "error": {"detail": "No indexed chunks were retrieved for this query."},
            },
        }

        class FakeResponse:
            def __enter__(self):
                return self

            def __exit__(self, exc_type, exc, tb):
                return False

            def read(self):
                return json.dumps(runtime_payload).encode("utf-8")

        with patch("agents.views_query.urllib_request.urlopen", return_value=FakeResponse()):
            response = self._post_query({"query": "What is the PTO policy?", "top_k": 3})

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        query_log = QueryLog.objects.get(id=response.data["query_log_id"])
        self.assertFalse(query_log.success)
        self.assertEqual(query_log.error_message, "No indexed chunks were retrieved for this query.")

    def test_secure_query_logs_runtime_outage(self):
        with patch("agents.views_query.urllib_request.urlopen", side_effect=Exception("connection refused")):
            response = self._post_query({"query": "hello"})

        self.assertEqual(response.status_code, status.HTTP_503_SERVICE_UNAVAILABLE)
        self.assertIn("Unable to reach runtime query service", response.data["detail"])
        query_log = QueryLog.objects.get(id=response.data["query_log_id"])
        self.assertFalse(query_log.success)
        self.assertIn("connection refused", query_log.error_message)


class DemoSeedCommandTests(APITestCase):
    @patch("agents.management.commands.seed_demo_data.EmbeddingRebuildService.rebuild_agent_embeddings")
    @patch("agents.management.commands.seed_demo_data.DocumentProcessor.process")
    @patch("agents.management.commands.seed_demo_data.upload_document_to_s3")
    def test_seed_demo_data_creates_agents_documents_and_demo_activity(
        self,
        upload_document_to_s3,
        process_document,
        rebuild_agent_embeddings,
    ):
        upload_document_to_s3.side_effect = lambda agent_id, document_id, uploaded_file: (
            "docs-bucket",
            f"agent-{agent_id}/documents/{document_id}-{uploaded_file.name}",
            f"s3://docs-bucket/agent-{agent_id}/documents/{document_id}-{uploaded_file.name}",
        )

        def process_side_effect(document):
            document.status = Document.Status.EMBEDDED
            document.chunk_count = 1
            document.embedding_model = "sentence-transformers/all-MiniLM-L6-v2"
            document.embedding_dimension = 3
            document.processing_error = None
            document.save(
                update_fields=[
                    "status",
                    "chunk_count",
                    "embedding_model",
                    "embedding_dimension",
                    "processing_error",
                    "updated_at",
                ]
            )
            return {"status": "embedded"}

        process_document.side_effect = process_side_effect
        rebuild_agent_embeddings.return_value = {"status": "ok", "message": "done"}

        call_command("seed_demo_data", username="demo_user", password="DemoPass123!", reset=True)

        user = get_user_model().objects.get(username="demo_user")
        self.assertEqual(Agent.objects.filter(owner=user, name__startswith="Demo - ").count(), 2)
        self.assertEqual(Document.objects.filter(owner=user).count(), 4)
        self.assertEqual(QueryLog.objects.filter(owner=user).count(), 2)
        self.assertEqual(QueryFeedback.objects.filter(owner=user).count(), 2)


class ChunkingUtilityTests(APITestCase):
    def test_chunker_builds_overlapping_semantic_chunks(self):
        paragraphs = []
        for index in range(1, 13):
            words = " ".join(f"topic{index}_word{word}" for word in range(60))
            paragraphs.append(f"Paragraph {index}. {words}.")

        text = "\n\n".join(paragraphs)
        chunks = DocumentChunker().chunk_text(text)

        self.assertEqual(len(chunks), 2)
        self.assertLessEqual(chunks[0].token_count, 500)
        self.assertGreaterEqual(chunks[1].overlap_tokens, 100)
        self.assertIn("Paragraph 7.", chunks[0].text)
        self.assertIn("Paragraph 6.", chunks[1].text)
        self.assertIn("Paragraph 12.", chunks[1].text)


class EmbeddingUtilityTests(APITestCase):
    def test_embedding_service_returns_vectors_with_chunk_metadata(self):
        class FakeEmbeddingModel:
            def encode(self, texts, convert_to_numpy=False, show_progress_bar=False):
                return [[index + 0.5, len(text.split())] for index, text in enumerate(texts)]

        chunks = [
            chunk
            for chunk in DocumentChunker().chunk_text(
                "Alpha sentence one. Alpha sentence two.\n\nBeta sentence one. Beta sentence two."
            )
        ]

        embeddings = EmbeddingService(
            model_name="local-testing-model",
            model=FakeEmbeddingModel(),
        ).embed_chunks(chunks)

        self.assertEqual(len(embeddings), len(chunks))
        self.assertEqual(embeddings[0].model_name, "local-testing-model")
        self.assertEqual(embeddings[0].dimension, 2)
        self.assertEqual(
            embeddings[0].to_dict(include_text=False)["source_unit_start"],
            chunks[0].source_unit_start,
        )


class VectorStoreInterfaceTests(APITestCase):
    def _workspace_temp_dir(self, prefix: str) -> Path:
        path = Path.cwd() / f"{prefix}-{uuid4().hex}"
        path.mkdir(parents=True, exist_ok=False)
        self.addCleanup(shutil.rmtree, path, ignore_errors=True)
        return path

    def test_local_vector_store_keeps_agent_isolation_and_metadata(self):
        tmp_dir = self._workspace_temp_dir("vector-store-keep")
        store = LocalFileVectorStore(base_path=tmp_dir)
        record_a = ChunkEmbeddingRecord(
            agent_id="agent-a",
            document_id="doc-1",
            chunk_index=0,
            chunk_text="alpha chunk",
            embedding=[0.1, 0.2],
            token_count=42,
            overlap_tokens=10,
            source_unit_start=0,
            source_unit_end=1,
            model_name="local-model",
            embedding_dimension=2,
        )
        record_b = ChunkEmbeddingRecord(
            agent_id="agent-b",
            document_id="doc-2",
            chunk_index=3,
            chunk_text="beta chunk",
            embedding=[0.9, 0.8],
            token_count=39,
            overlap_tokens=10,
            source_unit_start=2,
            source_unit_end=4,
            model_name="local-model",
            embedding_dimension=2,
        )

        result_a = store.upsert_embeddings("agent-a", [record_a])
        result_b = store.upsert_embeddings("agent-b", [record_b])

        self.assertEqual(Path(result_a["index_path"]).parent.name, "agent-agent-a")
        self.assertEqual(Path(result_a["index_path"]).name, "embeddings.jsonl")
        self.assertEqual(Path(result_b["index_path"]).parent.name, "agent-agent-b")
        self.assertEqual(Path(result_b["index_path"]).name, "embeddings.jsonl")

        with open(result_a["index_path"], encoding="utf-8") as f_a:
            line_a = f_a.readline()
        with open(result_b["index_path"], encoding="utf-8") as f_b:
            line_b = f_b.readline()

        self.assertIn('"agent_id": "agent-a"', line_a)
        self.assertIn('"document_id": "doc-1"', line_a)
        self.assertIn('"chunk_text": "alpha chunk"', line_a)
        self.assertIn('"chunk_index": 0', line_a)

        self.assertIn('"agent_id": "agent-b"', line_b)
        self.assertIn('"document_id": "doc-2"', line_b)
        self.assertIn('"chunk_text": "beta chunk"', line_b)
        self.assertIn('"chunk_index": 3', line_b)

    def test_local_vector_store_replace_embeddings_overwrites_previous_index(self):
        tmp_dir = self._workspace_temp_dir("vector-store-replace")
        store = LocalFileVectorStore(base_path=tmp_dir)
        original = ChunkEmbeddingRecord(
            agent_id="agent-a",
            document_id="doc-1",
            chunk_index=0,
            chunk_text="stale chunk",
            embedding=[0.1, 0.2],
            token_count=42,
            overlap_tokens=10,
            source_unit_start=0,
            source_unit_end=1,
            model_name="local-model",
            embedding_dimension=2,
        )
        refreshed = ChunkEmbeddingRecord(
            agent_id="agent-a",
            document_id="doc-2",
            chunk_index=1,
            chunk_text="fresh chunk",
            embedding=[0.3, 0.4],
            token_count=43,
            overlap_tokens=8,
            source_unit_start=1,
            source_unit_end=2,
            model_name="local-model",
            embedding_dimension=2,
        )

        store.upsert_embeddings("agent-a", [original])
        result = store.replace_embeddings("agent-a", [refreshed])

        self.assertEqual(result["operation"], "replace")
        with open(result["index_path"], encoding="utf-8") as handle:
            lines = handle.readlines()

        self.assertEqual(len(lines), 1)
        self.assertIn('"document_id": "doc-2"', lines[0])
        self.assertNotIn("doc-1", lines[0])

    def test_chroma_vector_store_uses_collection_per_agent(self):
        class FakeCollection:
            def __init__(self, name):
                self.name = name
                self.upserts = []

            def upsert(self, ids, documents, embeddings, metadatas):
                self.upserts.append(
                    {
                        "ids": ids,
                        "documents": documents,
                        "embeddings": embeddings,
                        "metadatas": metadatas,
                    }
                )

        class FakeClient:
            def __init__(self):
                self.collections = {}
                self.deleted = []

            def get_or_create_collection(self, name, metadata=None):
                if name not in self.collections:
                    self.collections[name] = FakeCollection(name=name)
                return self.collections[name]

            def delete_collection(self, name):
                self.deleted.append(name)
                self.collections.pop(name, None)

        client = FakeClient()
        store = ChromaVectorStore(client=client)
        record = ChunkEmbeddingRecord(
            agent_id="agent-a",
            document_id="doc-1",
            chunk_index=0,
            chunk_text="alpha chunk",
            embedding=[0.1, 0.2],
            token_count=42,
            overlap_tokens=10,
            source_unit_start=0,
            source_unit_end=1,
            model_name="local-model",
            embedding_dimension=2,
        )

        result_a = store.upsert_embeddings("agent-a", [record])
        result_b = store.upsert_embeddings("agent-b", [record])

        self.assertEqual(result_a["collection_name"], "agent-agent-a")
        self.assertEqual(result_b["collection_name"], "agent-agent-b")
        self.assertNotEqual(result_a["collection_name"], result_b["collection_name"])
        self.assertIn("agent-agent-a", client.collections)
        self.assertIn("agent-agent-b", client.collections)

    def test_chroma_vector_store_replace_embeddings_recreates_collection(self):
        class FakeCollection:
            def __init__(self, name):
                self.name = name
                self.upserts = []

            def upsert(self, ids, documents, embeddings, metadatas):
                self.upserts.append(
                    {
                        "ids": ids,
                        "documents": documents,
                        "embeddings": embeddings,
                        "metadatas": metadatas,
                    }
                )

        class FakeClient:
            def __init__(self):
                self.collections = {}
                self.deleted = []

            def get_or_create_collection(self, name, metadata=None):
                if name not in self.collections:
                    self.collections[name] = FakeCollection(name=name)
                return self.collections[name]

            def delete_collection(self, name):
                self.deleted.append(name)
                self.collections.pop(name, None)

        client = FakeClient()
        store = ChromaVectorStore(client=client)
        record = ChunkEmbeddingRecord(
            agent_id="agent-a",
            document_id="doc-2",
            chunk_index=1,
            chunk_text="fresh chunk",
            embedding=[0.3, 0.4],
            token_count=43,
            overlap_tokens=8,
            source_unit_start=1,
            source_unit_end=2,
            model_name="local-model",
            embedding_dimension=2,
        )

        result = store.replace_embeddings("agent-a", [record])

        self.assertEqual(result["operation"], "replace")
        self.assertIn("agent-agent-a", client.deleted)
        self.assertIn("agent-agent-a", client.collections)
