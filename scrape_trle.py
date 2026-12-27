"""Scraping of all data; level info, cover images and https keys."""
from __future__ import annotations

import logging
import sys
from dataclasses import asdict
from urllib.parse import parse_qs, urlencode, urlparse

from bs4 import BeautifulSoup, Tag

import scrape_common
from data_factory import (
    Picture,
    TrleFindQuery,
    TrleLevel,
    TrlePage,
    TrleTombll,
    ZipFile,
)

logger = logging.getLogger(__name__)


def trle_url_to_int(url: str) -> int:
    """Convert a TRLE level URL into its corresponding integer level ID."""
    try:
        return int(parse_qs(urlparse(url).query)['lid'][0])
    except (KeyError, ValueError):
        # KeyError: no lid in the URL, ValueError: lid is not a number
        logger.error("Convert a TRLE URL's first lid into its corresponding integer")
        sys.exit(1)


def parse_header_attribute(raw_header: str, attribute: str):
    """Extract the value afte ex. "Location: " from a raw HTTP header block, or None."""
    for line in raw_header.splitlines():
        # Split on the first colon only, the URL itself contains "https:"
        name, sep, value = line.partition(":")
        if sep and name.strip().lower() == attribute.strip().lower():
            return value.strip()
    return None


def parse_status_code(raw_header: str) -> int | None:
    """Return the HTTP status code of the last response in a raw header block, or None."""
    status = None
    for line in raw_header.splitlines():
        # With redirects (curl -L) there are several blocks, the last one counts
        if line.startswith("HTTP/"):
            parts = line.split()
            # "HTTP/1.1 200 OK" and "HTTP/2 200" both have the code second
            if len(parts) >= 2 and parts[1].isdecimal():
                status = int(parts[1])
    return status


def make_trle_query(query: TrleFindQuery) -> str:
    """Build a pFind.php URL on trle.net from a TrleFindQuery."""
    params = {key.rstrip('_'): value for key, value in asdict(query).items()}
    return f"https://www.trle.net/pFind.php?{urlencode(params)}"


def trle_level_url(lid: int) -> str:
    """Get level TRLE url from lid number."""
    return f"https://www.trle.net/sc/levelfeatures.php?lid={lid}"


def get_trle_body(soup: BeautifulSoup) -> str:
    """Extract the main level description body (HTML)."""
    tag = soup.select_one('section.level-story div')
    return str(tag) if tag else ""


def get_trle_cover(lid: int) -> Picture:
    """Get the main cover image by lid."""
    if not isinstance(lid, int):
        logger.error("get_trle_cover lid was not int")
        sys.exit(1)
    url = f"https://trle.net/screens/{lid}.jpg"
    picture_bytes = scrape_common.get_jpg(url)
    return Picture().from_bytes(picture_bytes, url)


def get_trle_large_screens(soup: BeautifulSoup) -> list[Picture]:
    """Download the large screenshots, in page order."""
    links = soup.select('div.level-screens-list a[href]')
    urls = [str(link['href']) for link in links]
    return [Picture.from_bytes(scrape_common.get_jpg(url), url) for url in urls]


def get_trle_download_https_header(lid: int) -> str:
    """Get the dowload info header by lid."""
    if not isinstance(lid, int):
        logger.error("get_trle_download_header lid was not int")
        sys.exit(1)
    return scrape_common.get_head(f"https://trle.net/scadm/trle_dl.php?lid={lid}")


def get_trle_walkthrough_https(lid: int, header: bool = False) -> str:
    """Get the walkthrough page, or only its raw headers if header is True."""
    if not isinstance(lid, int):
        logger.error("get_trle_walkthrough_https lid was not int")
        sys.exit(1)
    url = f"https://trle.net/walk/{lid}.htm"
    if header:
        return scrape_common.get_head(url)
    return scrape_common.get_html(url)


def get_trcustom_download_https_json(trlid: int) -> ZipFile:
    """Get the dowload info from trlid."""
    if not isinstance(trlid, int):
        logger.error("get_trcustom_download_https_json lid was not int")
        sys.exit(1)

    authors_str = ""
    trile_str = ""

    json_content = scrape_common.get_json(f"https://trcustoms.org/api/levels/{trlid}/?format=json")
    for author in json_content["authors"]:
        authors_str += author["username"]

    trile_str = json_content["name"].translate(str.maketrans("", "", " !'"))
    file = json_content["last_file"]
    if file:
        return ZipFile(
            name=f"{trlid}-{trile_str}-{authors_str}.zip",
            size=int(file["size"]),
            url=str(file["url"]),
            release=scrape_common.convert_to_iso(file["created"]),
            version=str(file["version"]),
        )

    return ZipFile()


