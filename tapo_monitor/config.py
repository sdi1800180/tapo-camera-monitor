from dataclasses import dataclass, field
import os
import math
from urllib.parse import quote

from dotenv import load_dotenv
from sqlalchemy import URL


@dataclass(frozen=True)
class Settings:
    host: str
    username: str = field(repr=False)
    password: str = field(repr=False)
    stream: str = 'stream2'
    port: int = 554
    threshold: float = .02
    cooldown: float = 10
    database: str | URL = field(default='data/events.sqlite', repr=False)

    person_detection: bool = False
    person_min_score: float = 0.70

    def __post_init__(self):
        if not 0 < self.person_min_score <= 1:
            raise ValueError('PERSON_MIN_SCORE must be greater than 0 and at most 1')
        if not self.host or any(value in self.host for value in ('/', '@', ':', ' ', '?', '#')):
            raise ValueError('CAMERA_HOST must be an IPv4 address or hostname without a URL/port')
        if not self.username or not self.password:
            raise ValueError('Set CAMERA_USERNAME and CAMERA_PASSWORD in .env')
        if self.stream not in ('stream1','stream2') or not 1 <= self.port <= 65535:
            raise ValueError('Invalid CAMERA_STREAM or CAMERA_PORT')
        if not math.isfinite(self.threshold) or not 0 < self.threshold <= 1:
            raise ValueError('MOTION_THRESHOLD must be greater than 0 and at most 1')
        if not math.isfinite(self.cooldown) or self.cooldown < 0:
            raise ValueError('MOTION_COOLDOWN_SECONDS must be nonnegative')

    def rtsp_url(self):
        return f'rtsp://{quote(self.username,safe="")}:{quote(self.password,safe="")}@{self.host}:{self.port}/{self.stream}'

    @classmethod
    def from_env(cls):
        load_dotenv()
        database = os.getenv('DATABASE_PATH','data/events.sqlite')
        if os.getenv('POSTGRES_HOST'):
            database = URL.create('postgresql+psycopg', host=os.environ['POSTGRES_HOST'],
                                  username=os.environ['POSTGRES_USER'], password=os.environ['POSTGRES_PASSWORD'],
                                  database=os.environ['POSTGRES_DB'])
        return cls(host=os.getenv('CAMERA_HOST',''),username=os.getenv('CAMERA_USERNAME',''),
                   password=os.getenv('CAMERA_PASSWORD',''),stream=os.getenv('CAMERA_STREAM','stream2'),
                   port=int(os.getenv('CAMERA_PORT','554')),threshold=float(os.getenv('MOTION_THRESHOLD','.02')),
                   cooldown=float(os.getenv('MOTION_COOLDOWN_SECONDS','10')),
                   database=database,
                   person_detection=os.getenv('PERSON_DETECTION','false').lower() == 'true',
                   person_min_score=float(os.getenv('PERSON_MIN_SCORE','0.70')))
