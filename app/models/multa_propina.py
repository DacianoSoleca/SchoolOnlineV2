from datetime import datetime, timezone

from app.extensions import db


class MultaPropina(db.Model):
    """
    Registo idempotente da multa aplicada a uma parcela de propina.

    UNIQUE(parcela_id) impede a aplicação repetida da mesma multa.
    """

    __tablename__ = "multas_propinas"

    id = db.Column(
        db.Integer,
        primary_key=True,
    )

    escola_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "escolas.id",
            ondelete="CASCADE",
        ),
        nullable=False,
        index=True,
    )

    aluno_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "alunos.id",
            ondelete="CASCADE",
        ),
        nullable=False,
        index=True,
    )

    cobranca_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "cobrancas_alunos.id",
            ondelete="CASCADE",
        ),
        nullable=False,
        index=True,
    )

    parcela_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "parcelas_cobrancas.id",
            ondelete="CASCADE",
        ),
        nullable=False,
        unique=True,
        index=True,
    )

    competencia = db.Column(
        db.String(20),
        nullable=True,
        index=True,
    )

    tipo_multa = db.Column(
        db.String(20),
        nullable=False,
    )

    base_calculo = db.Column(
        db.Numeric(14, 2),
        nullable=False,
        default=0,
    )

    valor_multa = db.Column(
        db.Numeric(14, 2),
        nullable=False,
        default=0,
    )

    aplicada_em = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(
            timezone.utc
        ),
    )

    aplicada_por_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "utilizadores.id",
            ondelete="SET NULL",
        ),
        nullable=True,
    )

    cobranca = db.relationship(
        "CobrancaAluno",
        foreign_keys=[cobranca_id],
    )

    parcela = db.relationship(
        "ParcelaCobranca",
        foreign_keys=[parcela_id],
    )

    aluno = db.relationship(
        "Aluno",
        foreign_keys=[aluno_id],
    )

    aplicada_por = db.relationship(
        "Utilizador",
        foreign_keys=[aplicada_por_id],
    )

    def __repr__(self):
        return (
            f"<MultaPropina "
            f"id={self.id} parcela_id={self.parcela_id} "
            f"valor={self.valor_multa}>"
        )
