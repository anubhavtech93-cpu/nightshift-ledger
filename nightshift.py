#!/usr/bin/env python3
"""Local shift ledger. Times are naive local wall times, to minute precision."""
import argparse
import csv
import sqlite3
import sys
from datetime import datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path

FIELDS = ("start", "end", "break_minutes", "hourly_rate")


def parse_time(value):
    try:
        parsed = datetime.strptime(value, "%Y-%m-%dT%H:%M")
        if parsed.strftime("%Y-%m-%dT%H:%M") != value:
            raise ValueError
        return parsed
    except ValueError:
        raise ValueError("Use YYYY-MM-DDTHH:MM for local times.") from None


def rate_minor(value):
    try:
        n = Decimal(value)
        if not n.is_finite() or n < 0 or n > Decimal("10000000") or n.as_tuple().exponent < -2:
            raise ValueError
        return int(n * 100)
    except (InvalidOperation, ValueError):
        raise ValueError("Hourly rate must be 0–10000000 with at most two decimals.") from None


def validate(start, end, break_minutes, hourly_rate):
    a, b = parse_time(start), parse_time(end)
    duration = int((b - a).total_seconds() // 60)
    if not 0 < duration <= 1440:
        raise ValueError("Shift must end after it starts and last at most 24 hours.")
    try:
        if not str(break_minutes).isdigit():
            raise ValueError
        pause = int(break_minutes)
    except ValueError:
        raise ValueError("Break must be a nonnegative whole number of minutes.") from None
    if pause >= duration:
        raise ValueError("Break must be shorter than the shift.")
    return (start, end, pause, rate_minor(hourly_rate))


def minutes(row):
    start, end, pause, _ = row
    return int((parse_time(end) - parse_time(start)).total_seconds() // 60) - pause


def pay_minor(row):
    return int((Decimal(minutes(row)) * row[3] / 60).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def money(value):
    return f"{Decimal(value) / 100:.2f}"


def connect(path):
    db = sqlite3.connect(path)
    db.execute("""CREATE TABLE IF NOT EXISTS shifts (
        id INTEGER PRIMARY KEY, start TEXT NOT NULL, end TEXT NOT NULL,
        break_minutes INTEGER NOT NULL, rate_minor INTEGER NOT NULL
    )""")
    return db


def insert(db, row):
    start, end, pause, rate = row
    if db.execute("SELECT 1 FROM shifts WHERE start < ? AND end > ? LIMIT 1", (end, start)).fetchone():
        raise ValueError(f"Shift overlaps an existing shift: {start} to {end}.")
    db.execute("INSERT INTO shifts(start,end,break_minutes,rate_minor) VALUES (?,?,?,?)", row)


def rows(db):
    return db.execute("SELECT start,end,break_minutes,rate_minor FROM shifts ORDER BY start").fetchall()


def main(argv=None):
    parser = argparse.ArgumentParser(description="Local shift hours and pay ledger")
    parser.add_argument("--db", default="nightshift.sqlite3", help="SQLite file (default: nightshift.sqlite3)")
    sub = parser.add_subparsers(dest="command", required=True)
    add = sub.add_parser("add", help="Record a shift")
    add.add_argument("start")
    add.add_argument("end")
    add.add_argument("--break-minutes", default="0")
    add.add_argument("--rate", required=True, help="Hourly rate in currency units")
    sub.add_parser("list", help="List recorded shifts")
    sub.add_parser("summary", help="Show total paid minutes and gross pay")
    imp = sub.add_parser("import", help="Import CSV atomically; reject overlaps")
    imp.add_argument("file", type=Path)
    exp = sub.add_parser("export", help="Export shifts to a new CSV file")
    exp.add_argument("file", type=Path)
    args = parser.parse_args(argv)
    db = None
    try:
        db = connect(args.db)
        with db:
            if args.command == "add":
                row = validate(args.start, args.end, args.break_minutes, args.rate)
                insert(db, row)
                print(f"Added: {minutes(row)} paid minutes, gross {money(pay_minor(row))}")
            elif args.command == "list":
                print("Start | End | Break min | Paid min | Rate | Gross")
                for row in rows(db):
                    print(f"{row[0]} | {row[1]} | {row[2]} | {minutes(row)} | {money(row[3])} | {money(pay_minor(row))}")
            elif args.command == "summary":
                entries = rows(db)
                print(f"Shifts: {len(entries)}")
                print(f"Paid time: {sum(minutes(r) for r in entries)} minutes")
                print(f"Gross pay: {money(sum(pay_minor(r) for r in entries))}")
            elif args.command == "import":
                count = 0
                with args.file.open(encoding="utf-8-sig", newline="") as f:
                    reader = csv.DictReader(f)
                    if reader.fieldnames != list(FIELDS):
                        raise ValueError("CSV header must be start,end,break_minutes,hourly_rate in that order.")
                    for line, record in enumerate(reader, 2):
                        try:
                            if None in record or any(v is None for v in record.values()):
                                raise ValueError("Wrong number of columns.")
                            insert(db, validate(*(record[k] for k in FIELDS)))
                        except ValueError as e:
                            raise ValueError(f"CSV line {line}: {e}") from None
                        count += 1
                print(f"Imported {count} shifts.")
            else:
                # Exclusive creation avoids overwriting an existing file.
                with args.file.open("x", encoding="utf-8", newline="") as f:
                    writer = csv.writer(f)
                    writer.writerow(FIELDS)
                    for a, b, pause, rate in rows(db):
                        writer.writerow((a, b, pause, money(rate)))
                print(f"Exported to {args.file}")
        return 0
    except (ValueError, OSError, sqlite3.Error, csv.Error) as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1
    finally:
        if db is not None:
            db.close()


if __name__ == "__main__":
    sys.exit(main())
