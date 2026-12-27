"""Make database file for trle.net and TRCustoms.org."""
from __future__ import annotations

import json
import sqlite3


def run():
    """Run the main funtion for the module and create the database."""
    connection = sqlite3.connect('tombll.db')
    c = connection.cursor()

    c.execute('''
    CREATE TABLE Version (
        id INTEGER PRIMARY KEY CHECK (id = 1),
        value TEXT
    )''')

    c.execute('''INSERT INTO Version (id, value) VALUES (1, '0.9.0')''')

    c.execute('''
    CREATE TRIGGER limit_singleton
    BEFORE INSERT ON Version
    WHEN (SELECT COUNT(*) FROM Version) >= 1
    BEGIN
        SELECT RAISE(FAIL, 'Only one record is allowed.');
    END;''')

    _tables(c)
    _static_data(c)
    _procedures(c)
    _game_files(c)

    connection.commit()
    connection.close()


def _tables(c: sqlite3.Cursor) -> None:
    # Level Info ---------------------------------------------------------------
    c.execute('''
    CREATE TABLE Info (
        InfoID INTEGER PRIMARY KEY AUTOINCREMENT NOT NULL,
        title TEXT NOT NULL,
        release DATE NOT NULL,
        difficulty INT,
        duration INT,
        type INT NOT NULL,
        class INT,
        trleID INT UNIQUE,
        trcustomsID INT UNIQUE,
        FOREIGN KEY (difficulty) REFERENCES InfoDifficulty(InfoDifficultyID),
        FOREIGN KEY (duration) REFERENCES InfoDuration(InfoDurationID),
        FOREIGN KEY (type) REFERENCES InfoType(InfoTypeID),
        FOREIGN KEY (class) REFERENCES InfoClass(InfoClassID)
    )''')

    c.execute('''
    CREATE TABLE Level (
        LevelID INTEGER PRIMARY KEY AUTOINCREMENT NOT NULL,
        body TEXT NOT NULL,
        walkthrough TEXT NOT NULL,
        infoID INTEGER NOT NULL,
        FOREIGN KEY (infoID) REFERENCES Info(InfoID)
    )''')

    c.execute('''
    CREATE TABLE InfoDifficulty (
        InfoDifficultyID INTEGER PRIMARY KEY AUTOINCREMENT NOT NULL,
        value TEXT NOT NULL UNIQUE
    )''')

    c.execute('''
    CREATE TABLE InfoDuration (
        InfoDurationID INTEGER PRIMARY KEY AUTOINCREMENT NOT NULL,
        value TEXT NOT NULL UNIQUE
    )''')

    c.execute('''
    CREATE TABLE InfoType (
        InfoTypeID INTEGER PRIMARY KEY AUTOINCREMENT NOT NULL,
        value TEXT NOT NULL UNIQUE
    )''')

    c.execute('''
    CREATE TABLE InfoClass (
        InfoClassID INTEGER PRIMARY KEY AUTOINCREMENT NOT NULL,
        value TEXT NOT NULL UNIQUE
    )''')

    c.execute('''
    CREATE TRIGGER IF NOT EXISTS trig_level_before_delete
    BEFORE DELETE ON Level
    BEGIN
        DELETE FROM Screens WHERE levelID = OLD.LevelID;
        DELETE FROM ZipList WHERE levelID = OLD.LevelID;
        DELETE FROM TagList WHERE levelID = OLD.LevelID;
        DELETE FROM GenreList WHERE levelID = OLD.LevelID;
        DELETE FROM AuthorList WHERE levelID = OLD.LevelID;
        DELETE FROM LevelFileList WHERE levelID = OLD.LevelID;
    END;''')

    c.execute('''
    CREATE TRIGGER IF NOT EXISTS trig_level_after_delete
    AFTER DELETE ON Level
    BEGIN
        DELETE FROM Info WHERE InfoID = OLD.infoID;
    END;''')

    # Author -------------------------------------------------------------------
    c.execute('''
    CREATE TABLE Author (
        AuthorID INTEGER PRIMARY KEY AUTOINCREMENT NOT NULL,
        value TEXT NOT NULL UNIQUE
    )''')

    c.execute('''
    CREATE TABLE AuthorList (
        authorID INTEGER NOT NULL,
        levelID INTEGER NOT NULL,
        PRIMARY KEY (authorID, levelID),
        FOREIGN KEY (authorID) REFERENCES Author(AuthorID),
        FOREIGN KEY (levelID) REFERENCES Level(LevelID)
    )''')

    c.execute('''
    CREATE TRIGGER IF NOT EXISTS trig_authorlist_delete
    AFTER DELETE ON AuthorList
    BEGIN
        DELETE FROM Author
        WHERE AuthorID = OLD.authorID
          AND NOT EXISTS (SELECT 1 FROM AuthorList WHERE authorID = OLD.authorID);
    END;''')

    # Pictures -----------------------------------------------------------------
    c.execute('''
    CREATE TABLE Picture (
        PictureID INTEGER PRIMARY KEY AUTOINCREMENT NOT NULL,
        md5sum TEXT NOT NULL UNIQUE,
        phash INTEGER NOT NULL UNIQUE,
        data BLOB NOT NULL
    )''')

    c.execute('''
    CREATE TABLE Screens (
        pictureID INTEGER NOT NULL,
        levelID INTEGER NOT NULL,
        position INTEGER NOT NULL,
        PRIMARY KEY (pictureID, levelID),
        UNIQUE (levelID, position),
        FOREIGN KEY (pictureID) REFERENCES Picture(PictureID),
        FOREIGN KEY (levelID) REFERENCES Level(LevelID)
    )''')

    c.execute('''
    CREATE TRIGGER IF NOT EXISTS trig_screens_delete
    AFTER DELETE ON Screens
    BEGIN
        DELETE FROM Picture
        WHERE PictureID = OLD.pictureID
          AND NOT EXISTS (SELECT 1 FROM Screens WHERE pictureID = OLD.pictureID);
    END;''')

    # Zip Files ----------------------------------------------------------------
    c.execute('''
    CREATE TABLE Zip (
        ZipID INTEGER PRIMARY KEY AUTOINCREMENT NOT NULL,
        name TEXT NOT NULL UNIQUE,
        size INT,
        md5sum TEXT,
        url TEXT NOT NULL UNIQUE,
        version INT,
        release DATE
    )''')

    c.execute('''
    CREATE TABLE ZipList (
        zipID INTEGER NOT NULL,
        levelID INTEGER NOT NULL,
        PRIMARY KEY (zipID, levelID),
        FOREIGN KEY (zipID) REFERENCES Zip(ZipID),
        FOREIGN KEY (levelID) REFERENCES Level(LevelID)
    )''')

    c.execute('''
    CREATE TRIGGER IF NOT EXISTS trig_ziplist_delete
    AFTER DELETE ON ZipList
    BEGIN
        DELETE FROM Zip
        WHERE ZipID = OLD.zipID
          AND NOT EXISTS (SELECT 1 FROM ZipList WHERE zipID = OLD.zipID);
    END;''')

    # Game Files ---------------------------------------------------------------
    c.execute('''
    CREATE TABLE Game (
        GameID INTEGER PRIMARY KEY AUTOINCREMENT NOT NULL,
        name TEXT NOT NULL
    )''')

    c.execute('''
    CREATE TABLE File (
        FileID INTEGER PRIMARY KEY AUTOINCREMENT NOT NULL,
        md5sum TEXT NOT NULL,
        path TEXT NOT NULL,
        UNIQUE (md5sum, path)
    )''')

    c.execute('''
    CREATE TABLE LevelFileList (
        fileID INTEGER NOT NULL,
        levelID INTEGER NOT NULL,
        PRIMARY KEY (fileID, levelID),
        FOREIGN KEY (fileID) REFERENCES File(FileID),
        FOREIGN KEY (levelID) REFERENCES Level(LevelID)
    )''')

    c.execute('''
    CREATE TRIGGER IF NOT EXISTS trig_levelfilelist_delete
    AFTER DELETE ON LevelFileList
    BEGIN
        DELETE FROM File
        WHERE FileID = OLD.fileID
          AND NOT EXISTS (SELECT 1 FROM LevelFileList WHERE fileID = OLD.fileID);
    END;''')

    c.execute('''
    CREATE TABLE GameFileList (
        fileID INTEGER NOT NULL,
        gameID INTEGER NOT NULL,
        PRIMARY KEY (fileID, gameID),
        FOREIGN KEY (fileID) REFERENCES File(FileID),
        FOREIGN KEY (gameID) REFERENCES Game(GameID)
    )''')

    # Tags ---------------------------------------------------------------------
    c.execute('''
    CREATE TABLE Tag (
        TagID INTEGER PRIMARY KEY AUTOINCREMENT NOT NULL,
        value TEXT NOT NULL UNIQUE
    )''')

    c.execute('''
    CREATE TABLE TagList (
        tagID INTEGER NOT NULL,
        levelID INTEGER NOT NULL,
        PRIMARY KEY (tagID, levelID),
        FOREIGN KEY (tagID) REFERENCES Tag(TagID),
        FOREIGN KEY (levelID) REFERENCES Level(LevelID)
    )''')

    c.execute('''
    CREATE TRIGGER IF NOT EXISTS trig_taglist_delete
    AFTER DELETE ON TagList
    BEGIN
        DELETE FROM Tag
        WHERE TagID = OLD.tagID
          AND NOT EXISTS (SELECT 1 FROM TagList WHERE tagID = OLD.tagID);
    END;''')

    # Genre --------------------------------------------------------------------
    c.execute('''
    CREATE TABLE Genre (
        GenreID INTEGER PRIMARY KEY AUTOINCREMENT NOT NULL,
        value TEXT NOT NULL UNIQUE
    )''')

    c.execute('''
    CREATE TABLE GenreList (
        genreID INTEGER NOT NULL,
        levelID INTEGER NOT NULL,
        PRIMARY KEY (genreID, levelID),
        FOREIGN KEY (genreID) REFERENCES Genre(GenreID),
        FOREIGN KEY (levelID) REFERENCES Level(LevelID)
    )''')

    c.execute('''
    CREATE TRIGGER IF NOT EXISTS trig_genrelist_delete
    AFTER DELETE ON GenreList
    BEGIN
        DELETE FROM Genre
        WHERE GenreID = OLD.genreID
          AND NOT EXISTS (SELECT 1 FROM GenreList WHERE genreID = OLD.genreID);
    END;''')


