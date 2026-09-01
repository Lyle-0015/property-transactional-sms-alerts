from __future__ import annotations

from typing import Annotated, Literal, Union

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from infrai_sms import Infrai, InfraiError


class MaintenanceRequest(BaseModel):
    kind: Literal["maintenance"]
    request_id: str
    tenant_phone: str
    property_name: str
    issue: str
    priority: Literal["routine", "urgent", "emergency"]


class TenantDocument(BaseModel):
    kind: Literal["tenant_document"]
    document_id: str
    tenant_phone: str
    property_name: str
    document_name: str
    status: Literal["processing", "ready"]


class InspectionReminder(BaseModel):
    kind: Literal["inspection"]
    inspection_id: str
    tenant_phone: str
    property_name: str
    scheduled_date: str
    days_until: int = Field(ge=0)


PropertyEvent = Annotated[
    Union[MaintenanceRequest, TenantDocument, InspectionReminder],
    Field(discriminator="kind"),
]


class AlertDecision(BaseModel):
    should_send: bool
    reason: str
    phone: str
    message: str | None = None


class AlertResult(BaseModel):
    outcome: Literal["sent", "skipped"]
    reason: str
    message_id: str | None = None


def decide_alert(event: PropertyEvent) -> AlertDecision:
    if isinstance(event, MaintenanceRequest):
        if event.priority == "routine":
            return AlertDecision(
                should_send=False,
                reason="routine maintenance stays in the work queue",
                phone=event.tenant_phone,
            )
        return AlertDecision(
            should_send=True,
            reason=f"{event.priority} maintenance requires a tenant alert",
            phone=event.tenant_phone,
            message=(
                f"{event.property_name}: maintenance request {event.request_id} "
                f"is marked {event.priority}. Issue: {event.issue}."
            ),
        )

    if isinstance(event, TenantDocument):
        if event.status == "processing":
            return AlertDecision(
                should_send=False,
                reason="document is still processing",
                phone=event.tenant_phone,
            )
        return AlertDecision(
            should_send=True,
            reason="tenant document is ready",
            phone=event.tenant_phone,
            message=(
                f"{event.property_name}: {event.document_name} "
                f"({event.document_id}) is ready in your tenant portal."
            ),
        )

    if event.days_until > 2:
        return AlertDecision(
            should_send=False,
            reason="inspection is outside the two-day reminder window",
            phone=event.tenant_phone,
        )
    return AlertDecision(
        should_send=True,
        reason="inspection is inside the two-day reminder window",
        phone=event.tenant_phone,
        message=(
            f"{event.property_name}: inspection {event.inspection_id} is scheduled "
            f"for {event.scheduled_date}."
        ),
    )


def dispatch_alert(event: PropertyEvent, infrai: Infrai) -> AlertResult:
    decision = decide_alert(event)
    if not decision.should_send or decision.message is None:
        return AlertResult(outcome="skipped", reason=decision.reason)

    data = infrai.sms.send(to=decision.phone, body=decision.message)
    return AlertResult(
        outcome="sent",
        reason=decision.reason,
        message_id=str(data["message_id"]),
    )


app = FastAPI(title="Property transactional SMS alerts")


@app.post("/alerts", response_model=AlertResult)
def create_alert(event: PropertyEvent) -> AlertResult:
    try:
        return dispatch_alert(event, Infrai.from_environment())
    except InfraiError as exc:
        caller_status = exc.status_code if 400 <= exc.status_code < 500 else 502
        raise HTTPException(
            status_code=caller_status,
            detail={"code": exc.code, "error": exc.details},
        ) from exc

