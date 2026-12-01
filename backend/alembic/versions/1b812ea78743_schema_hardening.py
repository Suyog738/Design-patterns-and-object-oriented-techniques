"""schema_hardening

Revision ID: 1b812ea78743
Revises: 41e314ce713b
Create Date: 2026-12-01 19:45:09.117689
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '1b812ea78743'
down_revision: Union[str, Sequence[str], None] = '41e314ce713b'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # IF NOT EXISTS: safe on databases where earlier revisions already made these.
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_sensor_readings_device_recorded_at "
        "ON sensor_readings (device_id, recorded_at)"
    )
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_command_log_created_at "
        "ON command_log (created_at)"
    )
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_alerts_location_created_at "
        "ON alerts (location_id, created_at)"
    )


def downgrade() -> None:
    # Only drop what this revision introduced.
    op.execute("DROP INDEX IF EXISTS ix_alerts_location_created_at")