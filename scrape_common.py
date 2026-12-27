"""Common scrape functions for trle.net."""
from __future__ import annotations

import hashlib
import json
import logging
import os
import sys
from datetime import datetime
from io import BytesIO
from urllib.parse import urlparse

from bs4 import BeautifulSoup
from PIL import Image

import https

logger = logging.getLogger(__name__)


###############################################################################
# data converters and scrapers
###############################################################################

def calculate_data_md5(data: bytes) -> str:
    """Calculate the MD5 checksum of the given data."""
    md5_hash = hashlib.md5(usedforsecurity=False)
    md5_hash.update(data)
    return md5_hash.hexdigest()


def convert_to_iso(date_str: str) -> str:
    """Convert date string from various formats to ISO-8601 (YYYY-MM-DD) format."""
    # Try to parse '01-Jan-2024' format
    try:
        return datetime.strptime(date_str, '%d-%b-%Y').strftime('%Y-%m-%d')
    except ValueError:
        pass

    # Try to parse '2024-09-24T15:12:19.212984Z' ISO format with time and microseconds
    try:
        return datetime.strptime(date_str, '%Y-%m-%dT%H:%M:%S.%fZ').strftime('%Y-%m-%d')
    except ValueError:
        pass

    # Try to parse '1999-08-29T00:00:00Z' ISO format without microseconds
    try:
        return datetime.strptime(date_str, '%Y-%m-%dT%H:%M:%SZ').strftime('%Y-%m-%d')
    except ValueError:
        pass

    # Try to parse ISO format with timezone offset like '2013-08-17T02:00:00+02:00'
    try:
        return datetime.fromisoformat(date_str).strftime('%Y-%m-%d')
    except ValueError:
        pass

    raise ValueError(f"Unsupported date format: {date_str}")


def convert_to_webp(input_img: bytes) -> bytes:
    """Convert image data to .webp format and return it as bytes."""
    img = Image.open(BytesIO(input_img))

    webp_image = BytesIO()
    img.save(webp_image, format='WEBP')
    return webp_image.getvalue()


def url_basename_postfix(url: str) -> str:
    """
    Extract the file extension from a URL without the leading dot.

    Args:
        url (str): The URL to extract the file extension from.

    Returns:
        str: The file extension without the leading dot,
        or an empty string if no extension is present.
    """
    return os.path.splitext(os.path.basename(urlparse(url).path))[1][1:]


def url_basename_prefix(url: str) -> str:
    """
    Extract the file name from a URL without the extension.

    Args:
        url (str): The URL to extract the file extension from.

    Returns:
        str: The file name without the extension,
        or an empty string if no extension is present.
    """
    return os.path.splitext(os.path.basename(urlparse(url).path))[0]


###############################################################################
# getter's for https
###############################################################################

def get_head(url: str) -> str:
    """
    Retrieve and parses the get https header content from a URL .

    Args:
        url (str): The URL of the webpage to fetch and parse.

    Returns:
        str: text file of the header.
    """
    head = https.get(url, 'head')
    if not isinstance(head, str):
        print(f"{url} could not grab header")
        sys.exit(1)

    return head


def get_html(url: str) -> str:
    """
    Retrieve and the HTML content from a URL string.

    Args:
        url (str): The URL of the webpage to fetch and parse.

    Returns:
        str: raw HTML text content.
    """
    html = https.get(url, 'text/html')
    if not isinstance(html, str):
        print(f"{url} could not grab ")
        sys.exit(1)

    return html


def get_soup(url: str) -> BeautifulSoup:
    """
    Retrieve and parses the HTML content from a URL using BeautifulSoup.

    Args:
        url (str): The URL of the webpage to fetch and parse.

    Returns:
        BeautifulSoup: A BeautifulSoup object representing the parsed HTML content.
    """
    html = https.get(url, 'text/html')
    if not isinstance(html, str):
        print(f"{url} could not grab ")
        sys.exit(1)

    return BeautifulSoup(html, 'html.parser')


def get_json(url: str) -> dict:
    """
    Retrieve and parses the JSON content from a URL to a dict.

    Args:
        url (str): The URL of the webpage to fetch and parse.

    Returns:
        dict: json content from url.
    """
    json_str = https.get(url, 'application/json')
    if isinstance(json_str, dict):
        return json_str
    if isinstance(json_str, str):
        return json.loads(json_str)

    print(f"{url} could not grab json_str was {type(json_str)} ")
    sys.exit(1)


def get_image(url: str) -> bytes:
    """
    Fetch an image from a URL, handling both JPEG and PNG formats.

    Args:
        url (str): The URL of the image file.

    Returns:
        bytes: The image content in bytes, based on the file format.

    Raises:
        SystemExit: If the file format is unsupported.
    """
    ext = url_basename_postfix(url).lower()
    if ext in ('jpg', 'jpeg'):
        return get_jpg(url)
    if ext == 'png':
        return get_png(url)
    print(f"Invalid file format: {ext}")
    sys.exit(1)


def get_jpg(url: str) -> bytes:
    """
    Fetch a JPEG image from a URL.

    Args:
        url (str): The URL of the JPEG image file.

    Returns:
        bytes: The JPEG image content in bytes.
    """
    return https.get(url, 'image/jpeg')


def get_png(url: str) -> bytes:
    """
    Fetch a PNG image from a URL.

    Args:
        url (str): The URL of the PNG image file.

    Returns:
        bytes: The PNG image content in bytes.
    """
    return https.get(url, 'image/png')
