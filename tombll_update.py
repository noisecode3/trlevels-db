"""
All Update queries.

Only pure queries and sometimes json data here.
"""
import json

import tombll_common
from data_factory import TrleLevel, TrleTombll


def database_level(data: TrleTombll, level_id, con):
    """Update an existing Level entry and return its associated infoID.

    Args:
        data (TrleTombll): Level data; only 'body' and 'walkthrough' are used.
        level_id (int): The ID of the Level to be updated.
        con (sqlite3.Connection): SQLite database connection.

    Returns:
        int: The associated infoID of the updated Level.
    """
    query = "UPDATE Level SET body = ?, walkthrough = ? WHERE LevelID = ?"
    arg = (data.body, data.walkthrough, level_id)
    tombll_common.query_run(query, arg, con)

    query = "SELECT infoID FROM Level WHERE LevelID = ?"
    return tombll_common.query_return_id(query, (level_id,), con)


def database_info(data: TrleLevel, info_id, con):
    """Update an existing Info record with new level metadata.

    Args:
        data (TrleLevel): Level metadata (title, release, difficulty,
                           duration, type, class_).
        info_id (int): The InfoID of the record to update.
        con (sqlite3.Connection): SQLite database connection.
    """
    info_difficulty_id, info_duration_id, info_class_id, info_type_id = \
        tombll_common.validate_info_ids(data, con)

    query = '''
        UPDATE Info
        SET title = ?, release = ?, difficulty = ?, duration = ?, type = ?, class = ?
        WHERE InfoID = ?
    '''
    arg = (
        data.title,
        data.release,
        info_difficulty_id,
        info_duration_id,
        info_type_id,
        info_class_id,
        info_id,
    )
    tombll_common.query_run(query, arg, con)


def database_level_zip_file_list(zip_files, level_id, con):
    """Call Update ZipFiles list procedure."""
    rows = json.dumps([
        {"name": z.name, "url": z.url, "size": z.size,
         "md5sum": z.md5sum, "version": z.version, "release": z.release}
        for z in zip_files
    ])
    with con:
        con.execute("INSERT INTO update_zip_files (level_id, rows) VALUES (?, ?)",
                    (level_id, rows))


def database_level_authors_list(authors, level_id, con):
    """Call Update level authors list procedure."""
    with con:
        con.execute(
            "INSERT INTO update_authors (level_id, rows) VALUES (?, ?)",
            (level_id, json.dumps(sorted(set(authors)))),
        )
