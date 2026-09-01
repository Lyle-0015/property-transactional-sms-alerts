from __future__ import annotations

from typing import Any

from property_alert_service import (
    InspectionReminder,
    MaintenanceRequest,
    TenantDocument,
    dispatch_alert,
)


class RecordingSms:
    def __init__(self) -> None:
        self.calls: list[dict[str, str]] = []

    def send(self, *, to: str, body: str) -> dict[str, Any]:
        self.calls.append({"to": to, "body": body})
        return {"message_id": "msg_test_2048"}


class RecordingInfrai:
    def __init__(self) -> None:
        self.sms = RecordingSms()


def test_routine_maintenance_is_kept_in_the_queue_without_sms() -> None:
    gateway = RecordingInfrai()
    event = MaintenanceRequest(
        kind="maintenance",
        request_id="MR-100",
        tenant_phone="+15550000001",
        property_name="Maple Court",
        issue="Loose cabinet handle",
        priority="routine",
    )

    result = dispatch_alert(event, gateway)  # type: ignore[arg-type]

    assert result.outcome == "skipped"
    assert result.reason == "routine maintenance stays in the work queue"
    assert gateway.sms.calls == []


def test_ready_document_sends_a_domain_shaped_message() -> None:
    gateway = RecordingInfrai()
    event = TenantDocument(
        kind="tenant_document",
        document_id="DOC-42",
        tenant_phone="+15550000002",
        property_name="Maple Court",
        document_name="Lease renewal",
        status="ready",
    )

    result = dispatch_alert(event, gateway)  # type: ignore[arg-type]

    assert result.outcome == "sent"
    assert result.message_id == "msg_test_2048"
    assert gateway.sms.calls == [
        {
            "to": "+15550000002",
            "body": "Maple Court: Lease renewal (DOC-42) is ready in your tenant portal.",
        }
    ]


def test_distant_inspection_waits_for_the_reminder_window() -> None:
    gateway = RecordingInfrai()
    event = InspectionReminder(
        kind="inspection",
        inspection_id="INSP-9",
        tenant_phone="+15550000003",
        property_name="Maple Court",
        scheduled_date="2026-08-25",
        days_until=6,
    )

    result = dispatch_alert(event, gateway)  # type: ignore[arg-type]

    assert result.outcome == "skipped"
    assert gateway.sms.calls == []
