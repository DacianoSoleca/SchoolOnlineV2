from datetime import datetime, timezone

from app.extensions import db


class ParcelaCobranca(db.Model):
    """
    Parcela/vencimento de uma cobrança escolar.

    Uma cobrança única terá normalmente uma parcela.

    Uma propina mensal poderá ter várias parcelas,
    cada uma preservando individualmente:
    - competência;
    - vencimento;
    - valor;
    - desconto;
    - multa;
    - pagamento;
    - saldo;
    - estado.
    """

    __tablename__ = "parcelas_cobrancas"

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

    cobranca_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "cobrancas_alunos.id",
            ondelete="CASCADE",
        ),
        nullable=False,
        index=True,
    )

    numero = db.Column(
        db.Integer,
        nullable=False,
    )

    referencia = db.Column(
        db.String(100),
        nullable=False,
        index=True,
    )

    descricao = db.Column(
        db.String(180),
        nullable=True,
    )

    competencia = db.Column(
        db.String(20),
        nullable=True,
        index=True,
    )

    data_vencimento = db.Column(
        db.Date,
        nullable=False,
        index=True,
    )

    # =========================================================
    # VALORES
    # =========================================================

    valor_base = db.Column(
        db.Numeric(
            14,
            2,
        ),
        nullable=False,
        default=0,
    )

    valor_desconto = db.Column(
        db.Numeric(
            14,
            2,
        ),
        nullable=False,
        default=0,
    )

    valor_multa = db.Column(
        db.Numeric(
            14,
            2,
        ),
        nullable=False,
        default=0,
    )

    valor_acrescimo = db.Column(
        db.Numeric(
            14,
            2,
        ),
        nullable=False,
        default=0,
    )

    valor_total = db.Column(
        db.Numeric(
            14,
            2,
        ),
        nullable=False,
        default=0,
    )

    valor_pago = db.Column(
        db.Numeric(
            14,
            2,
        ),
        nullable=False,
        default=0,
    )

    saldo = db.Column(
        db.Numeric(
            14,
            2,
        ),
        nullable=False,
        default=0,
    )

    moeda = db.Column(
        db.String(10),
        nullable=False,
        default="AOA",
    )

    # =========================================================
    # ESTADO
    # =========================================================

    estado = db.Column(
        db.String(30),
        nullable=False,
        default="pendente",
        index=True,
    )

    paga_em = db.Column(
        db.DateTime,
        nullable=True,
    )

    cancelada_em = db.Column(
        db.DateTime,
        nullable=True,
    )

    motivo_cancelamento = db.Column(
        db.Text,
        nullable=True,
    )

    # =========================================================
    # AUDITORIA
    # =========================================================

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

    # =========================================================
    # RELAÇÕES
    # =========================================================

    cobranca = db.relationship(
        "CobrancaAluno",
        back_populates="parcelas",
        foreign_keys=[
            cobranca_id
        ],
    )

    escola = db.relationship(
        "Escola",
        foreign_keys=[
            escola_id
        ],
    )

    # =========================================================
    # RESTRIÇÕES
    # =========================================================

    __table_args__ = (
        db.UniqueConstraint(
            "cobranca_id",
            "numero",
            name="uq_parcela_cobranca_numero",
        ),
        db.UniqueConstraint(
            "escola_id",
            "referencia",
            name="uq_parcela_escola_referencia",
        ),
    )

    @property
    def esta_pendente(self):
        return self.estado == "pendente"

    @property
    def esta_parcial(self):
        return self.estado == "parcial"

    @property
    def esta_paga(self):
        return self.estado == "paga"

    @property
    def esta_vencida(self):
        return self.estado == "vencida"

    def __repr__(self):
        return (
            f"<ParcelaCobranca "
            f"id={self.id} "
            f"cobranca_id={self.cobranca_id} "
            f"numero={self.numero} "
            f"estado='{self.estado}'>"
        )