def _static_data(c: sqlite3.Cursor) -> None:
    info_class_values = [
        ('Alien/Space',), ('Atlantis',), ('Base/Lab',), ('Cambodia',),
        ('Castle',), ('Cave/Cat',), ('City',), ('Coastal',), ('Cold/Snowy',),
        ('Desert',), ('Easter',), ('Egypt',), ('Fantasy/Surreal',), ('Home',),
        ('Ireland',), ('Joke',), ('Jungle',), ('Kids',), ('Library',),
        ('Mystery/Horror',), ('nc',), ('Nordic/Celtic',), ('Oriental',),
        ('Persia',), ('Pirates',), ('Remake',), ('Rome/Greece',), ('Ship',),
        ('Shooter',), ('South America',), ('South Pacific',), ('Steampunk',),
        ('Train',), ('Venice',), ('Wild West',), ('Xmas',), ('Young Lara',)
    ]
    c.executemany("INSERT INTO InfoClass (value) VALUES (?)", info_class_values)

    difficulty_values = [
        ('easy',), ('medium',), ('challenging',), ('very challenging',)
    ]
    c.executemany("INSERT INTO InfoDifficulty (value) VALUES (?)", difficulty_values)

    type_values = [
        ('TR1',), ('TR2',), ('TR3',), ('TR4',), ('TR5',), ('TEN',)
    ]
    c.executemany("INSERT INTO InfoType (value) VALUES (?)", type_values)

    duration_values = [
        ('short',), ('medium',), ('long',), ('very long',)
    ]
    c.executemany("INSERT INTO InfoDuration (value) VALUES (?)", duration_values)


