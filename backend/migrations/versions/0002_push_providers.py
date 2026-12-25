"""push providers: devices.provider, devices.created_at

Revision ID: 0002
Revises: 0001
"""
from alembic import op
import sqlalchemy as sa

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

def upgrade():
    op.add_column("devices", sa.Column("provider", sa.String(12), nullable=False, server_default="fcm"))
    op.add_column("devices", sa.Column("created_at", sa.DateTime(timezone=True), nullable=True))

def downgrade():
    op.drop_column("devices", "created_at")
    op.drop_column("devices", "provider")
