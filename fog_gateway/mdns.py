import logging
import socket

from zeroconf import ServiceInfo, Zeroconf

logger = logging.getLogger("fog.mdns")


def _local_ip() -> str:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.connect(("8.8.8.8", 80))
            return sock.getsockname()[0]
    except OSError:
        return "127.0.0.1"


class MdnsAnnouncer:
    """Announces the Fog node over mDNS as _fogcv._tcp.local."""

    def __init__(self, fog_node_id: str, port: int):
        self.fog_node_id = fog_node_id
        self.port = port
        self._zeroconf: Zeroconf | None = None
        self._info: ServiceInfo | None = None

    def start(self) -> None:
        try:
            ip = _local_ip()
            self._zeroconf = Zeroconf()
            self._info = ServiceInfo(
                "_fogcv._tcp.local.",
                f"{self.fog_node_id}._fogcv._tcp.local.",
                addresses=[socket.inet_aton(ip)],
                port=self.port,
                properties={"fog_node_id": self.fog_node_id, "path": "/infer"},
            )
            self._zeroconf.register_service(self._info)
            logger.info("mDNS registrado: %s (%s:%s)", self._info.name, ip, self.port)
        except Exception as exc:
            logger.warning("No se pudo registrar mDNS: %r", exc)

    def stop(self) -> None:
        if self._zeroconf is not None:
            try:
                if self._info is not None:
                    self._zeroconf.unregister_service(self._info)
                self._zeroconf.close()
            except Exception:
                pass
            self._zeroconf = None
