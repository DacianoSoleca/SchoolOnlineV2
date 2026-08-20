"""adicionar semanas letivas matriz curricular

Revision ID: 9cc635526f01
Revises: 4f67737c74d8
Create Date: 2026-08-13 17:14:23.939930
"""

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = "9cc635526f01"
down_revision = "4f67737c74d8"
branch_labels = None
depends_on = None


def upgrade():
    connection = op.get_bind()
    inspector = sa.inspect(connection)

    colunas = {
        coluna["name"]
        for coluna in inspector.get_columns(
            "matrizes_curriculares"
        )
    }

    # -----------------------------------------------------
    # 1. CRIAR COLUNA SOMENTE SE A PRIMEIRA TENTATIVA
    #    NÃO A TIVER CRIADO
    # -----------------------------------------------------

    if "semanas_letivas" not in colunas:
        op.add_column(
            "matrizes_curriculares",
            sa.Column(
                "semanas_letivas",
                sa.Integer(),
                nullable=True,
            ),
        )

    # -----------------------------------------------------
    # 2. NORMALIZAR TODOS OS REGISTOS EXISTENTES
    # -----------------------------------------------------

    op.execute(
        sa.text(
            """
            UPDATE matrizes_curriculares
            SET semanas_letivas = 40
            WHERE semanas_letivas IS NULL
               OR semanas_letivas <= 0
            """
        )
    )

    # -----------------------------------------------------
    # 3. TORNAR O CAMPO OBRIGATÓRIO
    # -----------------------------------------------------

    with op.batch_alter_table(
        "matrizes_curriculares",
        schema=None,
    ) as batch_op:
        batch_op.alter_column(
            "semanas_letivas",
            existing_type=sa.Integer(),
            nullable=False,
        )

    # -----------------------------------------------------
    # 4. CRIAR CHECK SOMENTE DEPOIS DOS DADOS CORRIGIDOS
    # -----------------------------------------------------

    inspector = sa.inspect(connection)

    constraints = {
        constraint["name"]
        for constraint
        in inspector.get_check_constraints(
            "matrizes_curriculares"
        )
        if constraint.get("name")
    }

    if (
        "ck_matriz_curricular_semanas_letivas"
        not in constraints
    ):
        with op.batch_alter_table(
            "matrizes_curriculares",
            schema=None,
        ) as batch_op:
            batch_op.create_check_constraint(
                "ck_matriz_curricular_semanas_letivas",
                "semanas_letivas > 0",
            )


def downgrade():
    connection = op.get_bind()
    inspector = sa.inspect(connection)

    colunas = {
        coluna["name"]
        for coluna in inspector.get_columns(
            "matrizes_curriculares"
        )
    }

    if "semanas_letivas" not in colunas:
        return

    constraints = {
        constraint["name"]
        for constraint
        in inspector.get_check_constraints(
            "matrizes_curriculares"
        )
        if constraint.get("name")
    }

    if (
        "ck_matriz_curricular_semanas_letivas"
        in constraints
    ):
        with op.batch_alter_table(
            "matrizes_curriculares",
            schema=None,
        ) as batch_op:
            batch_op.drop_constraint(
                "ck_matriz_curricular_semanas_letivas",
                type_="check",
            )

    with op.batch_alter_table(
        "matrizes_curriculares",
        schema=None,
    ) as batch_op:
        batch_op.drop_column(
            "semanas_letivas"
        )