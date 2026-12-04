import os
import re
import socket
from pathlib import Path

try:
    from dotenv import load_dotenv
except ImportError:
    def load_dotenv(*_args, **_kwargs) -> bool:
        return False

# Load .env from fog_gateway/ or Project/ root if present
_THIS_DIR = Path(__file__).resolve().parent
load_dotenv(_THIS_DIR.parent / ".env")
load_dotenv(_THIS_DIR / ".env")

# Sin URL por defecto: viene de .env / variables de entorno.
AWS_EVENTS_URL = os.environ.get("AWS_EVENTS_URL", "").strip()
_default_snapshots = (
    f"{AWS_EVENTS_URL[:-len('/events')]}/snapshots/url"
    if AWS_EVENTS_URL.endswith("/events")
    else ""
)
AWS_SNAPSHOTS_URL = os.environ.get("AWS_SNAPSHOTS_URL", _default_snapshots).strip()
AWS_API_KEY = os.environ.get("AWS_API_KEY", "").strip()

# Sin FOG_NODE_ID, el nombre sale del equipo: dos laptops sin configurar no se confunden en GET /nodes.
_HOST_ID = re.sub(r"[^A-Za-z0-9_-]", "-", socket.gethostname().lower())[:58] or "nodo"
FOG_NODE_ID = os.environ.get("FOG_NODE_ID", "").strip() or f"fog-{_HOST_ID}"
MODEL_PATH = os.environ.get("MODEL_PATH", "yolov8n.pt").strip()
CONF_THRESHOLD = float(os.environ.get("CONF_THRESHOLD", "0.25"))
LOW_CONF_MAX = float(os.environ.get("LOW_CONF_MAX", "0.70"))
DEBOUNCE_SECONDS = float(os.environ.get("DEBOUNCE_SECONDS", "4.0"))
HEARTBEAT_SECONDS = float(os.environ.get("HEARTBEAT_SECONDS", "60.0"))
NODE_HEARTBEAT_SECONDS = float(os.environ.get("NODE_HEARTBEAT_SECONDS", "30.0"))
STABILITY_FRAMES = int(os.environ.get("STABILITY_FRAMES", "3"))
FORWARD_ALL = os.environ.get("FORWARD_ALL", "0") == "1"

SQLITE_DB_PATH = os.environ.get("SQLITE_DB_PATH", str(_THIS_DIR / "cola.db"))
ENABLE_MDNS = os.environ.get("ENABLE_MDNS", "1") == "1"

HOST = os.environ.get("FOG_HOST", "0.0.0.0")
PORT = int(os.environ.get("FOG_PORT", "8000"))
