"""Create conversations table

Revision ID: 002_conversation_schema
Revises: 
Create Date: 2025-09-08

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = '002_conversation_schema'
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Create conversations table
    op.create_table('conversations',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('audio_url', sa.String(length=500), nullable=True),
        sa.Column('local_file_path', sa.String(length=255), nullable=True),
        sa.Column('upload_timestamp', sa.TIMESTAMP(), server_default=sa.text('now()'), nullable=True),
        sa.Column('duration_seconds', sa.Float(), nullable=True),
        sa.Column('status', sa.String(length=50), nullable=True),
        sa.Column('transcription_text', sa.Text(), nullable=True),
        sa.Column('summary_text', sa.Text(), nullable=True),
        sa.Column('pause_analysis', sa.JSON(), nullable=True),
        sa.Column('sentiment_analysis', sa.JSON(), nullable=True),
        sa.Column('whisperx_result', sa.JSON(), nullable=True),
        sa.Column('final_analysis', sa.JSON(), nullable=True),
        sa.Column('webhook_sent', sa.Boolean(), nullable=True),
        sa.Column('webhook_url', sa.String(length=500), nullable=True),
        sa.Column('created_at', sa.TIMESTAMP(), server_default=sa.text('now()'), nullable=True),
        sa.Column('completed_at', sa.TIMESTAMP(), nullable=True),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_conversations_id'), 'conversations', ['id'], unique=False)
    
    # Set default value for status column
    op.alter_column('conversations', 'status', server_default='uploaded')
    
    # Set default value for webhook_sent column
    op.alter_column('conversations', 'webhook_sent', server_default='false')


def downgrade() -> None:
    # Drop table and indexes
    op.drop_index(op.f('ix_conversations_id'), table_name='conversations')
    op.drop_table('conversations')