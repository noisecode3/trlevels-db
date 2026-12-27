"""Manage data for the tombll database."""
from __future__ import annotations

import json
import logging
import os
import sqlite3
import sys
from pathlib import Path

import make_tombll_database
import scrape_trle
import tombll_common
import tombll_create
import tombll_delete
import tombll_read
import tombll_update
from data_factory import TrleLevel, TrlePage, TrleTombll, ZipFile

# Set up logging
logging.basicConfig(level=logging.DEBUG, format='%(asctime)s %(levelname)s:%(message)s')
logging.getLogger("requests").setLevel(logging.DEBUG)
logger = logging.getLogger(__name__)


def print_info():
    """Print help info."""
    help_text = """
Usage: python3 tombll_manage_data.py [options]
  Options:
      make_database create a tombll.db file

      -l    List level records
      -a    [lid] Add or Update a level record
      -aj   [File] Add or Update from a json file
      -ac   [lid] Add or update a level card record (without info and walkthrough)
      -rm   [lid] Remove one level record
      -sc   [do to] Sync cards orded by date, do=trleveldb-offset-up to=trle-offset-down

      -sj   [lid File] save level to a json file
      -scj  [lid File] save level card to a json file

      -ld   [lid] List download files records
      -ad   [lid Zip.name Zip.size Zip.md5sum, Zip.url, Zip.version, Zip.release]
      -rd   [lid Zip.name] Remove one zip file record for a level
"""
    print(help_text.strip())


def list_levels():
    """Retrieve and prints a list of level information."""
    # Fetch all rows
    con = tombll_common.database_make_connection()
    results = tombll_read.database_level_list(con)
    con.close()

    # Iterate over the results and print each row
    for row in results:
        print(row)


def add_level_data(data: TrleTombll):
    """."""
    con = tombll_common.database_make_connection()
    level_id = tombll_read.database_level_id(data.trle_id, con)

    tombll_common.database_begin_write(con)
    if level_id is not None:
        # data is not the same but trle_id is the same
        level_card = tombll_read.get_level_rows(data.trle_id, con)
        if level_card is not None and level_card is not data and \
                level_card.trle_id == data.trle_id:
            tombll_update.database_level(data, level_id, con)
            print(f"lid {data.trle_id} with title \"{data.title}\" updated successfully.")
    else:
        level_id = tombll_create.database_level(data, con)
        print(f"lid {data.trle_id} with title \"{data.title}\" added successfully.")

    tombll_update.database_level_zip_file_list(data.zip_files, level_id, con)
    tombll_update.database_level_authors_list(data.authors, level_id, con)
    tombll_create.database_screen(data.screen, level_id, con)
    tombll_create.database_screens(data.large_screens, level_id, con)
    tombll_common.database_commit_and_close(con)


def add_level(lid: int):
    """Add a level by taking the lid number."""
    data = scrape_trle.get_trle_level(lid)
    add_level_data(data)


def save_json_level(lid: int):
    """Save a level to a json file on disk by taking the lid number."""
    data = scrape_trle.get_trle_level(lid)
    data.save_images(Path("."))
    data_json = data.to_json()
    path = Path(f"./{lid}.json")

    if data_json['title']:
        with open(path, mode='w', encoding='utf-8') as json_file:
            json.dump(data_json, json_file, indent=2, ensure_ascii=False)
        print(
            f"lid {lid} with title \"{data_json['title']}\" "
            f"saved to {path} successfully."
        )
    else:
        print(f"lid {lid} was an empty page.")


def save_json_level_card(lid: int):
    """Save a level card to a json file on disk by taking the lid number."""
    data = scrape_trle.get_trle_level(lid, card_mode=True)
    data.save_images(Path("."))
    data_json = data.to_json()
    path = Path(f"./{lid}.json")

    if data_json['title']:
        with open(path, mode='w', encoding='utf-8') as json_file:
            json.dump(data_json, json_file, indent=2, ensure_ascii=False)
        print(
            f"lid {lid} with title \"{data_json['title']}\" "
            f"saved to {path} successfully."
        )
    else:
        print(f"lid {lid} was an empty page.")


