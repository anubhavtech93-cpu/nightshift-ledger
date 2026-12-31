# NightShift Ledger

A private, offline command-line ledger for shift workers who need to track
overnight hours and estimated gross pay. It records each shift in a local
SQLite database and imports/exports a simple CSV. No account or network is
required.

## Run

Requires Python 3.9 or newer; there are no third-party dependencies. In this
folder:

```sh
python3 nightshift.py add 2026-12-31T22:00 2027-01-01T06:00 --break-minutes 30 --rate 125.50
python3 nightshift.py list
python3 nightshift.py summary
```

On Windows, use `py` instead of `python3`. The example records 450 paid
minutes and 941.25 currency units of gross pay. Times use the local wall clock
in `YYYY-MM-DDTHH:MM` format; enter the next day's date for overnight shifts.
Use `--db path/to/ledger.sqlite3` **before** the command to select a different
database. The default is `nightshift.sqlite3` in your current directory.

## Import and export

```sh
python3 nightshift.py export shifts.csv
python3 nightshift.py --db restored.sqlite3 import shifts.csv
python3 nightshift.py --db restored.sqlite3 summary
```

The CSV header must be exactly `start,end,break_minutes,hourly_rate`, in that
order. Example:

```csv
start,end,break_minutes,hourly_rate
2026-12-31T22:00,2027-01-01T06:00,30,125.50
```

Imports are atomic: an invalid or overlapping row rejects the whole file.
Export refuses to overwrite an existing file. Adjacent shifts are allowed;
overlapping shifts are rejected. A shift must be longer than its break and at
most 24 hours.

## Calculation notes

- Rates use at most two decimal places. Internally they are stored as integer
  hundredths of a currency unit.
- Pay is calculated from paid minutes and rounded half-up to the nearest
  hundredth **per shift**; the summary adds those rounded amounts.
- This is a simple gross estimate, not a payroll system. It does not calculate
  tax, overtime, premiums, or deductions. It uses wall-clock time and does not
  account for daylight-saving transitions; check those shifts separately.
- The database and exports can contain personal work information. Keep them
  private and back them up as needed.

## Tests

```sh
python3 -m unittest -v test_nightshift.py
```

Tests use temporary databases and cover overnight work, rounding, validation,
overlap rejection, CSV round trips and atomic import failure.

Built with AI assistance; review the calculations against your own payroll rules
before relying on them.
