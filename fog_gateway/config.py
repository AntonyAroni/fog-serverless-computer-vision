import os

AWS_EVENTS_URL = os.environ.get(
    "AWS_EVENTS_URL",
    "https://hmzr0nrpoh.execute-api.us-east-1.amazonaws.com/events",
)
MODEL_PATH = os.environ.get("MODEL_PATH", "yolov8n.pt")
CONF_THRESHOLD = float(os.environ.get("CONF_THRESHOLD", "0.25"))
LOW_CONF_MAX = float(os.environ.get("LOW_CONF_MAX", "0.70"))
HEARTBEAT_SECONDS = float(os.environ.get("HEARTBEAT_SECONDS", "60.0"))
DEBOUNCE_SECONDS = float(os.environ.get("DEBOUNCE_SECONDS", "4.0"))
HOST = os.environ.get("FOG_HOST", "0.0.0.0")
PORT = int(os.environ.get("FOG_PORT", "8000"))