def _download_list(lid: int) -> ZipFile:
    """Scrape download zip data from trle.net and generate a ZipFile."""
    trle_level: dict[int, tuple[int, str]] = {
        3041: (93185008,  "https://www.trle.net/levels/levels/2018/0618/BtB/BtB2018_8_StarlantisNatlasTrail.zip"),
        3042: (91122442,  "https://www.trle.net/levels/levels/2018/0618/BtB/BtB2018_7_Renaissance.zip"),
        3043: (103679500, "https://www.trle.net/levels/levels/2018/0618/BtB/BtB2018_6_TheWorldOfThe3Wonders.zip"),
        3044: (70949304,  "https://www.trle.net/levels/levels/2018/0618/BtB/BtB2018_5_LostInSpace.zip"),
        3045: (106062365, "https://www.trle.net/levels/levels/2018/0618/BtB/BtB2018_4_LarasAnswer42.zip"),
        3046: (106956102, "https://www.trle.net/levels/levels/2018/0618/BtB/BtB2018_3_TheFrayedEndsOfSanity.zip"),
        3047: (90787450,  "https://www.trle.net/levels/levels/2018/0618/BtB/BtB2018_2_HopeOfMeridian.zip"),
        3048: (73059833,  "https://www.trle.net/levels/levels/2018/0618/BtB/BtB2018_1_OnTheEdgeOfForever.zip"),
        3229: (116799261, "https://www.trle.net/levels/levels/2020/0620/BtB/BtB2020_16_BeyondTheSky.zip"),
        3230: (206648624, "https://www.trle.net/levels/levels/2020/0620/BtB/BtB2020_15_GardenOfTheFourSeasons.zip"),
        3231: (154165204, "https://www.trle.net/levels/levels/2020/0620/BtB/BtB2020_14_TheHolyShell.zip"),
        3232: (159360985, "https://www.trle.net/levels/levels/2020/0620/BtB/BtB2020_13_TheForgottenSealedMasks.zip"),
        3233: (130870341, "https://www.trle.net/levels/levels/2020/0620/BtB/BtB2020_12_DolmasFortress.zip"),
        3234: (114949803, "https://www.trle.net/levels/levels/2020/0620/BtB/BtB2020_11_ManjushrisSword.zip"),
        3235: (150231523, "https://www.trle.net/levels/levels/2020/0620/BtB/BtB2020_10_BeyondTheCavesOfNyalam.zip"),
        3236: (132620041, "https://www.trle.net/levels/levels/2020/0620/BtB/BtB2020_9_BigTroubleInLittleTibet.zip"),
        3237: (175134251, "https://www.trle.net/levels/levels/2020/0620/BtB/BtB2020_8_AMatterOfLifeAndDeath.zip"),
        3238: (135984099, "https://www.trle.net/levels/levels/2020/0620/BtB/BtB2020_7_NestOfTheSouls.zip"),
        3239: (141496791, "https://www.trle.net/levels/levels/2020/0620/BtB/BtB2020_6_SaveTheCintamani.zip"),
        3240: (153497610, "https://www.trle.net/levels/levels/2020/0620/BtB/BtB2020_5_ADebtInTibet.zip"),
        3241: (98723774,  "https://www.trle.net/levels/levels/2020/0620/BtB/BtB2020_4_ShigatseStone.zip"),
        3242: (117459431, "https://www.trle.net/levels/levels/2020/0620/BtB/BtB2020_3_TheDharmaJewel.zip"),
        3243: (110005737, "https://www.trle.net/levels/levels/2020/0620/BtB/BtB2020_2_TheLostMonastery.zip"),
        3244: (127705057, "https://www.trle.net/levels/levels/2020/0620/BtB/BtB2020_1_TheBeheadedMountain.zip"),
        3634: (402534969, "https://www.trle.net/levels/levels/2024/0724/BtB/BtB2024_AshesBeyondTime.zip"),
        3635: (795878080, "https://www.trle.net/levels/levels/2024/0724/BtB/BtB2024_LegendOfTheLionPrince.zip"),
        3636: (490945671, "https://www.trle.net/levels/levels/2024/0724/BtB/BtB2024_PeakPyramid.zip"),
        3637: (269463612, "https://www.trle.net/levels/levels/2024/0724/BtB/BtB2024_GardensOfAsh.zip"),
        3638: (472138627, "https://www.trle.net/levels/levels/2024/0724/BtB/BtB2024_TempleOfAmonRat.zip"),
        3639: (258727026, "https://www.trle.net/levels/levels/2024/0724/BtB/BtB2024_TheTaleOfHatshepsut.zip"),
        3640: (273925990, "https://www.trle.net/levels/levels/2024/0724/BtB/BtB2024_MoonlightTemple.zip"),
        3641: (589324365, "https://www.trle.net/levels/levels/2024/0724/BtB/BtB2024_ChallengeOfTheHighpriest.zip"),
        3642: (435080433, "https://www.trle.net/levels/levels/2024/0724/BtB/BtB2024_ALegacyFromThePast.zip"),
        3643: (319855763, "https://www.trle.net/levels/levels/2024/0724/BtB/BtB2024_ProtectingIsis.zip"),
        3644: (726720822, "https://www.trle.net/levels/levels/2024/0724/BtB/BtB2024_DarkSecretsOfAbydos.zip"),
        3645: (307075050, "https://www.trle.net/levels/levels/2024/0724/BtB/BtB2024_GoddessOfTime.zip"),
        3646: (441233229, "https://www.trle.net/levels/levels/2024/0724/BtB/BtB2024_MysteryOfTheDarkPyramid.zip"),
        3647: (290714179, "https://www.trle.net/levels/levels/2024/0724/BtB/BtB2024_TheSecretOfTheSphinx.zip"),
        3648: (358702795, "https://www.trle.net/levels/levels/2024/0724/BtB/BtB2024_MagicAmuletOfBastet.zip"),
        3649: (736624395, "https://www.trle.net/levels/levels/2024/0724/BtB/BtB2024_BeyondTheFallsOfWadiElRayan.zip"),
        3430: (2356165253, "https://www.trle.net/levels/levels/2021/1221/MD-WarOfTheWorlds.zip"),
        1555: (55746821, "https://www.trle.net/levels/levels/2006/1006/Various-BaptismofFire1.zip"),
        1556: (55746821, "https://www.trle.net/levels/levels/2006/1006/Various-BaptismofFire1.zip"),
        1557: (55746821, "https://www.trle.net/levels/levels/2006/1006/Various-BaptismofFire1.zip"),
        1641: (89376983, "https://www.trle.net/levels/levels/2007/0407/Various-BaptismofFire2.zip"),
        1642: (89376983, "https://www.trle.net/levels/levels/2007/0407/Various-BaptismofFire2.zip"),
        1643: (89376983, "https://www.trle.net/levels/levels/2007/0407/Various-BaptismofFire2.zip"),
        1644: (89376983, "https://www.trle.net/levels/levels/2007/0407/Various-BaptismofFire2.zip"),
        1158: (1137, "https://trcustoms.org/levels/"),
        1186: (1165, "https://trcustoms.org/levels/"),
        1338: (1311, "https://trcustoms.org/levels/"),
        1342: (1311, "https://trcustoms.org/levels/"),
        1565: (1537, "https://trcustoms.org/levels/"),
        1588: (1557, "https://trcustoms.org/levels/"),
        1635: (1603, "https://trcustoms.org/levels/"),
        1738: (1704, "https://trcustoms.org/levels/"),
        1739: (1705, "https://trcustoms.org/levels/"),
        1999: (1972, "https://trcustoms.org/levels/"),
        2339: (2311, "https://trcustoms.org/levels/"),
        2341: (2313, "https://trcustoms.org/levels/"),
        2424: (2394, "https://trcustoms.org/levels/"),
        2425: (2395, "https://trcustoms.org/levels/"),
        2435: (2404, "https://trcustoms.org/levels/"),
        2438: (2407, "https://trcustoms.org/levels/"),
        2458: (2407, "https://trcustoms.org/levels/"),
        2468: (2437, "https://trcustoms.org/levels/"),
        2798: (2749, "https://trcustoms.org/levels/"),
        3008: (2956, "https://trcustoms.org/levels/"),
        3013: (2961, "https://trcustoms.org/levels/"),
        3290: (3224, "https://trcustoms.org/levels/"),
        3328: (3262, "https://trcustoms.org/levels/"),
        3362: (3295, "https://trcustoms.org/levels/"),
        3379: (3312, "https://trcustoms.org/levels/"),
        3426: (3359, "https://trcustoms.org/levels/"),
        3470: (3421, "https://trcustoms.org/levels/"),
        3491: (3438, "https://trcustoms.org/levels/"),
        3495: (3466, "https://trcustoms.org/levels/"),
        3527: (3446, "https://trcustoms.org/levels/"),
        3528: (3479, "https://trcustoms.org/levels/"),
        3529: (3507, "https://trcustoms.org/levels/"),
        3543: (3518, "https://trcustoms.org/levels/"),
        3547: (3590, "https://trcustoms.org/levels/"),
        3554: (3539, "https://trcustoms.org/levels/"),
        3561: (3551, "https://trcustoms.org/levels/"),
        3565: (3556, "https://trcustoms.org/levels/"),
        3610: (3627, "https://trcustoms.org/levels/"),
        805:  (790,  "https://trcustoms.org/levels/"),
        1467: (0, "https://www.trlevel.de/index.php?file-download/5/"),
        1526: (0, "https://www.trlevel.de/index.php?file-download/7/"),
        1978: (0, "https://www.trlevel.de/index.php?file-download/19/"),
    }

    lid = int(lid)

    l: tuple[int, str] | None = trle_level.get(lid)

    if l is not None:
        if l[1] == "https://trcustoms.org/levels/":
            return get_trcustom_download_https_json(l[0])
        if l[1].startswith("https://www.trle.net/levels/levels/"):
            return ZipFile().from_trle_url(l[1], int(l[0]))

    logger.error(f"Missing download link for lid {lid}.")
    return ZipFile()


