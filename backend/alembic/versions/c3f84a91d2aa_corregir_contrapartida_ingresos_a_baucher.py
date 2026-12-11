"""corregir contrapartida ingresos a baucher

Revision ID: c3f84a91d2aa
Revises: 9b2ad1e77c31
Create Date: 2026-08-11

"""
# pylint: disable=no-member,not-callable
# pyright: reportAttributeAccessIssue=false

from alembic import op


# revision identifiers, used by Alembic.
revision = "c3f84a91d2aa"
down_revision = "9b2ad1e77c31"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Tarjeta: contrapartida Clientes -> Baucher
    op.execute(
        """
        UPDATE movimientos_poliza
        SET
            cuenta = '102.02.01',
            nombre_cuenta = 'Baucher',
            concepto = 'Contrapartida de cobro por tarjeta'
        WHERE
            cuenta = '105.01.01'
            AND poliza_id IN (
                SELECT p.id
                FROM polizas p
                JOIN facturas f ON f.id = p.factura_id
                WHERE p.tipo = 'ingreso'
                    AND f.forma_pago IN ('04', '28', '29')
            )
        """
    )

    # Efectivo / cheque: contrapartida Clientes -> Depositos en efectivo
    op.execute(
        """
        UPDATE movimientos_poliza
        SET
            cuenta = '102.03.01',
            nombre_cuenta = 'Depositos en efectivo',
            concepto = 'Contrapartida de cobro por efectivo/cheque'
        WHERE
            cuenta = '105.01.01'
            AND poliza_id IN (
                SELECT p.id
                FROM polizas p
                JOIN facturas f ON f.id = p.factura_id
                WHERE p.tipo = 'ingreso'
                    AND f.forma_pago IN ('01', '02')
            )
        """
    )


def downgrade() -> None:
    # Reversión genérica a Clientes para restaurar estado previo.
    op.execute(
        """
        UPDATE movimientos_poliza
        SET
            cuenta = '105.01.01',
            nombre_cuenta = 'Clientes',
            concepto = 'Cancelación de CxC por cobro con tarjeta'
        WHERE
            cuenta IN ('102.02.01', '102.03.01')
            AND poliza_id IN (
                SELECT id FROM polizas WHERE tipo = 'ingreso'
            )
        """
    )
