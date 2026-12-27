"""Common tombll database calls."""
from __future__ import annotations

import json
import logging
import os
import sqlite3
import sys

logger = logging.getLogger(__name__)


def database_make_connection() -> sqlite3.Connection:
    """
    Get a connection to the database.

    Returns:
        (sqlite3.Connection): An open SQLite database connection.

    """
    con = sqlite3.connect(os.path.dirname(os.path.abspath(__file__)) + '/tombll.db', timeout=10)
    con.cursor().execute('PRAGMA foreign_keys = ON')
    return con


def database_begin_write(con) -> None:
    """
    Run this before you call commit() when you write data as a starting point.

    If there is an data base error it will role back and exit the program.
    If it comes back sane you should run con.commit()

    Args:
        con (sqlite3.Connection): An open SQLite database connection.

    """
    con.cursor().execute('BEGIN;')


def database_commit_and_close(con) -> None:
    """
    Commit and close in one line or just run close if you only read data.

    Args:
        con (sqlite3.Connection): An open SQLite database connection.

    """
    con.commit()
    con.close()


def get_tombll_json(path: str) -> dict:
    """Load and parse a JSON file from a specified path.

    Attempts to open and read a JSON file, parsing its content into a dictionary.
    Exit on errors for file not found, JSON decoding issues, and other I/O problems.

    Args:
        path (str): The path to the JSON file.

    Returns:
        dict: Parsed content of the JSON file.

    Exits:
        Logs an error and exits the program if the file cannot be read or parsed.
    """
    try:
        # Open the file with UTF-8 encoding
        with open(path, mode='r', encoding='utf-8') as json_file:
            try:
                # Parse and return JSON content
                return json.load(json_file)
            except json.JSONDecodeError as json_error:
                # Log and exit if JSON content is invalid
                logger.error("Error decoding JSON from file '%s': %s", path, json_error)
                sys.exit(1)
    except FileNotFoundError:
        # Log and exit if file is not found
        logger.error("File not found: '%s'", path)
        sys.exit(1)
    except OSError as file_error:
        # Log and exit if any other I/O error occurs
        logger.error("I/O error occurred while opening file '%s': %s", path, file_error)
        sys.exit(1)


def query_return_everything(
            query: str, params: tuple | None, con: sqlite3.Connection) -> list[tuple]:
    """
    Execute a SQL query using the provided connection and returns all resulting rows.

    This function is primarily intended for SELECT or other queries that produce a result set.
    It uses `fetchall()` to retrieve all results from the executed query.

    If a database error occurs, the error is logged, any open transaction is rolled back,
    and the program exits with an error status.

    Args:
        query (str): The SQL query to execute. Expected to be a SELECT or similar.
        params (tuple or None): A tuple of parameters to safely bind to the query.
        con (sqlite3.Connection): An open SQLite database connection.

    Returns:
        list: A list of rows resulting from the query. Each row is a tuple.
              Returns an empty list if no rows match.

    Exits:
        Logs an error and exits the program if a sqlite3.DatabaseError occurs.

    Example:
        result = query_return_everything("SELECT * FROM users WHERE age > ?", (18,), con)
    """
    cursor = con.cursor()

    try:
        if params:
            # Execute the query with the given parameters
            cursor.execute(query, params)
        else:
            # Execute the query without parameters
            cursor.execute(query)

        # Return all rows from the query result
        return cursor.fetchall()

    except sqlite3.DatabaseError as db_error:
        # Log the error, rollback any changes, and exit the program
        logger.error("Database error occurred during query execution: %s", db_error)
        con.rollback()
        sys.exit(1)


def query_return_id(query: str, params: tuple | None, con: sqlite3.Connection) -> int | None:
    """Execute a SQL query and return an ID.

    If the query is an INSERT, this function returns the last inserted row ID.
    For other queries, it fetches and returns the first integer result, if it exists and is
    non-negative.

    If a database error occurs, the error is logged, any open transaction is rolled back,
    and the program exits with an error status.

    Args:
        query (str): SQL query to execute.
        params (tuple or None): Parameters for the query.
        con (sqlite3.Connection): SQLite database connection.

    Returns:
        int or None: The ID from the query result, or None if not found.

    Exits:
        Logs an error and exits if a database error occurs.
    """
    cursor = con.cursor()
    try:
        if params:
            # Execute the query with the given parameters
            cursor.execute(query, params)
        else:
            # Execute the query without parameters
            cursor.execute(query)

        # Check if it's an INSERT query to return the last inserted row ID
        if query.strip().upper().startswith("INSERT"):
            return cursor.lastrowid

        # For non-INSERT queries, fetch and validate the first result
        result = cursor.fetchone()
        if result and isinstance(result[0], int) and result[0] >= 0:
            return result[0]

        return None  # Return None if no valid ID is found

    except sqlite3.DatabaseError as db_error:
        # Log the database error, rollback and exit
        logger.error("Database error occurred: %s", db_error)
        con.rollback()
        sys.exit(1)


def query_run(query: str, params: tuple | None, con: sqlite3.Connection) -> None:
    """Execute a SQL query with the provided parameters.

    If a database error occurs, the error is logged, any open transaction is rolled back,
    and the program exits with an error status.

    Args:
        query (str): The SQL query to execute.
        params (tuple or None): Parameters to substitute in the SQL query.
        con (sqlite3.Connection): SQLite database connection.

    Exits:
        Logs an error and exits if a database error occurs.
    """
    cursor = con.cursor()
    try:
        if params:
            # Execute the query with the given parameters
            cursor.execute(query, params)
        else:
            # Execute the query without parameters
            cursor.execute(query)

    except sqlite3.DatabaseError as db_error:
        logger.error("Database error occurred: %s", db_error)
        con.rollback()
        sys.exit(1)


def make_empty_null(value):
    """Convert empty strings or zero float values to None.

    Args:
        value: The value to check, which can be a string, float, or other types.

    Returns:
        None if the value is an empty string or exactly 0.0; otherwise, returns the original value.
    """
    if value in ("", 0.0, 0):
        return None
    return value


def validate_info_ids(data, con):
    """Return (difficulty, duration, class, type) IDs for the given data."""

    def resolve(value, query):
        if isinstance(value, str) and value:
            if value.isdecimal():
                return int(value)

            info_id = query_return_id(query, (value,), con)
            if info_id is not None:
                return info_id

        # None, "" and 0 all mean unset
        if not value or value < 0:
            return None
        return value

    return (
        resolve(data.difficulty, "SELECT InfoDifficultyID FROM InfoDifficulty WHERE value = ?"),
        resolve(data.duration, "SELECT InfoDurationID FROM InfoDuration WHERE value = ?"),
        resolve(data.class_, "SELECT InfoClassID FROM InfoClass WHERE value = ?"),
        resolve(data.type_, "SELECT InfoTypeID FROM InfoType WHERE value = ?"),
    )
