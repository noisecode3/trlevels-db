"""
Leaf certificate fetcher and inspector for misconfigured HTTPS servers.

Retrieves **only the leaf certificate** (the server's own certificate) from a
hostname over TLS, without verifying the chain.

Some servers fail to send the full certificate chain during the handshake.
`curl` still connects by relying on system root certificates, but higher-level
libraries like `requests` may reject the connection unless the expected
certificate or a full CA bundle is provided.
"""
from __future__ import annotations

import socket
import ssl
import sys
from urllib.parse import urlparse

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization


def get_certificate(hostname: str, timeout: float = 6.0) -> x509.Certificate | None:
    """
    Fetch the server's leaf certificate via a raw TLS connection.

    Verification is deliberately disabled so certificates can be retrieved
    from servers with a broken chain.

    Args:
        hostname: Domain to connect to (no scheme or port).
        timeout: Connect/handshake timeout in seconds.

    Returns:
        The parsed certificate, or None on connection/handshake failure.
    """
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    context.check_hostname = False  # must be disabled before verify_mode
    context.verify_mode = ssl.CERT_NONE

    try:
        with (
            socket.create_connection((hostname, 443), timeout=timeout) as sock,
            context.wrap_socket(sock, server_hostname=hostname) as ssock,
        ):
            cert_der = ssock.getpeercert(binary_form=True)
    except OSError:  # includes ssl.SSLError and socket timeouts
        return None

    if not cert_der:
        return None
    return x509.load_der_x509_certificate(cert_der)


def _format_hex(data: bytes) -> str:
    """Format bytes as colon-separated uppercase hex, e.g. "01:AB:CD"."""
    return ":".join(f"{b:02X}" for b in data)


def get_sha256_fingerprint(cert: x509.Certificate) -> bytes:
    """Return the raw SHA-256 digest of the certificate (DER)."""
    return cert.fingerprint(hashes.SHA256())


def get_serial_number_hex(cert: x509.Certificate) -> str:
    """Return the serial number as colon-separated hex, e.g. "01:AB:CD:EF"."""
    serial = cert.serial_number
    length = max(1, (serial.bit_length() + 7) // 8)  # serial 0 -> one byte
    return _format_hex(serial.to_bytes(length, "big"))


def print_certificate_details(cert: x509.Certificate) -> None:
    """Print fingerprint, serial number, subject and issuer."""
    print(f"SHA-256 fingerprint: {_format_hex(get_sha256_fingerprint(cert))}")
    print(f"Serial number: {get_serial_number_hex(cert)}")
    print(f"Subject: {cert.subject}")
    print(f"Issuer: {cert.issuer}")
    print()


def _resolve_host(url: str) -> str | None:
    """
    Map a URL to the host to fetch the certificate from.

    Only whitelisted hosts are accepted. The hostname is compared exactly,
    so lookalikes such as "trcustoms.org.evil.com" are rejected.

    Returns:
        The host to connect to, or None if the URL is not allowed.
    """
    allowed = {
        "www.trle.net": "trle.net",
        "trcustoms.org": "trcustoms.org",
    }
    parsed = urlparse(url)
    if parsed.scheme != "https":
        return None
    return allowed.get(parsed.hostname or "")


def run(url: str) -> bytes:
    """
    Fetch and print the leaf certificate for a whitelisted URL.

    Args:
        url: Full https URL whose hostname is whitelisted.

    Returns:
        The PEM-encoded certificate. Exits with status 1 on failure.
    """
    host = _resolve_host(url)
    if host is None:
        print(f"Rejected URL: {url}", file=sys.stderr)
        sys.exit(1)

    certificate = get_certificate(host)
    if certificate is None:
        print("Failed to retrieve certificate.", file=sys.stderr)
        sys.exit(1)

    print_certificate_details(certificate)
    return certificate.public_bytes(serialization.Encoding.PEM)
