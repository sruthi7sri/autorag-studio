from __future__ import annotations

import hashlib
from pathlib import Path

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management.base import BaseCommand, CommandError

from agents.models import Agent, Document, QueryFeedback, QueryLog
from agents.services.document_processing import DocumentProcessor
from agents.services.embedding_rebuild import EmbeddingRebuildService
from agents.services.storage import upload_document_to_s3


DEMO_AGENT_PREFIX = "Demo - "


class Command(BaseCommand):
    help = "Seed repeatable demo agents, documents, rebuild logs, and sample query activity."

    def add_arguments(self, parser):
        parser.add_argument("--username", default="demo_operator")
        parser.add_argument("--password", default="DemoPass123!")
        parser.add_argument("--reset", action="store_true")

    def handle(self, *args, **options):
        username = options["username"]
        password = options["password"]
        reset = options["reset"]

        user = self._get_or_create_user(username=username, password=password)
        if reset:
            self._reset_demo_agents(user)

        dataset = self._dataset()
        processor = DocumentProcessor()
        rebuild_service = EmbeddingRebuildService(processor=processor)

        seeded_agents = []
        for agent_spec in dataset:
            agent = self._get_or_create_agent(user=user, agent_spec=agent_spec)
            self._clear_agent_data(agent)

            for document_name in agent_spec["documents"]:
                document = self._create_demo_document(
                    user=user,
                    agent=agent,
                    document_path=self._demo_data_dir() / document_name,
                )
                result = processor.process(document)
                if document.status != Document.Status.EMBEDDED:
                    raise CommandError(
                        f"Demo document {document.title} failed to process: {document.processing_error or result}"
                    )

            rebuild_result = rebuild_service.rebuild_agent_embeddings(
                agent=agent,
                owner=user,
                trigger_source="manual",
            )
            if rebuild_result.get("status") == "failed":
                raise CommandError(
                    f"Embedding rebuild failed for {agent.name}: {rebuild_result.get('message')}"
                )

            self._seed_query_activity(user=user, agent=agent, agent_spec=agent_spec)
            raw_key = agent.generate_api_key()
            seeded_agents.append((agent, raw_key))

        self.stdout.write(self.style.SUCCESS("Demo seed complete."))
        self.stdout.write(f"Username: {username}")
        self.stdout.write(f"Password: {password}")
        for agent, raw_key in seeded_agents:
            self.stdout.write(f"- {agent.name}: {agent.id}")
            self.stdout.write(f"  API key: {raw_key}")

        self.stdout.write(
            "Why demo reproducibility matters: repeatable sample data helps you reset the platform quickly, "
            "avoid awkward empty states during interviews, and verify the same end-to-end behavior every time."
        )

    def _get_or_create_user(self, *, username: str, password: str):
        user_model = get_user_model()
        user, created = user_model.objects.get_or_create(
            username=username,
            defaults={
                "email": f"{username}@example.com",
            },
        )
        if created:
            user.set_password(password)
            user.save(update_fields=["password"])
        return user

    def _reset_demo_agents(self, user) -> None:
        Agent.objects.filter(owner=user, name__startswith=DEMO_AGENT_PREFIX).delete()

    def _get_or_create_agent(self, *, user, agent_spec: dict[str, object]) -> Agent:
        agent, _ = Agent.objects.get_or_create(
            owner=user,
            name=agent_spec["name"],
            defaults={
                "description": agent_spec["description"],
                "visibility": Agent.Visibility.PRIVATE,
                "safety_level": Agent.SafetyLevel.MED,
                "allowed_tools": ["retrieval", "generation", "history"],
                "data_access_tags": ["demo", "week4"],
            },
        )
        agent.description = agent_spec["description"]
        agent.visibility = Agent.Visibility.PRIVATE
        agent.safety_level = Agent.SafetyLevel.MED
        agent.allowed_tools = ["retrieval", "generation", "history"]
        agent.data_access_tags = ["demo", "week4"]
        agent.save(
            update_fields=[
                "description",
                "visibility",
                "safety_level",
                "allowed_tools",
                "data_access_tags",
                "updated_at",
            ]
        )
        return agent

    def _clear_agent_data(self, agent: Agent) -> None:
        agent.query_logs.all().delete()
        agent.embedding_rebuild_logs.all().delete()
        agent.documents.all().delete()

    def _create_demo_document(self, *, user, agent: Agent, document_path: Path) -> Document:
        if not document_path.exists():
            raise CommandError(f"Demo document is missing: {document_path}")

        payload = document_path.read_bytes()
        uploaded = SimpleUploadedFile(
            document_path.name,
            payload,
            content_type="text/plain",
        )
        document = Document.objects.create(
            owner=user,
            agent=agent,
            title=document_path.stem.replace("_", " ").title(),
            status=Document.Status.UPLOADED,
            content_hash=hashlib.sha256(payload).hexdigest(),
            mime_type="text/plain",
            size_bytes=len(payload),
            file=f"pending/{document_path.name}",
        )

        bucket, key, _ = upload_document_to_s3(
            agent_id=str(agent.id),
            document_id=str(document.id),
            uploaded_file=uploaded,
        )
        document.file = f"{bucket}/{key}"
        document.save(update_fields=["file", "updated_at"])
        return document

    def _seed_query_activity(self, *, user, agent: Agent, agent_spec: dict[str, object]) -> None:
        query_log = QueryLog.objects.create(
            owner=user,
            agent=agent,
            query_text=agent_spec["query_text"],
            retrieved_document_ids=[
                str(document_id)
                for document_id in agent.documents.order_by("created_at").values_list("id", flat=True)
            ],
            output_text=agent_spec["output_text"],
            latency_ms=agent_spec["latency_ms"],
            model_name="llama3.2",
            token_usage={"prompt_eval_count": 128, "eval_count": 92},
            success=True,
            error_message=None,
            trace_id=f"demo-{agent.id}",
        )
        QueryFeedback.objects.update_or_create(
            query_log=query_log,
            defaults={
                "owner": user,
                "rating": agent_spec["feedback_rating"],
                "comment": agent_spec["feedback_comment"],
            },
        )

    def _demo_data_dir(self) -> Path:
        return Path(__file__).resolve().parents[3] / "demo_data"

    def _dataset(self) -> list[dict[str, object]]:
        return [
            {
                "name": f"{DEMO_AGENT_PREFIX}People Ops Assistant",
                "description": (
                    "Answers HR and policy questions from a seeded employee handbook and onboarding checklist."
                ),
                "documents": [
                    "employee_handbook.txt",
                    "onboarding_checklist.txt",
                ],
                "query_text": "What is the PTO carryover policy?",
                "output_text": (
                    "Employees can carry over up to 5 PTO days into the next quarter, and managers must approve "
                    "exceptions for anything above that cap."
                ),
                "latency_ms": 184,
                "feedback_rating": QueryFeedback.Rating.THUMBS_UP,
                "feedback_comment": "Helpful grounded answer.",
            },
            {
                "name": f"{DEMO_AGENT_PREFIX}Incident Response Copilot",
                "description": (
                    "Guides responders using a seeded incident runbook and service escalation matrix."
                ),
                "documents": [
                    "incident_runbook.txt",
                    "service_escalation_matrix.txt",
                ],
                "query_text": "What should happen in the first 15 minutes of a Sev-1 incident?",
                "output_text": (
                    "The incident commander should acknowledge the page, open the war room, assign comms ownership, "
                    "and post the first customer-facing update within 15 minutes."
                ),
                "latency_ms": 231,
                "feedback_rating": QueryFeedback.Rating.THUMBS_UP,
                "feedback_comment": "Good demo answer with clear evidence.",
            },
        ]