def add_file(path: Path):
    """Add a level from a json file on disk."""
    data = tombll_common.get_tombll_json(str(path))
    trle_data = TrleTombll().from_json(data, Path("."))
    add_level_data(trle_data)


def get_start_end_pages(trle_offset: int = 0, database_offset: int | None = None):
    """Get a start and end page."""
    if database_offset is None:
        db_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tombll.db')
        con = sqlite3.connect(db_path)
        database_page_offset = tombll_read.database_total_records_offset(con)
        con.close()
    else:
        database_page_offset = database_offset

    trle_start_page = \
        scrape_trle.get_trle_page(
            trle_offset,
            sort_last_created_first=True,
            perpage=5
        )
    trle_end_page = \
        scrape_trle.get_trle_page(
            database_page_offset,
            sort_last_created_first=False,
            perpage=20
        )

    return (trle_start_page, trle_end_page)


def add_level_card_data(data: TrleLevel):
    """Add a level from data structure."""
    con = tombll_common.database_make_connection()
    level_id = tombll_read.database_level_id(data.trle_id, con)

    tombll_common.database_begin_write(con)
    if level_id is not None:
        # data is not the same but trle_id is the same
        database_level_card = tombll_read.get_level_rows(data.trle_id, con)
        if database_level_card is not None and database_level_card.trle_id == data.trle_id:
            tombll_update.database_level(data.to_tombll(), level_id, con)
    else:
        level_id = tombll_create.database_level(data.to_tombll(), con)

    tombll_update.database_level_zip_file_list([data.zip_file], level_id, con)
    tombll_update.database_level_authors_list(data.authors, level_id, con)
    tombll_create.database_screen(data.screen, level_id, con)
    tombll_common.database_commit_and_close(con)


def add_level_card_by_lid(lid: int):
    """Add a level card by taking the lid number."""
    data = scrape_trle.get_trle_level(lid, card_mode=True)

    if data.title:
        add_level_card_data(TrleLevel().set_trle_tombll(data))
        print(f"lid {lid} card with title \"{data.title}\" added successfully.")
    else:
        print(f"lid {lid} was an empty page.")


def add_level_card_range(
        trle_start_page: TrlePage, trle_end_page: TrlePage):
    """Add a level card by taking a lid range."""
    overlap = 0
    start_lids = {level.trle_id for level in trle_start_page.levels}

    for level in trle_end_page.levels:
        add_level_card_data(level)
        if level.trle_id in start_lids:
            overlap += 1

    return overlap > 0


def sync_cards(do: int = 0, to: int | None = None):
    """
    Update the database by getting the missing last card records.

    Get a local page from the database and compare it to a scraped page from trle.net.
    Then add all the level cards in the range from one page to another.
    """
    trle_start_page, trle_end_page = get_start_end_pages(do, to)
    while not add_level_card_range(trle_start_page, trle_end_page):
        db_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tombll.db')
        con = sqlite3.connect(db_path)
        database_page_offset = tombll_read.database_total_records_offset(con)
        con.close()
        trle_end_page = \
            scrape_trle.get_trle_page(
                database_page_offset,
                sort_last_created_first=False,
                perpage=20
            )


def remove_level(lid):
    """Remove a level from the database by taking the lid number."""
    con = tombll_common.database_make_connection()
    level_id = tombll_read.database_level_id(lid, con)
    if level_id:
        tombll_common.database_begin_write(con)
        tombll_delete.database_level(level_id, con)
        tombll_common.database_commit_and_close(con)
        print(f"lid {lid} removed successfully.")
    else:
        print(f"No lid {lid} number like that.")


