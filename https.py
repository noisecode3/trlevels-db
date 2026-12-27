"""Get a request response for https only with curl."""
from __future__ import annotations

import json
import logging
import sys
import time
from io import BytesIO
from urllib.parse import urlsplit

import pycurl

logger = logging.getLogger(__name__)


class RequestHandler:
    """Handle HTTPS requests with retry and certificate handling."""

    def __init__(self) -> None:
        """Set default values."""
        self.allowed_hosts = frozenset({
            "www.trle.net",
            "trle.net",
            "trcustoms.org",
            "data.trcustoms.org",
            "www.trlevel.de",
            "laraslevelbase.de",
            "treditor.hu",
        })

        self.valid_content_types = frozenset({
            'application/json',
            'image/jpeg',
            'image/png',
            'text/html',
            'head',  # this is not MIME
        })

    def validate_url(self, url: str) -> None:
        """Limit to used domains."""
        parts = urlsplit(url)
        if parts.scheme == "https" and parts.hostname in self.allowed_hosts:
            return  # URL is valid

        logger.error("Invalid URL domain: %s", url)
        sys.exit(1)

    def _pinn(self, url: str, curl: pycurl.Curl) -> None:
        """Pin the public key for trle.net, matched on hostname."""
        if urlsplit(url).hostname in ("www.trle.net", "trle.net"):
            curl.setopt(pycurl.SSL_VERIFYPEER, 1)
            curl.setopt(pycurl.SSL_VERIFYHOST, 2)
            pinned_key = "sha256//7WRPcNY2QpOjWiQSLbiBu/9Og69JmzccPAdfj2RT5Vw="
            curl.setopt(pycurl.PINNEDPUBLICKEY, pinned_key)

    def head(self, url: str):
        """Take the curl object to head state, without redirect."""
        curl = pycurl.Curl()
        response = ""
        try:
            buffer = BytesIO()
            curl.setopt(pycurl.HEADERFUNCTION, buffer.write)
            curl.setopt(pycurl.NOBODY, True)
            curl.setopt(pycurl.URL, url)
            curl.setopt(pycurl.CONNECTTIMEOUT, 10)
            curl.setopt(pycurl.LOW_SPEED_LIMIT, 1024)  # bytes/s
            curl.setopt(pycurl.LOW_SPEED_TIME, 30)
            curl.setopt(pycurl.TIMEOUT, 60)
            self._pinn(url, curl)
            curl.setopt(pycurl.FOLLOWLOCATION, False)
            curl.perform()
            response = buffer.getvalue().decode('utf-8', errors='replace')

        except pycurl.error as err:
            logger.error("Error performing request: %s", err)
            sys.exit(1)

        finally:
            curl.close()

        return response

    def validate_data_type(self, content_type: str):
        """Limit to used data types."""
        if content_type not in self.valid_content_types:
            logger.error("Invalid content type: %s", content_type)
            sys.exit(1)

    def setup_before_get_response(self, url: str, content_type: str):
        """Validate known URL and content type."""
        if not url:
            logger.error("Faild setup_before_get_response, url is None. Exiting.")
            sys.exit(1)
        self.validate_url(url)
        self.validate_data_type(content_type)

    def get_response(self, url: str, content_type: str):
        """Handle all https requests."""
        self.setup_before_get_response(url, content_type)

        if content_type == 'head':
            return self.head(url)

        max_retries = 3
        retries = 0
        curl = None
        header = None
        response_buffer = None

        while retries < max_retries:
            try:
                response_buffer = BytesIO()
                header_buffer = BytesIO()
                curl = pycurl.Curl()  # pylint: disable=no-member
                curl.setopt(pycurl.URL, url)
                curl.setopt(pycurl.WRITEHEADER, header_buffer)
                curl.setopt(pycurl.WRITEDATA, response_buffer)
                curl.setopt(pycurl.CONNECTTIMEOUT, 10)
                curl.setopt(pycurl.LOW_SPEED_LIMIT, 1024)  # bytes/s
                curl.setopt(pycurl.LOW_SPEED_TIME, 30)
                curl.setopt(pycurl.TIMEOUT, 60)
                self._pinn(url, curl)
                header_list = [
                    'User-Agent: Wget/1.21.1 (linux-gnu)',
                    'Accept: */*',
                ]
                curl.setopt(pycurl.HTTPHEADER, header_list)
                curl.perform()

                response_code = curl.getinfo(pycurl.RESPONSE_CODE)

                if response_code != 200:
                    curl.close()
                    if response_code not in (429, 500, 502, 503, 504):
                        logger.error("HTTP %s for %s, not retrying.", response_code, url)
                        sys.exit(1)
                    retries += 1
                    if retries >= max_retries:
                        logger.error("HTTP %s for %s, giving up.", response_code, url)
                        sys.exit(1)
                    logger.warning("Retrying... Response code: %s", response_code)
                    time.sleep(3)
                    continue

                header = header_buffer.getvalue().decode('utf-8', errors='replace')
                break

            except pycurl.error as curl_error:
                logger.error("Request failed: %s", curl_error)
                if curl_error.args[0] in (60, 90):  # cert / pin mismatch, can never succeed
                    sys.exit(1)
                retries += 1
                if retries >= max_retries:
                    logger.error("Max retries reached. Exiting.")
                    sys.exit(1)
                time.sleep(3)

        return self.close_response(curl, header, response_buffer, content_type)

    def close_response(
            self,
            curl: pycurl.Curl | None,
            header: str | None,
            response_buffer: BytesIO | None,
            content_type: str
    ):
        """Pack response and close curl."""
        if header is None:
            logger.error("No header received")
            sys.exit(1)

        if response_buffer is None:
            logger.error("No response received")
            sys.exit(1)

        # Extract Content-Type from the header
        response_content_type = self.extract_content_type(header)
        if response_content_type == content_type:
            response = self.pack_response_buffer(content_type, response_buffer)
            if curl is not None:
                curl.close()
            return response

        logger.error(
            "Unexpected content type: %s, expected %s",
            response_content_type,
            content_type
        )
        sys.exit(1)

    def pack_response_buffer(self, content_type, response_buffer):
        """Validate and return the response based on content type."""
        if content_type == 'text/html':
            raw_data = response_buffer.getvalue()
            try:
                return raw_data.decode('utf-8-sig')  # utf-8-sig also strips a BOM
            except UnicodeDecodeError:
                # Old pages claim utf-8 but are windows-1252; replace covers its 5 undefined bytes
                return raw_data.decode('windows-1252', errors='replace')

        if content_type == 'application/json':
            try:
                return json.loads(response_buffer.getvalue())
            except ValueError as err:
                logger.error("Invalid JSON from server: %s", err)
                sys.exit(1)
        if content_type in ['image/jpeg', 'image/png']:
            return response_buffer.getvalue()

        logger.error("Unsupported content type: %s", content_type)
        return None

    def extract_content_type(self, header):
        """Read the header lines to look for content-type."""
        for line in header.splitlines():
            if line.lower().startswith('content-type:'):
                return line.split(':', 1)[1].split(';')[0].strip().lower()
        logger.error("Could not extract content type from header: %s", header)
        return None


_request_handler = RequestHandler()


def get(url, content_type):
    """
    Get server response from TRLE or Trcustom hosts.

    content_type:
        'application/json'
        'image/jpeg'
        'image/png'
        'text/html'
        'head'

    url must start with:
        "https://www.trle.net/"
        "https://trle.net/"
        "https://trcustoms.org/"
        "https://data.trcustoms.org/"
        "https://www.trlevel.de/"
        "https://laraslevelbase.de/"
        "https://treditor.hu/"
    """
    return _request_handler.get_response(url, content_type)
