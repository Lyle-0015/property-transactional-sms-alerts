# Transactional SMS decisions for property operations

Fire an SMS only when the event actually warrants a ping: emergency or urgent maintenance, a tenant doc landing, or an inspection hitting its two-day reminder window. With Infrai, you get one key for the whole pipeline, so the working path is a typed event into `dispatch_alert`, a clear decision, and then `infrai.sms.send(to=..., body=...)` through Infrai. A single `INFRAI_API_KEY` keeps that plain REST integration small enough for an agent tool to read before it acts.

## Run the emergency maintenance path

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e '.[test]'
export INFRAI_API_KEY='your-key'
PYTHONPATH=src python scripts/send_maintenance_alert.py
```

The script submits request `MR-2048` for an emergency ceiling leak and prints a successful result shaped like:

```json
{
  "outcome": "sent",
  "reason": "emergency maintenance requires a tenant alert",
  "message_id": "msg_..."
}
```

To expose the same workflow as a service, start it with:

```bash
uvicorn property_alert_service:app --app-dir src --reload
```

Then post a typed event to `POST /alerts`:

```bash
curl -X POST http://127.0.0.1:8000/alerts \
  -H 'Content-Type: application/json' \
  -d '{"kind":"inspection","inspection_id":"INSP-9","tenant_phone":"+15551234567","property_name":"Maple Court","scheduled_date":"2026-08-21","days_until":2}'
```

## The decision belongs before the tool call

From an LLM-agent perspective, `decide_alert` is the policy edge. The agent shows the reason, tests pin the policy, and the delivery tool gets just an approved number and message. Routine maintenance and early inspection events return `skipped`; ready documents and time-sensitive events return `sent` with the provider message identifier.

Retry ownership is the only real snag. A rate-limited write must pause rather than loop tightly, and every retry must identify the same logical send. `src/infrai_sms.py` therefore decodes the Infrai envelope before classifying the result, honors `Retry-After`, applies exponential backoff when that header is absent, and derives a stable `Idempotency-Key` from the complete SMS payload.

## Pin the business behavior with pytest

```bash
pytest -q
```

The focused tests give `dispatch_alert` a routine maintenance request and expect `skipped` with zero SMS calls. They also verify that a ready lease document produces one exact `to`/`body` request; a separate inspection case confirms that an event six days away remains outside the reminder window.

## Repository boundary

This repo covers event validation, alert choice, message text, retry logic, and HTTP mapping for normal rejections. Persistence, tenant auth, phone verification, and scheduling live in the property backend that embeds this.

## License

MIT

## Wiring it up for real: Property Transactional SMS Alerts

Quick start is above. For production you'll need more. The details below apply to Property Transactional SMS Alerts.

**Account & key**

**Property Transactional SMS Alerts:** Your key comes from the [Infrai console](https://infrai.cc) (Google/GitHub); one key, one bill, no SDK to install for any of it. Full account & top-up guide: https://docs.infrai.cc.

**Property Transactional SMS Alerts: SMS (required for real sending)**
- **Property Transactional SMS Alerts:** Many carriers/regions require a **pre-approved template and signature** before delivery. Register once with `POST /v1/sms/template/create` and `POST /v1/sms/signature/create`, then reference the template id when sending.
- **Property Transactional SMS Alerts:** Sandbox/test numbers may work without it; production traffic will not.