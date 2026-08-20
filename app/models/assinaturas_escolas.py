from datetime import datetime

from app.extensions import db


class AssinaturaEscola(db.Model):
    __tablename__ = "assinaturas_escolas"

    __table_args__ = (
        db.CheckConstraint(
            "limite_alunos > 0",
            name="ck_assinaturas_limite_alunos_positivo"
        ),
        db.CheckConstraint(
            "data_fim > data_inicio",
            name="ck_assinaturas_periodo_valido"
        ),
    )

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    escola_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "escolas.id",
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

    pagamento_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "pagamentos_plataforma.id",
            ondelete="RESTRICT"
        ),
        nullable=False,
        unique=True,
        index=True
    )

    adesao_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "adesoes_plataforma.id",
            ondelete="RESTRICT"
        ),
        nullable=True,
        index=True
    )

    data_inicio = db.Column(
        db.DateTime,
        nullable=False,
        index=True
    )

    data_fim = db.Column(
        db.DateTime,
        nullable=False,
        index=True
    )

    limite_alunos = db.Column(
        db.Integer,
        nullable=False
    )

    valor_contratado = db.Column(
        db.Numeric(
            precision=14,
            scale=2
        ),
        nullable=False
    )

    moeda = db.Column(
        db.String(10),
        nullable=False,
        default="AOA"
    )

    estado = db.Column(
        db.String(30),
        nullable=False,
        default="ativa",
        index=True
    )

    renovacao_automatica = db.Column(
        db.Boolean,
        nullable=False,
        default=False
    )

    renovada_de_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "assinaturas_escolas.id",
            ondelete="SET NULL"
        ),
        nullable=True,
        index=True
    )

    suspensa_em = db.Column(
        db.DateTime,
        nullable=True
    )

    cancelada_em = db.Column(
        db.DateTime,
        nullable=True
    )

    motivo_suspensao = db.Column(
        db.String(500),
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

    escola = db.relationship(
        "Escola",
        backref=db.backref(
            "assinaturas",
            lazy="dynamic"
        )
    )

    plano = db.relationship(
        "Plano",
        backref=db.backref(
            "assinaturas_escolas",
            lazy="dynamic"
        )
    )

    pagamento = db.relationship(
        "PagamentoPlataforma",
        backref=db.backref(
            "assinatura_gerada",
            uselist=False
        )
    )

    adesao = db.relationship(
        "AdesaoPlataforma",
        backref=db.backref(
            "assinatura_inicial",
            uselist=False
        )
    )

    renovada_de = db.relationship(
        "AssinaturaEscola",
        remote_side=[id],
        backref=db.backref(
            "renovacoes",
            lazy="dynamic"
        )
    )

    @property
    def expirou(self):
        return self.data_fim <= datetime.utcnow()

    @property
    def esta_ativa(self):
        return (
            self.estado == "ativa"
            and not self.expirou
        )

    @property
    def dias_restantes(self):
        diferenca = self.data_fim - datetime.utcnow()

        return max(
            diferenca.days,
            0
        )

    def __repr__(self):
        return (
            f"<AssinaturaEscola id={self.id} "
            f"escola_id={self.escola_id} "
            f"estado='{self.estado}'>"
        )