def remove_download(lid: int, zip_file_name: str):
    """Remove a zip file from the database by taking the lid number and file name."""
    con = tombll_common.database_make_connection()
    level_id = tombll_read.database_level_id(lid, con)
    if level_id:
        zip_file_id = tombll_read.database_zip_id_list(level_id, zip_file_name, con)
        if zip_file_id:
            tombll_common.database_begin_write(con)
            tombll_delete.database_zip_file(zip_file_id, level_id,  con)
            tombll_common.database_commit_and_close(con)
            print(f"lid {lid} {zip_file_name} file removed successfully.")
        else:
            print("File not found in database.")


def add_download(lid: int, zip_file: ZipFile):
    """Add a download file to a level by taking the lid number."""
    con = tombll_common.database_make_connection()
    level_id = tombll_read.database_level_id(lid, con)
    if level_id:
        tombll_common.database_begin_write(con)
        tombll_create.database_zip_file(zip_file, level_id, con)
        tombll_common.database_commit_and_close(con)


def list_downloads(lid):
    """Print a list of ZIP file entries associated with a specific level."""
    # Fetch all rows
    con = tombll_common.database_make_connection()
    level_id = tombll_read.database_level_id(lid, con)
    results = tombll_read.database_zip_list(level_id, con)
    con.close()

    # Print each row in the result
    for row in results:
        print(row)


if __name__ == "__main__":
    number_of_argument = len(sys.argv)
    if number_of_argument == 1:
        print_info()
        sys.exit(1)

    if (sys.argv[1] == "-h" and number_of_argument == 2):
        print_info()
        sys.exit(1)

    # make_database
    if (sys.argv[1] == "make_database" and number_of_argument == 2):
        make_tombll_database.run()
    # -l    List level records
    if (sys.argv[1] == "-l" and number_of_argument == 2):
        list_levels()
    # -a    [lid] Add or Update a level record
    elif (sys.argv[1] == "-a" and number_of_argument == 3):
        add_level(int(sys.argv[2]))
    # -aj   [File] Add or Update from a json file
    elif (sys.argv[1] == "-aj" and number_of_argument == 3):
        add_file(Path(str(sys.argv[2])))
    # -ac   [lid] Add or update a level card record (without info and walkthrough)
    elif (sys.argv[1] == "-ac" and number_of_argument == 3):
        add_level_card_by_lid(int(sys.argv[2]))
    # -rm   [lid] Remove one level record
    elif (sys.argv[1] == "-rm" and number_of_argument == 3):
        remove_level(int(sys.argv[2]))
    # -sc   [do to] Sync cards orded by date, do=trleveldb-offset-up to=trle-offset-down
    elif (sys.argv[1] == "-sc" and number_of_argument <= 4):
        if number_of_argument == 2:
            sync_cards()
        if number_of_argument == 3:
            sync_cards(do=int(sys.argv[2]))
        if number_of_argument == 4:
            sync_cards(do=int(sys.argv[2]), to=int(sys.argv[3]))
    # -sj   [lid] save level to a json file
    elif (sys.argv[1] == "-sj" and number_of_argument == 3):
        save_json_level(int(sys.argv[2]))
    # -scj  [lid] save level card to a json file
    elif (sys.argv[1] == "-scj" and number_of_argument == 3):
        save_json_level_card(int(sys.argv[2]))
    # -ld   [lid] List download files records
    elif (sys.argv[1] == "-ld" and number_of_argument == 3):
        list_downloads(int(sys.argv[2]))
    # -ad   [lid Zip.name Zip.size Zip.md5sum, Zip.url, Zip.version, Zip.release]
    elif (sys.argv[1] == "-ad" and number_of_argument == 9):
        add_download(int(sys.argv[2]), ZipFile(sys.argv[3], int(sys.argv[4]),
                                               sys.argv[5], sys.argv[6],
                                               sys.argv[7], sys.argv[8]))
    # -rd   [lid Zip.name] Remove one zip file record for a level
    elif (sys.argv[1] == "-rd" and number_of_argument == 4):
        remove_download(int(sys.argv[2]), sys.argv[3])
    else:
        print_info()