def get_trle_page(
        offset: int = 0, sort_last_created_first: bool = False, perpage: int = 20) -> TrlePage:
    """Scrape one TRLE page where the offset starts from the earliest date."""
    trle_query = TrleFindQuery(
        perpage=str(perpage),
        sorttype="2" if sort_last_created_first else "1",
        idx=str(offset),
    )
    trle_query_url_str = make_trle_query(trle_query)
    page = TrlePage(offset=offset)
    soup = scrape_common.get_soup(trle_query_url_str)

    # Find total records
    strong = soup.select_one('div.find-result-bar p strong')
    if strong:
        page.records_total = int(strong.text.strip().replace(',', ''))
    else:
        print("Total records not found")
        sys.exit(1)

    # Find data table
    tbodies = soup.select('table.FindTable tbody.find-level-group')
    if not tbodies:
        print("Data table not found")
        sys.exit(1)

    page.levels = trle_make_page_table(tbodies)

    return page


def trle_make_page_table(tbodies: list[Tag]) -> list[TrleLevel]:
    """Parse one level per <tbody class="find-level-group">."""
    levels = []
    for tbody in tbodies:
        rows = tbody.find_all('tr')
        if not rows:
            continue
        first = rows[0]
        cells = first.find_all('td', recursive=False)

        level = TrleLevel()
        # Authors: first row plus any continuation rows.
        for row in rows:
            tds = row.find_all('td', recursive=False)
            nick = tds[0].get_text(strip=True) if tds else ""
            if nick:
                level.authors.append(nick)

        title_a = first.select_one('td.level-title a')
        if title_a:
            level.title = title_a.get_text(strip=True)
            level.trle_id = trle_url_to_int(title_a['href'])

        # Plain text columns after the title cell, by position from the end.
        level.difficulty = cells[-8].get_text(strip=True)
        level.duration = cells[-7].get_text(strip=True)
        level.class_ = cells[-6].get_text(strip=True)

        size, download_ok = _download_size(cells[-5])
        if not download_ok:
            level.zip_file = _download_list(level.trle_id)
        else:
            url = parse_header_attribute(get_trle_download_https_header(level.trle_id), "Location")
            if url and size:
                level.zip_file = ZipFile().from_trle_url(url, size)

        level.type_ = cells[-4].get_text(strip=True)
        level.release = scrape_common.convert_to_iso(cells[-1].get_text(strip=True))
        level.screen = get_trle_cover(level.trle_id)
        levels.append(level)

    return levels


