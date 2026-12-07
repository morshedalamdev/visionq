from sqlalchemy import text

from storage.database import engine

FIXTURE_ID = "timber-001"


def load() -> None:
    with engine.begin() as db:
        db.execute(
            text("""
                INSERT INTO dev_fixtures (id, label) VALUES (:id, :label)
                ON CONFLICT (id) DO UPDATE SET label = EXCLUDED.label
            """),
            {"id": FIXTURE_ID, "label": "Synthetic timber"},
        )


if __name__ == "__main__":
    load()
