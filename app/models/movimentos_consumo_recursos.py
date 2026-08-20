from datetime import datetime
from decimal import Decimal

from app.extensions import db


class MovimentoConsumoRecurso(db.Model):
    __tablename__ = "movimentos_consumo_recursos"

    __table_args__ = (
        db.CheckConstraint(
            "quantidade > 0",
            name="ck_movimentos_consumo_quantidade_positiva"
        ),
        db.CheckConstraint(
            """
            operacao IN (
                'CONSUMIR',
                'LIBERTAR',
                'RESERVAR',
                'CONFIRMAR_RESERVA',
                'CANCELAR_RESERVA',
                'AJUSTAR',
                'SINCRONIZAR',
                'REINICIAR_PERIODO'
            )
            """,
            name="ck_movimentos_consumo_operacao"
        ),
    )

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    consumo_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "consumos_recursos.id",
            ondelete="CASCADE"
        ),
        nullable=False,
        index=True
    )

    licenca_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "licencas_escolas.id",
            ondelete="CASCADE"
        ),
        nullable=False,
        index=True
    )

    escola_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "escolas.id",
            ondelete="CASCADE"
        ),
        nullable=False,
        index=True
    )

    utilizador_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "utilizadores.id",
            ondelete="SET NULL"
        ),
        nullable=True,
        index=True
    )

    codigo_recurso = db.Column(
        db.String(100),
        nullable=False,
        index=True
    )

    operacao = db.Column(
        db.String(30),
        nullable=False,
        index=True
    )

    quantidade = db.Column(
        db.Numeric(
            precision=18,
            scale=4
        ),
        nullable=False,
        default=Decimal("1")
    )

    utilizado_antes = db.Column(
        db.Numeric(
            precision=18,
            scale=4
        ),
        nullable=False,
        default=Decimal("0")
    )

    utilizado_depois = db.Column(
        db.Numeric(
            precision=18,
            scale=4
        ),
        nullable=False,
        default=Decimal("0")
    )

    reservado_antes = db.Column(
        db.Numeric(
            precision=18,
            scale=4
        ),
        nullable=False,
        default=Decimal("0")
    )

    reservado_depois = db.Column(
        db.Numeric(
            precision=18,
            scale=4
        ),
        nullable=False,
        default=Decimal("0")
    )

    referencia_tipo = db.Column(
        db.String(100),
        nullable=True,
        index=True
    )

    referencia_id = db.Column(
        db.String(100),
        nullable=True,
        index=True
    )

    chave_idempotencia = db.Column(
        db.String(150),
        nullable=True,
        unique=True,
        index=True
    )

    descricao = db.Column(
        db.String(500),
        nullable=True
    )

    dados_adicionais = db.Column(
        db.JSON,
        nullable=True
    )

    criado_em = db.Column(
        db.DateTime,
        nullable=False,
        default=datetime.utcnow,
        index=True
    )

    consumo = db.relationship(
        "ConsumoRecurso",
        backref=db.backref(
            "movimentos",
            lazy="dynamic",
            cascade="all, delete-orphan"
        )
    )

    licenca = db.relationship(
        "LicencaEscola"
    )

    escola = db.relationship(
        "Escola"
    )

    utilizador = db.relationship(
        "Utilizador"
    )

    def __repr__(self):
        return (
            f"<MovimentoConsumoRecurso id={self.id} "
            f"operacao='{self.operacao}' "
            f"codigo='{self.codigo_recurso}' "
            f"quantidade={self.quantidade}>"
        )