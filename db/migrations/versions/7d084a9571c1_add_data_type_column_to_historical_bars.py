"""Add data_type column to historical_bars

Revision ID: 7d084a9571c1
Revises: 002_enhanced_views_indexes
Create Date: 2025-09-12 12:29:12.747850

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '7d084a9571c1'
down_revision = '002_enhanced_views_indexes'
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Add data_type column to historical_bars table."""
    
    # Add the data_type column using Alembic operations
    with op.batch_alter_table('historical_bars', schema='market_data') as batch_op:
        # Add the column
        batch_op.add_column(sa.Column('data_type', sa.String(20), nullable=False, server_default='TRADES'))
        
        # Drop the old unique constraint
        batch_op.drop_constraint('unique_symbol_timestamp_barsize', type_='unique')
        
        # Add the new unique constraint with data_type
        batch_op.create_unique_constraint(
            'unique_symbol_timestamp_barsize_datatype',
            ['symbol_id', 'timestamp_utc', 'bar_size', 'data_type']
        )
    
    # Add index for the new column
    op.create_index('idx_historical_bars_datatype', 'historical_bars', ['data_type'], schema='market_data')


def downgrade() -> None:
    """Remove data_type column from historical_bars table."""
    
    # Drop the index
    op.drop_index('idx_historical_bars_datatype', table_name='historical_bars', schema='market_data')
    
    # Use batch operations to modify the table
    with op.batch_alter_table('historical_bars', schema='market_data') as batch_op:
        # Drop the new unique constraint
        batch_op.drop_constraint('unique_symbol_timestamp_barsize_datatype', type_='unique')
        
        # Restore the old unique constraint
        batch_op.create_unique_constraint(
            'unique_symbol_timestamp_barsize',
            ['symbol_id', 'timestamp_utc', 'bar_size']
        )
        
        # Drop the column
        batch_op.drop_column('data_type')
