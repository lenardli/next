"""Add trigger_phrases table for sentiment analysis

Revision ID: 003_trigger_phrases
Revises: 002_conversation_schema
Create Date: 2025-09-07

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = '003_trigger_phrases'
down_revision = '002_conversation_schema'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Create enum types for trigger phrases (only if they don't exist)
    connection = op.get_bind()
    
    # Check if triggertype enum exists
    result = connection.execute(
        sa.text("SELECT 1 FROM pg_type WHERE typname = 'triggertype'")
    ).fetchone()
    
    if not result:
        connection.execute(sa.text(
            "CREATE TYPE triggertype AS ENUM ('employee_negative', 'employee_unwilling', 'employee_interrupt', 'client_complaint', 'client_threat', 'client_confusion', 'client_gratitude', 'client_frustration')"
        ))
    
    # Check if severitylevel enum exists
    result = connection.execute(
        sa.text("SELECT 1 FROM pg_type WHERE typname = 'severitylevel'")
    ).fetchone()
    
    if not result:
        connection.execute(sa.text(
            "CREATE TYPE severitylevel AS ENUM ('low', 'medium', 'high', 'critical')"
        ))
    
    # Create trigger_phrases table (only if it doesn't exist)
    inspector = sa.inspect(connection)
    tables = inspector.get_table_names()
    
    if 'trigger_phrases' not in tables:
        op.create_table('trigger_phrases',
            sa.Column('id', sa.Integer(), nullable=False),
            sa.Column('phrase', sa.String(length=500), nullable=False),
            sa.Column('description', sa.Text(), nullable=True),
            sa.Column('trigger_type', postgresql.ENUM(name='triggertype'), nullable=False),
            sa.Column('severity', postgresql.ENUM(name='severitylevel'), nullable=False),
            sa.Column('context_keywords', sa.Text(), nullable=True),
            sa.Column('typical_responses', sa.Text(), nullable=True),
            sa.Column('exact_match', sa.Boolean(), nullable=True),
            sa.Column('case_sensitive', sa.Boolean(), nullable=True),
            sa.Column('is_active', sa.Boolean(), nullable=True),
            sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=True),
            sa.Column('updated_at', sa.DateTime(timezone=True), nullable=True),
            sa.Column('created_by', sa.String(length=100), nullable=True),
            sa.Column('detection_count', sa.Integer(), nullable=True),
            sa.Column('last_detected', sa.DateTime(timezone=True), nullable=True),
            sa.PrimaryKeyConstraint('id')
        )
        op.create_index(op.f('ix_trigger_phrases_id'), 'trigger_phrases', ['id'], unique=False)
        op.create_index(op.f('ix_trigger_phrases_phrase'), 'trigger_phrases', ['phrase'], unique=False)
        op.create_index(op.f('ix_trigger_phrases_trigger_type'), 'trigger_phrases', ['trigger_type'], unique=False)
        op.create_index(op.f('ix_trigger_phrases_is_active'), 'trigger_phrases', ['is_active'], unique=False)


def downgrade() -> None:
    # Drop table and indexes (only if they exist)
    connection = op.get_bind()
    inspector = sa.inspect(connection)
    tables = inspector.get_table_names()
    
    if 'trigger_phrases' in tables:
        # Check which indexes exist before dropping them
        indexes = [idx['name'] for idx in inspector.get_indexes('trigger_phrases')]
        
        if 'ix_trigger_phrases_is_active' in indexes:
            op.drop_index(op.f('ix_trigger_phrases_is_active'), table_name='trigger_phrases')
        if 'ix_trigger_phrases_trigger_type' in indexes:
            op.drop_index(op.f('ix_trigger_phrases_trigger_type'), table_name='trigger_phrases')
        if 'ix_trigger_phrases_phrase' in indexes:
            op.drop_index(op.f('ix_trigger_phrases_phrase'), table_name='trigger_phrases')
        if 'ix_trigger_phrases_id' in indexes:
            op.drop_index(op.f('ix_trigger_phrases_id'), table_name='trigger_phrases')
        
        op.drop_table('trigger_phrases')
    
    # Drop enum types (only if they exist and no other tables use them)
    try:
        result = connection.execute(
            sa.text("SELECT 1 FROM pg_type WHERE typname = 'severitylevel'")
        ).fetchone()
        if result:
            connection.execute(sa.text("DROP TYPE IF EXISTS severitylevel CASCADE"))
    except Exception:
        pass  # Enum might be in use by other tables
    
    try:
        result = connection.execute(
            sa.text("SELECT 1 FROM pg_type WHERE typname = 'triggertype'")
        ).fetchone()
        if result:
            connection.execute(sa.text("DROP TYPE IF EXISTS triggertype CASCADE"))
    except Exception:
        pass  # Enum might be in use by other tables