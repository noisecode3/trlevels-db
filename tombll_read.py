"""
All Read queries.

Only pure queries and sometimes json data here.
"""
from __future__ import annotations

import sqlite3

import tombll_common
from data_factory import TrleLevel, TrlePage, TrleTombll, ZipFile


def database_author_list(level_id, con):
    """
    Get a list of author entries associated with a specific level.

    This function queries the database to retrieve all unique authors
    linked to the given level via the `AuthorList` relation. The results
    are fetched and returned.

    Args:
        level_id (int): The ID of the level for which to retrieve authors.
        con (sqlite3.Connection): An active SQLite database connection.

    Returns:
        None: List of all authors.
    """
    query = '''
        SELECT Author.value FROM AuthorList
        JOIN Author ON AuthorList.authorID = Author.AuthorID
        WHERE AuthorList.levelID = ?
    '''
    return tombll_common.query_return_everything(query, (level_id, ), con)


def database_level_list(con):
    """
    Retrieve and returns a list of level information.

    This function executes a SQL query that joins multiple tables
    (`Level`, `Info`, `AuthorList`, and `Author`) to get the relevant
    data for each level. It then iterates over the query results and prints each row.

    Args:
        con (sqlite3.Connection): An open SQLite database connection.

    Returns:
        List: List of all levels.
    """
    query = '''
        SELECT Info.trleID, Info.Title, Author.value
        FROM Level
        JOIN Info ON Level.infoID = Info.InfoID
        JOIN AuthorList ON Level.LevelID = AuthorList.levelID
        JOIN Author ON AuthorList.authorID = Author.AuthorID
        GROUP BY Level.LevelID
    '''
    return tombll_common.query_return_everything(query, None, con)


def database_zip_list(level_id, con):
    """
    Get all ZIP files associated with a specific level.

    Queries the database for all unique ZIP files linked to the given
    level via the `ZipList` relation.

    Args:
        level_id (int): The ID of the level for which to retrieve ZIP files.
        con (sqlite3.Connection): An active SQLite database connection.

    Returns:
        list[ZipFile]: One ZipFile per unique zip, empty list if none exist.
    """
    query = '''
        SELECT Zip.name, Zip.size, Zip.md5sum, Zip.url, Zip.version, Zip.release
        FROM Level
        JOIN ZipList ON Level.LevelID = ZipList.levelID
        JOIN Zip ON ZipList.zipID = Zip.ZipID
        WHERE Level.LevelID = ?
    '''
    rows = tombll_common.query_return_everything(query, (level_id, ), con)
    return [ZipFile.from_row(row) for row in rows or []]


def database_zip_id_list(level_id: int, zip_name: str, con: sqlite3.Connection) -> int | None:
    """
    Get a list of ZIP file ids for data validation.

    Args:
        level_id (int): The ID of the level for which to retrieve ZIP files.
        zip_name (str): Zip file name.
        con (sqlite3.Connection): An active SQLite database connection.

    Returns:
        int: None or ZipID int.
    """
    query = '''
        SELECT Zip.ZipID
        FROM Level
        JOIN ZipList ON Level.LevelID = ZipList.levelID
        JOIN Zip ON ZipList.zipID = Zip.ZipID
        WHERE Level.LevelID = ? AND Zip.name = ?
    '''
    return tombll_common.query_return_id(
        query,
        (level_id, zip_name),
        con
    )


def database_level_id(trle_id, con):
    """
    Get level ID form TRLE lid.

    This function queries the 'Info' table using the given `trle_id` to determine
    if the level is already present. It helps avoid inserting duplicates.

    Args:
        trle_id (int or str): The TRLE level ID to check for existence.
        con (sqlite3.Connection): An active SQLite database connection.

    Returns:
        int: ID number if the level ID exists in the database, None otherwise.
    """
    query = '''
        SELECT Level.LevelID FROM Level
        JOIN Info ON Level.infoID = Info.InfoID
        WHERE Info.trleID = ?
    '''
    return tombll_common.query_return_id(
        query,
        (trle_id, ),
        con
    )


def database_info_id(trle_id, con):
    """
    Get info ID form TRLE lid.

    Args:
        trle_id (int or str): The TRLE level ID to check for existence.
        con (sqlite3.Connection): An active SQLite database connection.

    Returns:
        int: ID number if the level ID exists in the database, None otherwise.
    """
    query = '''
        SELECT infoID FROM Info
        WHERE Info.trleID = ?
    '''
    return tombll_common.query_return_id(query, (trle_id,), con)


def has_multivalued_field(trle_id, con):
    """
    Get the number of level records for a TRLE ID.

    Counts distinct Info records, so multiple authors don't inflate the count.

    Args:
        trle_id (int or str): The TRLE level ID to target.
        con (sqlite3.Connection): An active SQLite database connection.

    Returns:
        int: Number of records for the TRLE ID (0 if none exist).
    """
    query = '''
        SELECT COUNT(DISTINCT Info.InfoID)
        FROM Info
        INNER JOIN Level ON (Info.InfoID = Level.infoID)
        INNER JOIN AuthorList ON (Level.LevelID = AuthorList.levelID)
        INNER JOIN Author ON (Author.AuthorID = AuthorList.authorID)
        INNER JOIN InfoType ON (InfoType.InfoTypeID = Info.type)
        WHERE Info.trleID = ?
    '''
    result = tombll_common.query_return_everything(query, (trle_id, ), con)
    return result[0][0]