def _procedures(c: sqlite3.Cursor) -> None:
    c.executescript('''
    -- update_zip_files(level_id, rows)
    -- rows = JSON array: [{"name", "url", "size", "md5sum", "version", "release"}, ...]
    CREATE VIEW IF NOT EXISTS update_zip_files AS
    SELECT NULL AS level_id, NULL AS rows WHERE 0;

    CREATE TRIGGER IF NOT EXISTS trg_update_zip_files
    INSTEAD OF INSERT ON update_zip_files
    BEGIN
        -- Unlink zips not in the new set (orphaned Zip rows are removed
        -- by trig_ziplist_delete)
        DELETE FROM ZipList
        WHERE levelID = NEW.level_id
          AND zipID NOT IN (
              SELECT z.ZipID
              FROM Zip z
              JOIN json_each(NEW.rows) j
                ON z.name = json_extract(j.value, '$.name')
               AND z.url  = json_extract(j.value, '$.url')
          );

        -- Create missing zips (name and url are UNIQUE)
        INSERT OR IGNORE INTO Zip (name, size, md5sum, url, version, release)
        SELECT json_extract(j.value, '$.name'),
               json_extract(j.value, '$.size'),
               json_extract(j.value, '$.md5sum'),
               json_extract(j.value, '$.url'),
               json_extract(j.value, '$.version'),
               json_extract(j.value, '$.release')
        FROM json_each(NEW.rows) j;

        -- Link them to the level
        INSERT OR IGNORE INTO ZipList (zipID, levelID)
        SELECT z.ZipID, NEW.level_id
        FROM Zip z
        JOIN json_each(NEW.rows) j
          ON z.name = json_extract(j.value, '$.name')
         AND z.url  = json_extract(j.value, '$.url');
    END;

    -- update_authors(level_id, rows)
    -- rows = JSON array of author names: ["A", "B"]
    CREATE VIEW IF NOT EXISTS update_authors AS
    SELECT NULL AS level_id, NULL AS rows WHERE 0;

    CREATE TRIGGER IF NOT EXISTS trg_update_authors
    INSTEAD OF INSERT ON update_authors
    BEGIN
        INSERT OR IGNORE INTO Author (value)
        SELECT j.value FROM json_each(NEW.rows) j;

        INSERT OR IGNORE INTO AuthorList (authorID, levelID)
        SELECT a.AuthorID, NEW.level_id
        FROM Author a
        WHERE a.value IN (SELECT j.value FROM json_each(NEW.rows) j);

        -- Orphaned Author rows are removed by trig_authorlist_delete
        DELETE FROM AuthorList
        WHERE levelID = NEW.level_id
          AND authorID NOT IN (
              SELECT a.AuthorID FROM Author a
              WHERE a.value IN (SELECT j.value FROM json_each(NEW.rows) j)
          );
    END;

    CREATE TABLE Popcnt (
        b    INTEGER PRIMARY KEY,   -- byte 0..255
        bits INTEGER NOT NULL
    );

    WITH RECURSIVE n(i) AS (SELECT 0 UNION ALL SELECT i + 1 FROM n WHERE i < 255)
    INSERT INTO Popcnt
    SELECT i, (i & 1) + ((i >> 1) & 1) + ((i >> 2) & 1) + ((i >> 3) & 1)
            + ((i >> 4) & 1) + ((i >> 5) & 1) + ((i >> 6) & 1) + ((i >> 7) & 1)
    FROM n;

    -- add_screen(level_id, position, md5sum, phash, data [, max_dist])
    -- phash = signed 64-bit INTEGER, max_dist defaults to 9
    CREATE VIEW IF NOT EXISTS add_screen AS
    SELECT NULL AS level_id, NULL AS position, NULL AS md5sum, NULL AS phash,
           NULL AS data, NULL AS max_dist WHERE 0;

    CREATE TRIGGER IF NOT EXISTS trg_add_screen
    INSTEAD OF INSERT ON add_screen
    BEGIN
        -- Insert only if there is no md5 match and no near duplicate
        INSERT INTO Picture (md5sum, phash, data)
        SELECT NEW.md5sum, NEW.phash, NEW.data
        WHERE NOT EXISTS (SELECT 1 FROM Picture WHERE md5sum = NEW.md5sum)
          AND NOT EXISTS (
              SELECT 1
              FROM Picture pic
              CROSS JOIN (SELECT 0 AS s UNION ALL SELECT 8 UNION ALL SELECT 16
                          UNION ALL SELECT 24 UNION ALL SELECT 32 UNION ALL SELECT 40
                          UNION ALL SELECT 48 UNION ALL SELECT 56) sh
              JOIN Popcnt pc
                ON pc.b = (((pic.phash | NEW.phash) & ~(pic.phash & NEW.phash)) >> sh.s) & 255
              GROUP BY pic.PictureID
              HAVING SUM(pc.bits) <= COALESCE(NEW.max_dist, 9)
          );

        -- Link: exact md5 match first (indexed), otherwise the nearest picture
        INSERT OR IGNORE INTO Screens (pictureID, levelID, position)
        SELECT COALESCE(
                   (SELECT PictureID FROM Picture WHERE md5sum = NEW.md5sum),
                   (SELECT pic.PictureID
                    FROM Picture pic
                    CROSS JOIN (SELECT 0 AS s UNION ALL SELECT 8 UNION ALL SELECT 16
                                UNION ALL SELECT 24 UNION ALL SELECT 32 UNION ALL SELECT 40
                                UNION ALL SELECT 48 UNION ALL SELECT 56) sh
                    JOIN Popcnt pc
                      ON pc.b = (((pic.phash | NEW.phash) & ~(pic.phash & NEW.phash)) >> sh.s) & 255
                    GROUP BY pic.PictureID
                    HAVING SUM(pc.bits) <= COALESCE(NEW.max_dist, 9)
                    ORDER BY SUM(pc.bits), pic.PictureID
                    LIMIT 1)
               ),
               NEW.level_id, NEW.position;
    END;
    ''')


