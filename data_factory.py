"""Index data definitions."""
# pylint: disable=too-many-instance-attributes
import hashlib
import logging
import os
import re
import sys
from dataclasses import asdict, dataclass, field
from io import BytesIO
from pathlib import Path
from urllib.parse import urlparse

import imagehash
from PIL import Image

logger = logging.getLogger(__name__)


@dataclass
class ZipFile:
    """trcustoms.org or TRLE zipfile."""

    name: str = ""
    size: int = 0
    md5sum: str = ""
    url: str = ""
    release: str = ""
    version: str = ""

    @classmethod
    def from_row(cls, row):
        """
        Build a ZipFile from a row of database_zip_list's query.

        Column order must match the SELECT list exactly.
        """
        name, size, md5sum, url, version, release = row

        return cls(
            name=name or "",
            # NULL -> 0.0 so the field keeps its declared type
            size=int(size) if size is not None else 0,
            md5sum=md5sum or "",
            url=url or "",
            release=release or "",
            version=version or "",
        )

    @classmethod
    def from_trle_url(cls, url: str, size: int):
        """Build a ZipFile from just the URL and size attributes."""
        if not (url.startswith('https://www.trle.net/levels/levels/')
                and url.endswith('.zip')):
            logger.error("Not a TRLE level zip URL: %s", url)
            sys.exit(1)

        try:
            size_int = int(size)
        except (TypeError, ValueError):
            logger.error("Data type was not converted to int for %s: %r", url, size)
            sys.exit(1)

        if size_int < 1000000:
            logger.error("Missing or invalid zip size for %s: %r", url, size)
            sys.exit(1)

        file_name = os.path.splitext(os.path.basename(urlparse(url).path))[0]

        return cls(
            name=f"{file_name}.zip",
            size=size_int,
            md5sum="",  # The first time the app dl it saves the sum
            url=url,
            release="",
            version="",
        )


@dataclass
class Picture:
    """trcustoms.org or TRLE picture data."""

    position: int = 0
    md5sum: str = ""
    phash: int = 0   # Perceptual hash as hex, matches the image across formats
    data: bytes = b""

    @classmethod
    def from_bytes(cls, input_data: bytes, url: str):
        """Build a Picture from raw image bytes, computing both hashes."""
        md5sum = hashlib.md5(input_data).hexdigest()
        try:
            with Image.open(BytesIO(input_data)) as img:
                # Normalize mode so PNG alpha/palette images hash like their JPG versions
                phash = str(imagehash.phash(img.convert("RGB")))
                webp_image = BytesIO()
                img.save(webp_image, format='WEBP')
        except (OSError, ValueError, Image.DecompressionBombError):
            logger.error("Cannot decode image from %s", url)
            sys.exit(1)

        webp_image_data = webp_image.getvalue()

        file_name = os.path.splitext(os.path.basename(urlparse(url).path))[0]
        match = re.match(r'^(\d+)([a-z]?)$', file_name)
        if not match:
            raise ValueError(f"Invalid format: {file_name}")
        suffix = match.group(2)
        position = ord(suffix) - ord('a') + 1 if suffix else 0

        v = int(phash, 16)
        phash_int = v - (1 << 64) if v >= (1 << 63) else v

        return cls(
            position=position,
            md5sum=md5sum,
            phash=phash_int,
            data=webp_image_data,
        )

    def file_name(self, trle_id: int) -> str:
        """Create a standard file name."""
        return f"{trle_id}_{self.position}.webp"

    def to_json(self, trle_id: int) -> dict:
        """Metadata only; the image bytes are written separately."""
        return {
            "file": self.file_name(trle_id),
            "position": self.position,
            "md5sum": self.md5sum,
            "phash": self.phash,
        }


