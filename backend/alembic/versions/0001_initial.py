"""initial schema"""
from alembic import op
from app.db.base import Base
from app.models import *  # noqa: F401,F403
revision = "0001"
down_revision = None


def upgrade():
    bind = op.get_bind()
    Base.metadata.create_all(bind=bind)


def downgrade():
    bind = op.get_bind()
    Base.metadata.drop_all(bind=bind)

