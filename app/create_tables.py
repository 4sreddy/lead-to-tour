from app.database import Base, engine
from app.models import WebhookEvent  # noqa: F401  (registers the table)

if __name__ == "__main__":
    Base.metadata.create_all(engine)
    print("Tables ready:", ", ".join(Base.metadata.tables))
