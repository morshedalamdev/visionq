from sqlalchemy import create_engine
from sqlalchemy.pool import NullPool

# libpq reads the PG* environment in both the API and migration processes.
engine = create_engine("postgresql+psycopg://", poolclass=NullPool)
