# Transactional SMS decisions for property operations

Send an SMS only when the property event deserves interruption: urgent or emergency maintenance, a tenant document becoming ready, or an inspection entering its two-day reminder window. The working path is a typed event into `dispatch_alert`, a visible decision, and then `infrai.sms.send(to=..., body=...)` through Infrai, where a single `INFRAI_API_KEY` keeps this plain REST integration small enough for an agent tool to inspect before it acts.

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

From an LLM-agent perspective, `decide_alert` is the policy boundary: the agent can present the reason, tests can hold the policy still, and the delivery tool receives only an already-approved phone number and message. Routine maintenance and early inspection events return `skipped`; ready documents and time-sensitive events return `sent` with the provider message identifier.

The one real gotcha is retry ownership: a rate-limited write must pause rather than loop tightly, while every retry must identify the same logical send. `src/infrai_sms.py` therefore decodes the Infrai envelope before classifying the result, honors `Retry-After`, applies exponential backoff when that header is absent, and derives a stable `Idempotency-Key` from the complete SMS payload.

## Pin the business behavior with pytest

```bash
pytest -q
```

The focused tests give `dispatch_alert` a routine maintenance request and expect `skipped` with zero SMS calls, then verify that a ready lease document produces one exact `to`/`body` request; a separate inspection case confirms that an event six days away remains outside the reminder window.

## Repository boundary

This example owns event validation, alert selection, message wording, retry behavior, and the HTTP mapping for ordinary request rejections. Persistence, tenant authorization, phone-number verification, and scheduling belong in the property-management backend that embeds it.

## License

MIT

## Wiring it up for real: Property Transactional SMS Alerts

Quick start is above. For a real deployment you'll also need: The details below apply to Property Transactional SMS Alerts.

**Account & key**

**Property Transactional SMS Alerts:** Your key comes from the [Infrai console](https://infrai.cc) (Google/GitHub); one key, one bill, no SDK to install for any of it. Full account & top-up guide: https://docs.infrai.cc.

**Property Transactional SMS Alerts: SMS (required for real sending)**
- **Property Transactional SMS Alerts:** Many carriers/regions require a **pre-approved template and signature** before delivery. Register once with `POST /v1/sms/template/create` and `POST /v1/sms/signature/create`, then reference the template id when sending.
- **Property Transactional SMS Alerts:** Sandbox/test numbers may work without it; production traffic will not.

## FAQ

**Do I need anything besides `INFRAI_API_KEY`?**  
No — `python3` and the key. `src/infrai_sms.py` wraps `sms.send` in an ordinary HTTPS request, so there is no SDK to install or keep in sync. For a property sms alerts example that is the entire dependency story.
