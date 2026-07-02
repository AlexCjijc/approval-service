# alembic/versions/001_initial_migration.py
"""Initial migration

Revision ID: 001
Revises:
Create Date: 2024-01-01 00:00:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID, JSON

# revision identifiers, used by Alembic.
revision: str = '001'
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Create enum types
    op.execute("CREATE TYPE sourcetype AS ENUM ('publication', 'scenario', 'edit', 'external')")
    op.execute("CREATE TYPE requeststatus AS ENUM ('pending', 'approved', 'rejected', 'cancelled')")

    # Create approval_requests table
    op.create_table(
        'approval_requests',
        sa.Column('id', UUID(as_uuid=True), primary_key=True, default=sa.text('gen_random_uuid()')),
        sa.Column('workspace_id', sa.String(100), nullable=False),
        sa.Column('source_type', sa.Enum('publication', 'scenario', 'edit', 'external', name='sourcetype'),
                  nullable=False),
        sa.Column('source_id', sa.String(100), nullable=False),
        sa.Column('title', sa.String(255), nullable=False),
        sa.Column('description', sa.Text, nullable=True),
        sa.Column('reviewer_user_ids', JSON, nullable=False, default=[]),
        sa.Column('status', sa.Enum('pending', 'approved', 'rejected', 'cancelled', name='requeststatus'),
                  nullable=False, default='pending'),
        sa.Column('decision_comment', sa.Text, nullable=True),
        sa.Column('decision_by', sa.String(100), nullable=True),
        sa.Column('decision_at', sa.DateTime, nullable=True),
        sa.Column('created_by', sa.String(100), nullable=False),
        sa.Column('created_at', sa.DateTime, server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.Column('updated_at', sa.DateTime, server_default=sa.text('CURRENT_TIMESTAMP'),
                  onupdate=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.Column('idempotency_key', sa.String(255), nullable=True, unique=True),
        sa.Column('event_published', sa.DateTime, nullable=True),
    )

    # Create indexes
    op.create_index('idx_workspace_status', 'approval_requests', ['workspace_id', 'status'])
    op.create_index('idx_workspace_created', 'approval_requests', ['workspace_id', sa.text('created_at DESC')])
    op.create_index('ix_approval_requests_idempotency_key', 'approval_requests', ['idempotency_key'], unique=True)
    op.create_index('ix_approval_requests_workspace_id', 'approval_requests', ['workspace_id'])


def downgrade() -> None:
    # Drop table
    op.drop_table('approval_requests')

    # Drop enum types
    op.execute('DROP TYPE requeststatus')
    op.execute('DROP TYPE sourcetype')