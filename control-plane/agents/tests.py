from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from .models import Agent, Document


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

    @patch("agents.serializers.upload_document_to_s3")
    def test_document_upload_stays_uploaded_after_s3_persist(self, upload_document_to_s3):
        upload_document_to_s3.return_value = (
            "docs-bucket",
            "agent-123/documents/test.txt",
            "s3://docs-bucket/agent-123/documents/test.txt",
        )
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

    @patch("agents.services.document_processing.download_document_from_s3")
    def test_processing_endpoint_extracts_and_normalizes_text(self, download_document_from_s3):
        download_document_from_s3.return_value = (
            b"  First line  \r\n\r\nSecond\t\tline  \r\n\r\n\r\nThird line  ",
            "docs-bucket",
            "agent-123/documents/test.txt",
        )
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
        self.assertEqual(document.status, Document.Status.PROCESSING)
        self.assertEqual(document.extracted_text, "First line\n\nSecond line\n\nThird line")
        self.assertIsNotNone(document.text_extracted_at)
        self.assertIsNone(document.processing_error)
        self.assertTrue(response.data["ready_for_embedding"])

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