@dataclass
class TrleTombll:
    """Level data the app uses at the moment."""

    title: str = ""
    authors: list[str] = field(default_factory=list)
    type_: str = ""
    class_: str = ""
    release: str = ""
    difficulty: str = ""
    duration: str = ""
    screen: Picture = field(default_factory=Picture)
    large_screens: list[Picture] = field(default_factory=list)
    zip_files: list[ZipFile] = field(default_factory=list)
    trle_id: int = 0
    body: str = ""
    walkthrough: str = ""

    @classmethod
    def from_row(cls, row):
        """
        Build a TrleLevel from a row returned by get_level_rows' query.

        Column order must match the SELECT list exactly.
        """
        (trle_id, title, authors, type_, class_,
         difficulty, duration, release) = row

        return cls(
            trle_id=int(trle_id),
            # Split the concatenated authors back into a list
            authors=authors.split('\x1f') if authors else [],
            # LEFT JOINs yield NULL -> None; normalize to "" to match field types
            title=title or "",
            difficulty=difficulty or "",
            duration=duration or "",
            class_=class_ or "",
            type_=type_ or "",
            release=release or "",
        )

    def to_json(self) -> dict:
        """Make a json ready dict."""
        return {
            "trle_id": self.trle_id,
            "title": self.title,
            "authors": self.authors,
            "type": self.type_,
            "class": self.class_,
            "difficulty": self.difficulty,
            "duration": self.duration,
            "release": self.release,
            "screen": self.screen.to_json(self.trle_id),
            "large_screens": [p.to_json(self.trle_id) for p in self.large_screens],
            # ZipFile has no bytes fields, so asdict() is safe here
            "zip_files": [asdict(z) for z in self.zip_files],
            "body": self.body,
            "walkthrough": self.walkthrough,
        }

    def save_images(self, image_dir: Path) -> None:
        """Write all picture bytes to image_dir as .webp files."""
        image_dir.mkdir(parents=True, exist_ok=True)
        for pic in (self.screen, *self.large_screens):
            if pic.data:  # skip the empty default Picture
                (image_dir / pic.file_name(self.trle_id)).write_bytes(pic.data)

    @classmethod
    def from_json(cls, d: dict, image_dir: Path):
        """Initiate data from json file and path to images."""
        def load_picture(p: dict) -> Picture:
            return Picture(
                position=p["position"],
                md5sum=p["md5sum"],
                phash=p["phash"],
                data=(image_dir / p["file"]).read_bytes(),
            )

        return cls(
            trle_id=d["trle_id"],
            title=d["title"],
            authors=d["authors"],
            type_=d["type"],
            class_=d["class"],
            difficulty=d["difficulty"],
            duration=d["duration"],
            release=d["release"],
            screen=load_picture(d["screen"]),
            large_screens=[load_picture(p) for p in d["large_screens"]],
            zip_files=[ZipFile(**z) for z in d["zip_files"]],
            body=d["body"],
            walkthrough=d["walkthrough"],
        )


@dataclass
class TrleLevel:
    """trle.net record data."""

    trle_id: int = 0
    authors: list[str] = field(default_factory=list)
    title: str = ""
    difficulty: str = ""
    duration: str = ""
    class_: str = ""
    type_: str = ""
    release: str = ""
    zip_file: ZipFile = field(default_factory=ZipFile)
    screen: Picture = field(default_factory=Picture)

    def to_tombll(self) -> TrleTombll:
        """Convert this TrleLevel into a TrleTombll object."""
        return TrleTombll(
            trle_id=self.trle_id,
            authors=list(self.authors),  # copy so the two objects don't share the list
            title=self.title,
            difficulty=self.difficulty,
            duration=self.duration,
            class_=self.class_,
            type_=self.type_,
            release=self.release,
            screen=self.screen,
            zip_files=[self.zip_file],
        )

    def set_trle_tombll(self, data: TrleTombll):
        """Set an TrleTombll to this object."""
        for zip_file in data.zip_files:
            if zip_file.url.startswith("https://www.trle.net/levels/levels/"):
                self.zip_file = zip_file
                break

        self.trle_id = data.trle_id
        self.authors = list(data.authors)
        self.title = data.title
        self.difficulty = data.difficulty
        self.duration = data.duration
        self.class_ = data.class_
        self.type_ = data.type_
        self.screen = data.screen
        self.release = data.release


@dataclass
class TrlePage:
    """trle.net page."""

    offset: int = 0
    records_total: int = 0
    levels: list[TrleLevel] = field(default_factory=list)


@dataclass
class TrleFindQuery:
    """Find a level or get a page data from trle.net."""

    atype: str = ""
    author: str = ""
    level: str = ""
    class_: str = ""
    type_: str = ""
    difficulty: str = ""
    durationclass: str = ""
    rating: str = ""
    perpage: str = "20"
    newsortidx: str = "8"
    sortidx: str = "8"
    sorttype: str = "2"
    idx: str = "0"


@dataclass
class TrcustomsLevel:
    """trcustoms.org record data."""

    trcustoms_id: int = 0
    authors: list[str] = field(default_factory=list)
    title: str = ""
    tags: list[str] = field(default_factory=list)
    genres: list[str] = field(default_factory=list)
    type_: str = ""
    release: str = ""
    difficulty: str = ""
    duration: str = ""
    cover: str = ""
    cover_md5sum: str = ""


@dataclass
class TrcustomsPage:
    """trcustoms.org page."""

    current_page: int = 0
    total_pages: int = 0
    records_total: int = 0
    levels: list[TrcustomsLevel] = field(default_factory=list)
