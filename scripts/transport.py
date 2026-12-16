"""Public HTTPS only. Resolve, validate, pin and verify each connection including redirects."""
import http.client
import ipaddress
import socket
import ssl
from urllib.parse import urljoin, urlsplit

LIMIT = 10 * 1024 * 1024


def public_ip(value):
    ip = ipaddress.ip_address(value)
    if (not ip.is_global or ip.is_multicast or ip.is_reserved or ip.is_loopback
            or ip.is_link_local or ip.is_unspecified or ip.is_private
            or ip in (ipaddress.ip_address("168.63.129.16"), ipaddress.ip_address("100.100.100.200"))
            or (ip.version == 6 and (ip.ipv4_mapped or ip.sixtofour or ip.teredo
                                    or ip in ipaddress.ip_network("64:ff9b::/96")))):
        raise ValueError("Non-public address")
    return ip


class PinnedHTTPS(http.client.HTTPSConnection):
    def connect(self):
        addresses = socket.getaddrinfo(self.host, 443, type=socket.SOCK_STREAM)
        if not addresses:
            raise ValueError("No DNS answers")
        for *_, address in addresses:
            public_ip(address[0])
        # A numeric socket address avoids a second DNS lookup. TLS still checks the hostname.
        for family, kind, proto, _, address in addresses[:4]:
            sock = socket.socket(family, kind, proto)
            try:
                sock.settimeout(self.timeout)
                sock.connect(address)
                peer, port = sock.getpeername()[:2]
                if port != 443 or public_ip(peer) != public_ip(address[0]):
                    raise ValueError("Peer mismatch")
                self.sock = self._context.wrap_socket(sock, server_hostname=self.host)
                return
            except OSError as exc:
                failure = exc
            finally:
                if not self.sock:
                    sock.close()
        raise failure


def download(url, allowed, timeout=45):
    for _ in range(6):
        if not allowed(url):
            raise ValueError("Disallowed source or redirect")
        parts = urlsplit(url)
        conn = PinnedHTTPS(parts.hostname, 443, timeout=timeout, context=ssl.create_default_context())
        try:
            path = (parts.path or "/") + ("?" + parts.query if parts.query else "")
            conn.request("GET", path, headers={"Accept-Encoding": "identity", "User-Agent": "GZQResearch/2.1"})
            response = conn.getresponse()
            if response.status in (301, 302, 303, 307, 308):
                target = response.getheader("Location")
                if not target:
                    raise ValueError("No redirect target")
                url = urljoin(url, target)
                continue
            if response.status != 200:
                raise ValueError(f"HTTP {response.status}")
            if response.getheader("Content-Encoding", "identity").strip().lower() not in ("", "identity"):
                raise ValueError("Unexpected encoding")
            size = response.getheader("Content-Length")
            if size is not None and not 0 <= int(size) <= LIMIT:
                raise ValueError("Response too large")
            body = response.read(LIMIT + 1)
            if len(body) > LIMIT or (size is not None and len(body) != int(size)):
                raise ValueError("Invalid response size")
            return body, url
        finally:
            conn.close()
    raise ValueError("Redirect limit")
