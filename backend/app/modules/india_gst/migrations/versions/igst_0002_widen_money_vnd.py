"""india_gst - widen GST amount columns for high-magnitude currencies (VND).

Widen money columns so clinics pricing in high-magnitude currencies
(e.g. VND, where a single implant case can exceed 100,000,000) are not
blocked by the EUR-era ``NUMERIC(10,2)`` / ``NUMERIC(12,2)`` ceilings.

Line/price columns: ``NUMERIC(10,2)`` -> ``NUMERIC(14,2)`` (max ~1e12).
Total/payment columns: ``NUMERIC(12,2)`` -> ``NUMERIC(16,2)`` (max ~1e14).
``scale`` stays 2 (uniform Decimal money handling). VAT-rate columns
(``NUMERIC(5,2)``) are untouched.

``ALTER COLUMN ... TYPE numeric`` only widens precision: no table
rewrite, no long lock, no data loss. Downgrade narrows back and is
best-effort (fails if a stored value no longer fits).

Revision ID: igst_0002
Revises: igst_0001
Create Date: 2026-09-10

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "igst_0002"
down_revision: str | None = "igst_0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# (table, column, new_precision, old_precision)
_WIDEN: list[tuple[str, str, int, int]] = [
    ("india_gst_invoice_items", "cgst_amount", 16, 12),
    ("india_gst_invoice_items", "sgst_amount", 16, 12),
    ("india_gst_invoice_items", "igst_amount", 16, 12),
]


def _apply(precision_key: str) -> None:
    for table, column, new_p, old_p in _WIDEN:
        p = new_p if precision_key == "new" else old_p
        op.alter_column(
            table,
            column,
            type_=sa.Numeric(precision=p, scale=2),
            existing_type=sa.Numeric(
                precision=(old_p if precision_key == "new" else new_p), scale=2
            ),
            existing_nullable=None,
        )


def upgrade() -> None:
    _apply("new")


def downgrade() -> None:
    _apply("old")
