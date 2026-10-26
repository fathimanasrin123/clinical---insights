"""add body-part routing to imaging studies"""

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"


def upgrade():
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    columns = {column["name"] for column in inspector.get_columns("imaging_studies")}
    if "body_part" not in columns:
        op.add_column(
            "imaging_studies",
            sa.Column("body_part", sa.String(length=40), nullable=False, server_default="chest"),
        )
        op.create_index("ix_imaging_studies_body_part", "imaging_studies", ["body_part"])


def downgrade():
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    columns = {column["name"] for column in inspector.get_columns("imaging_studies")}
    if "body_part" in columns:
        indexes = {index["name"] for index in inspector.get_indexes("imaging_studies")}
        if "ix_imaging_studies_body_part" in indexes:
            op.drop_index("ix_imaging_studies_body_part", table_name="imaging_studies")
        op.drop_column("imaging_studies", "body_part")
