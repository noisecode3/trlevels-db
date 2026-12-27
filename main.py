"""Main loop for CLI menu like interfaces."""
from __future__ import annotations

import logging
import os
import sqlite3
import sys

import make_tombll_database
import scrape_trle
import tombll_manage_data
import tombll_read
import tombll_view

# Set up logging
logging.basicConfig(level=logging.DEBUG, format='%(asctime)s %(levelname)s:%(message)s')
logging.getLogger("requests").setLevel(logging.DEBUG)
logger = logging.getLogger(__name__)




def show_menu():
    """Print main menu."""
    print("\nPlease select a command:")
    print("1. new - Create a new empty index database and add static data")
    print("2. new - Create a new full index database, without info and walkthrough data")
    print("3. new - Create a new full index database, with info and walkthrough data")
    print("4. update - Insert missing TRLE card records")
    print("5. update - Insert missing TRLE full records with info and walkthrough")
    print("6. resync all - Update or remove every record to mirror TRLE")
    print("7. trle - Run https TRLE")
    print("8. trle_local - Run TRLE local")
    print("0. Exit")


def main_menu():
    """Display the start options."""
    while True:
        show_menu()
        choice = input("Enter your choice: ").strip()

        if choice == "1":
            make_tombll_database.run()
        elif choice == "2":
            make_tombll_database.run()
            update_level_cards()
        elif choice == "3":
            make_tombll_database.run()
            # update_levels()
        elif choice == "4":
            update_level_cards()
        elif choice == "5":
            pass
            # tombll_view.update_levels()
        elif choice == "6":
            print("Not Implemented...")
        elif choice == "7":
            tombll_view.scrape_trle_index()
        elif choice == "8":
            tombll_view.local_trle_index()
        elif choice in ("0", "q"):
            print("Exiting...")
            sys.exit(0)
        else:
            print("Invalid choice, please try again.")


if __name__ == '__main__':
    main_menu()
