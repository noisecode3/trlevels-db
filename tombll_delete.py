"""
All Delete queries.

Only pure queries and sometimes json data here.
"""
from __future__ import annotations

import sqlite3

from tombll_common import query_run


def database_level(level_id: int, con: sqlite3.Connection) -> None:
    """
    Remove a level and all its associated data from the database.

    This function executes a series of SQL queries to remove all data related to a level:
    including entries in `Picture`, `Zip`, `Tag`, `Genre`, `Author`, and their respective
    middle tables (`Screens`, `ZipList`, `TagList`, `GenreList`, `AuthorList`), as well
    as its `Info` and `Level` records.

    Args:
        level_id (int): The ID of the level in the Level table.
        con (sqlite3.Connection): An open SQLite database connection.

    Returns:
        None

    Example:
        remove_level(6)  # Removes level with ID 6 from the database.
    """
    query_run('DELETE FROM Level WHERE LevelID = ?;', (level_id, ), con)


def database_author(author_id: int, level_id: int, con: sqlite3.Connection) -> None:
    """
    Delete a Author only if it's linked to level ID.

    Deleting the entry in the AuthorList middle table.
    Then remove the corresponding Author record.

    Args:
        author_id (int): The ID of the author in Author table.
        level_id (int): The ID of the level in the Level table.
        con (sqlite3.Connection): An open SQLite database connection.

    Returns:
        None
    """
    query = '''
        DELETE FROM AuthorList
        WHERE authorID = ? AND levelID = ?
    '''
    query_run(query, (author_id, level_id), con)


def database_genre(genre_id: int, level_id: int, con: sqlite3.Connection) -> None:
    """
    Delete a Genre only if it's linked to level ID.

    Deleting the entry in the GenreList middle table.
    Then remove the corresponding genre record.

    Args:
        genre_id (int): The ID of the genre in Genre table.
        level_id (int): The ID of the level in the Level table.
        con (sqlite3.Connection): An open SQLite database connection.

    Returns:
        None
    """
    query = '''
        DELETE FROM GenreList
        WHERE genreID = ? AND levelID = ?
    '''
    query_run(query, (genre_id, level_id), con)


def database_tag(tag_id: int, level_id: int, con: sqlite3.Connection) -> None:
    """
    Delete a Tag only if it's linked to level ID.

    Deleting the entry in the TagList middle table.
    Then remove the corresponding tag record.

    Args:
        tag_id (int): The ID of the tag in Tag table.
        level_id (int): The ID of the level in the Level table.
        con (sqlite3.Connection): An open SQLite database connection.

    Returns:
        None
    """
    query = '''
        DELETE FROM TagList
        WHERE tagID = ? AND levelID = ?
    '''
    query_run(query, (tag_id, level_id), con)


def database_picture(picture_id: int, level_id: int, con: sqlite3.Connection) -> None:
    """
    Delete a Picture only if it's linked to level ID.

    Deleting the entry in Screens middle table.
    Then remove the corresponding picture record.

    Args:
        picture_id (int): The ID of the picture in Picture table.
        level_id (int): The ID of the level in the Level table.
        con (sqlite3.Connection): An open SQLite database connection.

    Returns:
        None
    """
    query = '''
        DELETE FROM Screens
        WHERE pictureID = ? AND levelID = ?
    '''
    query_run(query, (picture_id, level_id), con)


def database_zip_file(zip_id: int, level_id: int, con: sqlite3.Connection) -> None:
    """
    Delete a Zip file only if it's linked to level ID.

    Deleting the entry in ZipList middle table
    Then remove the corresponding zip file record.

    Args:
        zip_id (int): The ID of the zip file in Zip table.
        level_id (int): The ID of the level in the Level table.
        con (sqlite3.Connection): An open SQLite database connection.

    Returns:
        None
    """
    query = '''
        DELETE FROM ZipList
        WHERE zipID = ? AND levelID = ?
    '''
    query_run(query, (zip_id, level_id), con)
