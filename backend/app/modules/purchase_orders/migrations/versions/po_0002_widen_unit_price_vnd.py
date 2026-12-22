"""purchase_orders - widen purchase_order_lines.unit_price for high-magnitude currencies (VND).

A unit cost/price above 99,999,999.99 does not fit the EUR-era
``NUMERIC(12,2)``. Widen to ``NUMERIC(14,2)`` (max ~1e12), the same ceiling
as the other price columns. ``scale`` stays 2. Quantity columns are untouched.

``ALTER COLUMN ... TYPE numeric`` only widens precision: no table rewrite,
no long lock, no data loss. Downgrade narrows back and is best-effort (fails
if a stored value no longer fits).

Revision ID: po_0002
Revises: po_0001
Create Date: 2026-12-22

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "po_0002"
down_revision: str | None = "po_0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.alter_column(
        "purchase_order_lines",
        "unit_price",
        type_=sa.Numeric(precision=14, scale=2),
        existing_type=sa.Numeric(precision=12, scale=2),
        existing_nullable=True,
    )


def downgrade() -> None:
    op.alter_column(
        "purchase_order_lines",
        "unit_price",
        type_=sa.Numeric(precision=12, scale=2),
        existing_type=sa.Numeric(precision=14, scale=2),
        existing_nullable=True,
    )