def get_trle_walkthrough(lid: int) -> str:
    """Return the walkthrough page text for a trle lid, or empty str if it does not exist."""
    head = get_trle_walkthrough_https(lid, header=True)
    status = parse_status_code(head)

    if status == 404:
        return ""
    if status != 200:
        # 500, timeout and so on is not the same as "does not exist"
        logger.error("Unexpected status %s for walkthrough %s", status, lid)
        sys.exit(1)

    return get_trle_walkthrough_https(lid)


def _level_facts(soup: BeautifulSoup) -> dict[str, str]:
    """Map every <dt> label in the facts list to its <dd> text."""
    facts = {}
    for row in soup.select('dl.level-detail-facts > div'):
        dt, dd = row.select('dt, dd')  # Document order: label first, value second
        facts[dt.get_text(strip=True)] = dd.get_text(strip=True)
    return facts


def _level_authors(soup: BeautifulSoup) -> list[str]:
    """Return every builder name; the arrow span is removed first."""
    authors = []
    for h3 in soup.select('div.builder-card-copy h3'):
        for arrow in h3.select('span.builder-name-arrow'):
            arrow.decompose()
        authors.append(h3.get_text(strip=True))
    return authors


def _required(details: Tag, selector: str, attr: str = "") -> str:
    """Return the text of a required element."""
    tag = details.select_one(selector)
    if tag is None:
        logger.error("Missing required element: %s", selector)
        sys.exit(1)
    if not attr:
        return tag.get_text(strip=True)
    value = tag.get(attr)
    if not isinstance(value, str):
        logger.error("Missing attribute %s on: %s", attr, selector)
        sys.exit(1)
    return value