def get_level_rows(trle_id: int | str, con: sqlite3.Connection) -> TrleTombll | None:
    """
    Get one record per level for a TRLE ID, with all authors collected in a list.

    Args:
        trle_id (int or str): The TRLE level ID to target.
        con (sqlite3.Connection): An active SQLite database connection.

    Returns:
        TrleTombll: One TrleTombll with from row per records.
    """
    query = '''
        SELECT
            Info.trleID,
            Info.title,
            (
                -- Correlated subquery: collect authors for this Info record only,
                -- so other joins can't duplicate names
                SELECT GROUP_CONCAT(name, char(31))
                FROM (
                    SELECT DISTINCT Author.value AS name
                    FROM Level
                    INNER JOIN AuthorList ON (Level.LevelID = AuthorList.levelID)
                    INNER JOIN Author ON (Author.AuthorID = AuthorList.authorID)
                    WHERE Level.infoID = Info.InfoID
                    ORDER BY Author.value
                )
            ) AS authors,
            InfoType.value       AS type,
            InfoClass.value      AS class,
            InfoDifficulty.value AS difficulty,
            InfoDuration.value   AS duration,
            Info.release
        FROM Info
        INNER JOIN InfoType ON (InfoType.InfoTypeID = Info.type)
        LEFT JOIN InfoClass ON (InfoClass.InfoClassID = Info.class)
        LEFT JOIN InfoDifficulty ON (InfoDifficulty.InfoDifficultyID = Info.difficulty)
        LEFT JOIN InfoDuration ON (InfoDuration.InfoDurationID = Info.duration)
        WHERE Info.trleID = ?
          -- Keep the original INNER JOIN semantics: skip records without authors
          AND EXISTS (
              SELECT 1
              FROM Level
              INNER JOIN AuthorList ON (Level.LevelID = AuthorList.levelID)
              WHERE Level.infoID = Info.InfoID
          )
    '''
    rows = tombll_common.query_return_everything(query, (trle_id, ), con)
    return TrleTombll.from_row(rows[0]) if rows else None


def database_author_ids(level_id, con):
    """
    Get author ID form level ID.

    This function queries the 'AuthorList' table using the given `level_id`
    to determine if the author is already present. It helps avoid inserting
    duplicates when updating.

    Args:
        level_id (int or str): The level ID to.
        con (sqlite3.Connection): An active SQLite database connection.

    Returns:
        list of int: ID numbers if the level exists in the database, None otherwise.
    """
    query = '''
        SELECT AuthorList.authorID FROM AuthorList
        JOIN Author ON AuthorList.authorID = Author.AuthorID
        WHERE AuthorList.levelID = ?
    '''
    return tombll_common.query_return_everything(query, (level_id, ), con)


def database_genre_ids(level_id, con):
    """
    Get genre ID form level ID.

    This function queries the 'GenreList' table using the given `level_id`
    to determine if the genre is already present. It helps avoid inserting
    duplicates when updating.

    Args:
        level_id (int or str): The level ID to.
        con (sqlite3.Connection): An active SQLite database connection.

    Returns:
        list of int: ID numbers if the level exists in the database, None otherwise.
    """
    query = '''
        SELECT GenreList.genreID FROM GenreList
        JOIN Genre ON GenreList.genreID = Genre.GenreID
        WHERE GenreList.levelID = ?
    '''
    return tombll_common.query_return_everything(query, (level_id, ), con)


def database_picture_ids(level_id, con):
    """
    Get a list of pictures entries associated with a specific level.

    This function queries the database to retrieve all unique pictures
    linked to the given level via the `Screens` relation. The results
    are fetched and returned.

    Args:
        level_id (int): The ID of the level for which to retrieve ZIP files.
        con (sqlite3.Connection): An active SQLite database connection.

    Returns:
        List of int: List of all pictures IDs.
    """
    query = '''
        SELECT Screens.pictureID
        FROM Level
        JOIN Screens ON Level.LevelID = Screens.levelID
        WHERE Level.LevelID = ?
    '''
    return tombll_common.query_return_everything(query, (level_id, ), con)


def database_cover_id(trle_id, con):
    """
    Get a cover picture id number specific level.

    This function queries the database to retrieve all unique pictures
    linked to the given level via the `Screens` relation. The results
    are fetched and returned.

    Args:
        level_id (int): The ID of the level for which to retrieve ZIP files.
        con (sqlite3.Connection): An active SQLite database connection.

    Returns:
        List of int: List of all pictures IDs.
    """
    query = '''
        SELECT Picture.PictureID
        FROM Info
        INNER JOIN Level ON (Info.InfoID = Level.infoID)
        INNER JOIN Screens ON (Level.LevelID = Screens.levelID)
        INNER JOIN Picture ON (Screens.pictureID = Picture.PictureID)
        WHERE Info.trleID = ? AND Screens.position = 0
    '''
    return tombll_common.query_return_everything(query, (trle_id, ), con)


