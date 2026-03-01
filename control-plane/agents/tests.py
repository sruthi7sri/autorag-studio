from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

# Create your tests here.
from .models import Agent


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