def _optional(details: Tag, holder: str) -> str:
    """Return the <dd> text of an optional fact, or '' if the whole div is absent."""
    div = details.select_one(holder)
    return _required(div, 'dd') if div else ''


def _labeled(details: Tag, label: str) -> str:
    """Return the <dd> text after the <dt> with this exact label; exit if missing."""
    dt = details.find('dt', string=label)
    dd = dt.find_next_sibling('dd') if dt else None
    if dd is None:
        logger.error("Missing required label: %s", label)
        sys.exit(1)
    return dd.get_text(strip=True)


def _download_size(details: Tag) -> tuple[int | None, bool]:
    """Return (size in bytes, download_accessible).

    data-size-source="file": exact size in the title attribute, e.g. "32,960,540 bytes".
    data-size-source="database": rounded value ("6 MB*"), file not downloadable.
    """
    tag = details.select_one('.download-size')
    if tag is None:
        logger.error("Missing required element: .download-size")
        sys.exit(1)

    source = tag.get('data-size-source')
    if source == 'database':
        return None, False
    if source == 'file':
        title = tag.get('title')
        if not isinstance(title, str):
            logger.error("Missing title on .download-size (source=file)")
            sys.exit(1)
        return int(title.split()[0].replace(',', '')), True

    logger.error("Unknown data-size-source: %r", source)
    sys.exit(1)


def get_trle_level(lid: int, card_mode=False) -> TrleTombll:
    """Get all level info from an trle info level page."""
    soup = scrape_common.get_soup(trle_level_url(lid))
    title_tag = soup.select_one('h2#level-detail-title')
    if title_tag is None:
        logger.error("Missing required Tag: h2#level-detail-title")
        sys.exit(1)
    details_tag = soup.select_one('dl.level-detail-facts')
    if details_tag is None:
        logger.error("Missing required Tag: dl level-detail-facts")
        sys.exit(1)

    # Must exist
    zip_files: list[ZipFile] = []
    size, download_ok = _download_size(details_tag)
    if not download_ok:
        zip_files.append(_download_list(lid))
    else:
        url = parse_header_attribute(get_trle_download_https_header(lid), "Location")
        if size is None:
            logger.error("Missing download size attribute.")
            sys.exit(1)

        zip_files.append(ZipFile().from_trle_url(url, size))

    if not card_mode:
        large_screens = get_trle_large_screens(soup)  # list[Picture]
        body = get_trle_body(soup)  # str
        walkthrough = get_trle_walkthrough(lid)  # str
    else:
        large_screens = []
        body = ""
        walkthrough = ""

    return TrleTombll(
        title=title_tag.get_text(strip=True) if title_tag else "",  # str
        authors=_level_authors(soup),  # list[str]
        type_=_labeled(details_tag, 'Engine'),  # str
        class_=_labeled(details_tag, 'Class'),  # str
        release=_required(details_tag, '.level-release-date'),  # str
        difficulty=_optional(details_tag, '.level-fact-difficulty'),  # str
        duration=_optional(details_tag, '.level-fact-duration'),  # str
        screen=get_trle_cover(lid),  # Picture
        large_screens=large_screens,  # list[Picture]
        zip_files=zip_files,  # list[ZipFile]
        trle_id=lid,  # int
        body=body,  # str
        walkthrough=walkthrough  # str
    )
