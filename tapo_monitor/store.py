from datetime import datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy import (Boolean, Column, DateTime, Float, ForeignKey, Index, Integer, MetaData, Table,
                        Text, URL, create_engine, func, insert, select)

metadata = MetaData()
# Keep the ISO timestamps used by the original on-disk SQLite schema.
timestamp_type = Text().with_variant(DateTime(timezone=True), 'postgresql')
events = Table(
    'events', metadata,
    Column('id', Integer, primary_key=True),
    Column('received_at', timestamp_type, nullable=False),
    Column('kind', Text, nullable=False),
    Column('motion_ratio', Float),
)
Index('ix_events_kind_id', events.c.kind, events.c.id)
Index('ix_events_kind_received_at', events.c.kind, events.c.received_at)


person_checks = Table(
    'person_checks', metadata,
    Column('event_id', ForeignKey('events.id'), primary_key=True),
    Column('detected', Boolean, nullable=False),
    Column('score', Float, nullable=False),
)


hand_checks = Table(
    'hand_checks', metadata,
    Column('event_id', ForeignKey('person_checks.event_id'), primary_key=True),
    Column('detected', Boolean, nullable=False),
    Column('score', Float, nullable=False),
)


class EventStore:
    def __init__(self, database):
        if not isinstance(database, URL):
            path = Path(database)
            path.parent.mkdir(parents=True, exist_ok=True)
            database = URL.create('sqlite', database=str(path))
        self.engine = create_engine(database, pool_pre_ping=True, hide_parameters=True)
        metadata.create_all(self.engine)

    def _timestamp(self, value):
        if self.engine.dialect.name == 'sqlite':
            return value.isoformat()
        return value

    def record(self, kind, ratio=None):
        now = datetime.now(timezone.utc)
        with self.engine.begin() as connection:
            result = connection.execute(insert(events).values(
                received_at=self._timestamp(now), kind=kind, motion_ratio=ratio))
            event_id = result.inserted_primary_key[0]
        return dict(id=event_id, received_at=now.isoformat(), kind=kind, motion_ratio=ratio)

    def save_person_check(self, event_id, detected, score, *, hand_score=None, hand_detected=None):
        with self.engine.begin() as connection:
            connection.execute(insert(person_checks).values(
                event_id=event_id, detected=detected, score=score))
            if hand_score is not None:
                connection.execute(insert(hand_checks).values(
                    event_id=event_id, detected=hand_detected, score=hand_score))

    def page(self, kind, limit, offset):
        rows = select(events, person_checks.c.detected.label('person_detected'),
                      person_checks.c.score.label('person_score'),
                      hand_checks.c.detected.label('hand_detected'),
                      hand_checks.c.score.label('hand_score')).select_from(
            events.outerjoin(person_checks, events.c.id == person_checks.c.event_id)
                  .outerjoin(hand_checks, events.c.id == hand_checks.c.event_id))
        count = select(func.count()).select_from(events)
        if kind != 'all':
            rows = rows.where(events.c.kind == kind)
            count = count.where(events.c.kind == kind)
        since = self._timestamp(datetime.now(timezone.utc) - timedelta(hours=24))
        motions = select(func.count()).select_from(events).where(
            events.c.kind == 'motion', events.c.received_at >= since)
        latest = select(func.max(events.c.received_at)).where(events.c.kind == 'motion')
        with self.engine.connect() as connection:
            items = connection.execute(rows.order_by(events.c.id.desc()).limit(limit).offset(offset))
            return dict(items=[dict(row) for row in items.mappings()], total=connection.scalar(count),
                        motion_last_24h=connection.scalar(motions), last_motion_at=connection.scalar(latest),
                        limit=limit, offset=offset)

    def close(self):
        self.engine.dispose()
