from datetime import datetime

from app.extensions import db


class LicencaEscola(db.Model):
    __tablename__ = "licencas_escolas"

    __table_args__ = (
        db.CheckConstraint(
            "data_fim > data_inicio",
            name="ck_licencas_periodo_valido"
        ),
        db.CheckConstraint(
            "carencia_ate >= data_fim",
            name="ck_licencas_carencia_valida"
        ),
        db.CheckConstraint(
            "limite_alunos > 0",
            name="ck_licencas_limite_alunos_positivo"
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

    assinatura_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "assinaturas_escolas.id",
            ondelete="RESTRICT"
        ),
        nullable=False,
        unique=True,
        index=True
    )

    pagamento_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "pagamentos_plataforma.id",
            ondelete="RESTRICT"
        ),
        nullable=False,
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

    carencia_ate = db.Column(
        db.DateTime,
        nullable=False,
        index=True
    )

    limite_alunos = db.Column(
        db.Integer,
        nullable=False
    )

    recursos_snapshot = db.Column(
        db.JSON,
        nullable=False
    )

    estado = db.Column(
        db.String(30),
        nullable=False,
        default="pendente",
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

    motivo_bloqueio = db.Column(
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
            "licencas",
            lazy="dynamic"
        )
    )

    plano = db.relationship(
        "Plano",
        backref=db.backref(
            "licencas",
            lazy="dynamic"
        )
    )

    assinatura = db.relationship(
        "AssinaturaEscola",
        backref=db.backref(
            "licenca",
            uselist=False
        )
    )

    pagamento = db.relationship(
        "PagamentoPlataforma",
        backref=db.backref(
            "licencas",
            lazy="dynamic"
        )
    )

    @property
    def dias_restantes(self):
        agora = datetime.utcnow()

        if agora >= self.data_fim:
            return 0

        return max(
            (self.data_fim - agora).days,
            0
        )

    @property
    def dias_carencia_restantes(self):
        agora = datetime.utcnow()

        if agora >= self.carencia_ate:
            return 0

        if agora < self.data_fim:
            return 0

        return max(
            (self.carencia_ate - agora).days,
            0
        )

    def obter_recurso(
        self,
        codigo,
        valor_padrao=None
    ):
        if not self.recursos_snapshot:
            return valor_padrao

        return self.recursos_snapshot.get(
            codigo,
            valor_padrao
        )

    def __repr__(self):
        return (
            f"<LicencaEscola id={self.id} "
            f"escola_id={self.escola_id} "
            f"estado='{self.estado}'>"
        )