def database_tag_ids(level_id, con):
    """
    Get tag ID form level ID.

    This function queries the 'TagList' table using the given `level_id`
    to determine if the tag is already present. It helps avoid inserting
    duplicates when updating.

    Args:
        level_id (int or str): The level ID to.
        con (sqlite3.Connection): An active SQLite database connection.

    Returns:
        list of int: ID numbers if the level exists in the database, None otherwise.
    """
    query = '''
        SELECT TagList.tagID FROM TagList
        JOIN Tag ON TagList.tagID = Tag.TagID
        WHERE TagList.levelID = ?
    '''
    return tombll_common.query_return_everything(query, (level_id, ), con)


def database_total_records_offset(con):
    """Get page offset by trle date."""
    return int(tombll_common.query_return_everything('''
        SELECT COUNT(DISTINCT Info.InfoID)
        FROM Info
        INNER JOIN Level ON Info.InfoID = Level.infoID
        INNER JOIN AuthorList ON Level.LevelID = AuthorList.levelID
        INNER JOIN Author ON Author.AuthorID = AuthorList.authorID
        INNER JOIN InfoType ON InfoType.InfoTypeID = Info.type
    ''', None, con)[0][0])


def trle_page(offset, con, limit=20, sort_latest_first=False):
    """Get a trle page."""
    page = TrlePage(offset=offset)
    result = []

    page.records_total = database_total_records_offset(con)

    if sort_latest_first:
        result = tombll_common.query_return_everything('''
            SELECT
                Info.trleID,
                (
                    SELECT GROUP_CONCAT(value, '|')
                    FROM (
                        SELECT Author.value AS value
                        FROM Level
                        INNER JOIN AuthorList ON AuthorList.levelID = Level.LevelID
                        INNER JOIN Author ON Author.AuthorID = AuthorList.authorID
                        WHERE Level.infoID = Info.InfoID
                        ORDER BY Author.value COLLATE NOCASE
                    )
                ),
                Info.title,
                InfoDifficulty.value,
                InfoDuration.value,
                InfoClass.value,
                InfoType.value,
                Info.release
            FROM Info
            LEFT JOIN InfoDifficulty ON (InfoDifficulty.InfoDifficultyID = Info.difficulty)
            LEFT JOIN InfoDuration ON (InfoDuration.InfoDurationID = Info.duration)
            LEFT JOIN InfoClass ON (InfoClass.InfoClassID = Info.class)
            INNER JOIN InfoType ON (InfoType.InfoTypeID = Info.type)
            ORDER BY Info.release DESC, Info.trleID DESC
            LIMIT ? OFFSET ?
            ''', (limit, offset), con)
    else:
        result = tombll_common.query_return_everything('''
            SELECT
                Info.trleID,
                (
                    SELECT GROUP_CONCAT(value, '|')
                    FROM (
                        SELECT Author.value AS value
                        FROM Level
                        INNER JOIN AuthorList ON AuthorList.levelID = Level.LevelID
                        INNER JOIN Author ON Author.AuthorID = AuthorList.authorID
                        WHERE Level.infoID = Info.InfoID
                        ORDER BY Author.value COLLATE NOCASE
                    )
                ),
                Info.title,
                InfoDifficulty.value,
                InfoDuration.value,
                InfoClass.value,
                InfoType.value,
                Info.release
            FROM Info
            LEFT JOIN InfoDifficulty ON (InfoDifficulty.InfoDifficultyID = Info.difficulty)
            LEFT JOIN InfoDuration ON (InfoDuration.InfoDurationID = Info.duration)
            LEFT JOIN InfoClass ON (InfoClass.InfoClassID = Info.class)
            INNER JOIN InfoType ON (InfoType.InfoTypeID = Info.type)
            ORDER BY Info.release ASC, Info.trleID ASC
            LIMIT ? OFFSET ?
            ''', (limit, offset), con)

    for row in result:
        page.levels.append(TrleLevel(
            trle_id=int(row[0]),
            authors=row[1].split('|'),
            title=row[2],
            difficulty=row[3] or "",
            duration=row[4] or "",
            class_=row[5] or "",
            type_=row[6],
            release=row[7],
        ))

    return page


def trle_cover_picture(trle_id, con):
    """Get TRLE cover picture."""
    query = '''
        SELECT
            Picture.data
        FROM Info
        INNER JOIN Level ON (Info.InfoID = Level.infoID)
        INNER JOIN Screens ON (Level.LevelID = Screens.levelID)
        INNER JOIN Picture ON (Screens.pictureID = Picture.PictureID)
        WHERE Info.trleID = ? AND Screens.position = 0
    '''
    return tombll_common.query_return_everything(query, (trle_id, ), con)[0][0]
