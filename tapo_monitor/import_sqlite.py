"""Copy an existing SQLite event history into the configured PostgreSQL database."""
import argparse
from datetime import datetime
from pathlib import Path
import sqlite3
from contextlib import closing

from sqlalchemy import insert, select, text
from tapo_monitor.config import Settings
from tapo_monitor.store import EventStore, events, person_checks, hand_checks


def import_history(source, database):
    if getattr(database, 'drivername', None) != 'postgresql+psycopg':
        raise ValueError('Configure a PostgreSQL destination before importing.')
    copied = 0
    with closing(sqlite3.connect(source.resolve().as_uri() + '?mode=ro', uri=True)) as legacy:
        legacy.row_factory = sqlite3.Row
        rows = legacy.execute('SELECT id, received_at, kind, motion_ratio FROM events ORDER BY id')
        with closing(EventStore(database)) as store, store.engine.begin() as conn:
            conn.execute(text('LOCK TABLE events IN EXCLUSIVE MODE'))
            for row in rows:
                values = dict(row)
                values['received_at'] = datetime.fromisoformat(values['received_at'])
                existing = conn.execute(select(events).where(events.c.id == row['id'])).mappings().one_or_none()
                if existing is None:
                    conn.execute(insert(events).values(**values))
                    copied += 1
                elif dict(existing) != values:
                    raise ValueError(f"Different event already uses ID {row['id']}. Import rolled back.")
            for table in (person_checks, hand_checks):
                present = legacy.execute(
                    "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table.name,)
                ).fetchone()
                if not present:
                    continue
                for check in legacy.execute(f'SELECT event_id, detected, score FROM {table.name}'):
                    values = dict(check)
                    values['detected'] = bool(values['detected'])
                    existing = conn.execute(select(table).where(
                        table.c.event_id == check['event_id'])).mappings().one_or_none()
                    if existing is None:
                        conn.execute(insert(table).values(**values))
                    elif dict(existing) != values:
                        raise ValueError(f"Different {table.name} result for event {check['event_id']}. Import rolled back.")
            if copied:
                conn.execute(text("SELECT setval(pg_get_serial_sequence('events','id'), MAX(id)) FROM events"))
    return copied


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    args = parser.parse_args()
    print(f'Imported {import_history(args.source, Settings.from_env().database)} events.')


if __name__ == '__main__':
    main()
