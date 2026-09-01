from __future__ import annotations

import json

from infrai_sms import Infrai
from property_alert_service import MaintenanceRequest, dispatch_alert


event = MaintenanceRequest(
    kind="maintenance",
    request_id="MR-2048",
    tenant_phone="+15551234567",
    property_name="Maple Court",
    issue="Water is entering the kitchen from the ceiling",
    priority="emergency",
)

result = dispatch_alert(event, Infrai.from_environment())
print(json.dumps(result.model_dump(), indent=2))

