from datetime import datetime, timezone

from app.extensions import db


class PoliticaFinanceiraEscola(db.Model):
    """
    Política de regularidade financeira da escola.

    Uma escola possui, no máximo, uma política ativa.
    """

    __tablename__ = "politicas_financeiras_escolas"

    id = db.Column(db.Integer, primary_key=True)

    escola_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "escolas.id",
            ondelete="CASCADE",
        ),
        nullable=False,
        unique=True,
        index=True,
    )

    dia_inicio_pagamento = db.Column(
        db.Integer,
        nullable=False,
        default=1,
    )

    dia_limite_sem_multa = db.Column(
        db.Integer,
        nullable=False,
        default=10,
    )

    aplicar_multa_automatica = db.Column(
        db.Boolean,
        nullable=False,
        default=True,
    )

    tipo_multa = db.Column(
        db.String(20),
        nullable=False,
        default="fixa",
    )

    valor_multa = db.Column(
        db.Numeric(14, 2),
        nullable=False,
        default=0,
    )

    percentual_multa = db.Column(
        db.Numeric(7, 4),
        nullable=False,
        default=0,
    )

    notificar_automaticamente = db.Column(
        db.Boolean,
        nullable=False,
        default=True,
    )

    dias_intervalo_notificacao = db.Column(
        db.Integer,
        nullable=False,
        default=7,
    )

    bloquear_boletim = db.Column(
        db.Boolean,
        nullable=False,
        default=True,
    )

    bloquear_pauta_portal = db.Column(
        db.Boolean,
        nullable=False,
        default=True,
    )

    bloquear_declaracao = db.Column(
        db.Boolean,
        nullable=False,
        default=True,
    )

    bloquear_certificado = db.Column(
        db.Boolean,
        nullable=False,
        default=True,
    )

    bloquear_historico = db.Column(
        db.Boolean,
        nullable=False,
        default=True,
    )

    estado = db.Column(
        db.String(20),
        nullable=False,
        default="ativo",
        index=True,
    )

    atualizado_por_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "utilizadores.id",
            ondelete="SET NULL",
        ),
        nullable=True,
    )

    criado_em = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(
            timezone.utc
        ),
    )

    atualizado_em = db.Column(
        db.DateTime,
        nullable=True,
        onupdate=lambda: datetime.now(
            timezone.utc
        ),
    )

    escola = db.relationship(
        "Escola",
        foreign_keys=[escola_id],
    )

    atualizado_por = db.relationship(
        "Utilizador",
        foreign_keys=[atualizado_por_id],
    )

    def __repr__(self):
        return (
            f"<PoliticaFinanceiraEscola "
            f"id={self.id} escola_id={self.escola_id}>"
        )