def _game_files(c: sqlite3.Cursor) -> None:
    # Add Game File data
    for i in range(1, 6):
        # Load data from JSON file
        with open(f'data/fileList-TR{i}.json', 'r', encoding='utf-8') as json_file:
            file_info = json.load(json_file)

        name = file_info.get("name")

        c.execute("INSERT INTO Game (name) VALUES (?)", (name,))
        game_id = c.lastrowid

        file_data_list = file_info.get("file_data_list")

        for entry in file_data_list:
            relative_path = entry.get("filename")
            file_md5 = entry.get("md5sum")

            if relative_path and file_md5:
                # Check if the file with the same md5sum already exists in File table
                c.execute(
                    "SELECT FileID FROM File WHERE md5sum = ? AND path = ?",
                    (file_md5, relative_path)
                )
                existing_file = c.fetchone()

                if existing_file:
                    # File already exists, use the existing FileID
                    file_id = existing_file[0]
                    print(
                        "File with md5sum %s and path %s already exists. Using existing FileID: %s",
                        file_md5,
                        relative_path,
                        file_id
                    )
                else:
                    # File doesn't exist, insert it into File table
                    c.execute(
                        "INSERT INTO File (md5sum, path) VALUES (?, ?)",
                        (file_md5, relative_path)
                    )
                    file_id = c.lastrowid
                    print(f"Inserted new file with md5sum {file_md5}. New FileID: {file_id}")

                try:
                    # Check if the combination of fileID and gameID already exists in GameFileList
                    c.execute(
                        "SELECT 1 FROM GameFileList WHERE fileID = ? AND gameID = ?",
                        (file_id, game_id)
                    )
                    existing_combination = c.fetchone()

                    if not existing_combination:
                        # Combination doesn't exist, insert it into GameFileList
                        c.execute(
                            "INSERT INTO GameFileList (fileID, gameID) VALUES (?, ?)",
                            (file_id, game_id)
                        )
                    else:
                        # Combination already exists, print a message or handle it as needed
                        print(
                            f"Combination of FileID {file_id} and LevelID {game_id} "
                            "already exists in GameFileList. Skipping insertion."
                        )

                except sqlite3.IntegrityError as file_list_error:
                    # Print more details about the uniqueness violation
                    print(f"Uniqueness violation in GameFileList: {file_list_error}")
                    print(f"FileID: {file_id}, LevelID: {game_id}")
