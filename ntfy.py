import os

import requests


def send_reminder() -> None:
    """
    Pushes a WAYD check-in reminder via ntfy. Raises on failure —
    callers decide how to log/handle that.

    Env vars are read here, inside the function, rather than as
    module-level constants — reading at import time can capture a
    value from before .env has been loaded, depending on import order.
    """
    ntfy_server = os.environ.get("NTFY_SERVER") or "https://ntfy.sh"
    ntfy_topic = os.environ.get("NTFY_TOPIC")
    app_base_url = os.environ.get("APP_BASE_URL") or "http://127.0.0.1:8000"

    if not ntfy_topic:
        raise RuntimeError(
            "NTFY_TOPIC env var is not set. Pick a unique, hard-to-guess "
            "topic name and set it in .env."
        )

    url = f"{ntfy_server}/{ntfy_topic}"

    response = requests.post(
        url,
        data="Log your current task in WAYD".encode("utf-8"),
        headers={
            "Title": "WAYD check-in",
            "Click": app_base_url,
            "Priority": "default",
            "Tags": "clock3",
        },
        timeout=10,
    )
    response.raise_for_status()
