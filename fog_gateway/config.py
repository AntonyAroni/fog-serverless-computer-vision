import os

# Sin valor por defecto: la URL de la API nunca va en el código (ver .env.example).
AWS_EVENTS_URL = os.environ.get("AWS_EVENTS_URL", "")
MODEL_PATH = os.environ.get("MODEL_PATH", "yolov8n.pt")
CONF_THRESHOLD = float(os.environ.get("CONF_THRESHOLD", "0.25"))
LOW_CONF_MAX = float(os.environ.get("LOW_CONF_MAX", "0.70"))
HEARTBEAT_SECONDS = float(os.environ.get("HEARTBEAT_SECONDS", "60.0"))
DEBOUNCE_SECONDS = float(os.environ.get("DEBOUNCE_SECONDS", "4.0"))
HOST = os.environ.get("FOG_HOST", "0.0.0.0")
PORT = int(os.environ.get("FOG_PORT", "8000"))
