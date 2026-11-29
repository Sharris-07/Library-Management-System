"""Safely seed a small, repeatable LMS demonstration catalogue.

Run from the repository root:
    python -m backend.seed_demo_data

The script is additive and idempotent. It never deletes or overwrites existing records.
"""
from datetime import datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from backend.app import create_app
from backend.app.database import initialize_database
from backend.app.extensions import mongo


BOOKS = [
    ("Clean Code", ["Robert C. Martin"], "Prentice Hall", 2008, "Software Engineering"),
    ("Introduction to Algorithms", ["Thomas H. Cormen", "Charles E. Leiserson", "Ronald L. Rivest", "Clifford Stein"], "MIT Press", 2022, "Algorithms"),
    ("Design Patterns", ["Erich Gamma", "Richard Helm", "Ralph Johnson", "John Vlissides"], "Addison-Wesley", 1994, "Software Engineering"),
    ("Operating System Concepts", ["Abraham Silberschatz", "Peter B. Galvin", "Greg Gagne"], "Wiley", 2018, "Operating Systems"),
    ("Computer Networking: A Top-Down Approach", ["James Kurose", "Keith Ross"], "Pearson", 2021, "Systems and Networks"),
    ("Database System Concepts", ["Abraham Silberschatz", "Henry F. Korth", "S. Sudarshan"], "McGraw-Hill", 2019, "Databases"),
    ("Artificial Intelligence: A Modern Approach", ["Stuart Russell", "Peter Norvig"], "Pearson", 2021, "Artificial Intelligence"),
    ("Python Crash Course", ["Eric Matthes"], "No Starch Press", 2023, "Programming"),
    ("The Pragmatic Programmer", ["David Thomas", "Andrew Hunt"], "Addison-Wesley", 2019, "Software Engineering"),
    ("Computer Organization and Design", ["David A. Patterson", "John L. Hennessy"], "Morgan Kaufmann", 2020, "Computer Architecture"),
]


def main():
    app = create_app()
    try:
        with app.app_context():
            db = mongo.db
            initialize_database(db)
            now = datetime.now(timezone.utc)

            location = db["library_locations"].find_one({"code": "LMS-DEMO"})
            if location is None:
                location_doc = {
                    "name": "LMS Demo Library",
                    "code": "LMS-DEMO",
                    "address": "Heidelberg, Germany (demonstration location)",
                    "timezone": "Europe/Berlin",
                    "is_active": True,
                    "created_at": now,
                    "updated_at": now,
                }
                result = db["library_locations"].insert_one(location_doc)
                location_doc["_id"] = result.inserted_id
                location = location_doc
                print("Created demonstration library location.")
            else:
                print("Demonstration library location already exists.")

            added_books = 0
            added_copies = 0
            for index, (title, authors, publisher, year, category) in enumerate(BOOKS, start=1):
                book = db["books"].find_one({"title": title, "publisher": publisher})
                if book is None:
                    document = {
                        "title": title,
                        "authors": authors,
                        "publisher": publisher,
                        "publication_year": year,
                        "category": category,
                        "description": "Demonstration catalogue record for the Smart LMS project.",
                        "language": "English",
                        "created_at": now,
                        "updated_at": now,
                    }
                    result = db["books"].insert_one(document)
                    document["_id"] = result.inserted_id
                    book = document
                    added_books += 1

                for copy_number in (1, 2):
                    accession = f"DEMO-{index:03d}-{copy_number:02d}"
                    existing = db["book_copies"].find_one({"accession_number": accession})
                    if existing is None:
                        db["book_copies"].insert_one({
                            "book_id": book["_id"],
                            "library_id": location["_id"],
                            "accession_number": accession,
                            "status": "AVAILABLE",
                            "shelf_location": f"DEMO-{index:03d}",
                            "condition_note": "Demonstration copy",
                            "created_at": now,
                            "updated_at": now,
                        })
                        added_copies += 1

            berlin = ZoneInfo("Europe/Berlin")
            tomorrow = datetime.now(berlin).date() + timedelta(days=1)
            added_slots = 0
            for day_offset in (0, 1, 2):
                day = tomorrow + timedelta(days=day_offset)
                for hour in (9, 14):
                    start_local = datetime.combine(day, time(hour=hour), tzinfo=berlin)
                    end_local = start_local + timedelta(hours=1)
                    start_utc = start_local.astimezone(timezone.utc)
                    exists = db["entry_slots"].find_one({
                        "library_id": location["_id"],
                        "starts_at": start_utc,
                    })
                    if exists is None:
                        db["entry_slots"].insert_one({
                            "library_id": location["_id"],
                            "starts_at": start_utc,
                            "ends_at": end_local.astimezone(timezone.utc),
                            "capacity": 30,
                            "booked_count": 0,
                            "status": "OPEN",
                            "created_at": now,
                            "updated_at": now,
                        })
                        added_slots += 1

            print(f"Added {added_books} book titles, {added_copies} physical copies, and {added_slots} future entry slots.")
            print("Existing records were preserved. Student accounts must be created through the registration page.")
            return 0
    finally:
        mongo.close()


if __name__ == "__main__":
    raise SystemExit(main())
