from sqlalchemy.orm import Session
from app.models import AuditLog, User


def log_event(db: Session, action: str, entity_type: str, entity_id: str | None, actor: User | None, **details) -> None:
    db.add(AuditLog(actor_id=actor.id if actor else None, action=action, entity_type=entity_type, entity_id=entity_id, details=details))

