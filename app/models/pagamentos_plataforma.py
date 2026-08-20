from datetime import datetime
from decimal import Decimal

from app.extensions import db


class PagamentoPlataforma(db.Model):
    __tablename__ = "pagamentos_plataforma"

    __table_args__ = (
        db.CheckConstraint(
            "valor > 0",
            name="ck_pagamentos_plataforma_valor_positivo"
        ),
    )

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    adesao_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "adesoes_plataforma.id",
            ondelete="RESTRICT"
        ),
        nullable=False,
        index=True
    )

    plano_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "planos.id",
            ondelete="RESTRICT"
        ),
        nullable=False,
        index=True
    )

    confirmado_por_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "utilizadores.id",
            ondelete="SET NULL"
        ),
        nullable=True,
        index=True
    )

    referencia = db.Column(
        db.String(100),
        nullable=False,
        unique=True,
        index=True
    )

    referencia_externa = db.Column(
        db.String(150),
        nullable=True,
        unique=True,
        index=True
    )

    valor = db.Column(
        db.Numeric(
            precision=14,
            scale=2
        ),
        nullable=False,
        default=Decimal("0.00")
    )

    moeda = db.Column(
        db.String(10),
        nullable=False,
        default="AOA"
    )

    metodo = db.Column(
        db.String(50),
        nullable=False,
        default="transferencia"
    )

    comprovativo = db.Column(
        db.String(255),
        nullable=True
    )

    estado = db.Column(
        db.String(30),
        nullable=False,
        default="pendente",
        index=True
    )

    observacoes = db.Column(
        db.Text,
        nullable=True
    )

    pago_em = db.Column(
        db.DateTime,
        nullable=True
    )

    confirmado_em = db.Column(
        db.DateTime,
        nullable=True
    )

    rejeitado_em = db.Column(
        db.DateTime,
        nullable=True
    )

    estornado_em = db.Column(
        db.DateTime,
        nullable=True
    )

    criado_em = db.Column(
        db.DateTime,
        nullable=False,
        default=datetime.utcnow,
        index=True
    )

    atualizado_em = db.Column(
        db.DateTime,
        nullable=True,
        default=datetime.utcnow,
        onupdate=datetime.utcnow
    )

    adesao = db.relationship(
        "AdesaoPlataforma",
        backref=db.backref(
            "pagamentos",
            lazy="dynamic"
        )
    )

    plano = db.relationship(
        "Plano",
        backref=db.backref(
            "pagamentos_plataforma",
            lazy="dynamic"
        )
    )

    confirmado_por = db.relationship(
        "Utilizador",
        foreign_keys=[confirmado_por_id],
        backref=db.backref(
            "pagamentos_plataforma_confirmados",
            lazy="dynamic"
        )
    )

    @property
    def confirmado(self):
        return self.estado == "confirmado"

    def __repr__(self):
        return (
            f"<PagamentoPlataforma id={self.id} "
            f"referencia='{self.referencia}' "
            f"estado='{self.estado}'>"
        )