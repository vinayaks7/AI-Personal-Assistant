"""Test settings: force SQLite so tests never touch Supabase."""

import os
from pathlib import Path

os.environ['DATABASE_URL'] = 'sqlite:///' + str(Path(__file__).resolve().parent.parent / 'db.test.sqlite3')
os.environ.setdefault('DJANGO_SECRET_KEY', 'test-only-secret-key-not-for-production')

from .settings import *  # noqa: E402,F401,F403
