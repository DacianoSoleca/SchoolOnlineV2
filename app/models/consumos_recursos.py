from datetime import datetime
from decimal import Decimal

from app.extensions import db


class ConsumoRecurso(db.Model):
    __tablename__ = "consumos_recursos"

    __table_args__ = (
        db.UniqueConstraint(
            "licenca_id",
            "codigo_recurso",
            "periodo_inicio",
            name="uq_consumos_licenca_recurso_periodo"
        ),
        db.CheckConstraint(
            "limite >= 0",
            name="ck_consumos_limite_nao_negativo"
        ),
        db.CheckConstraint(
            "utilizado >= 0",
            name="ck_consumos_utilizado_nao_negativo"
        ),
        db.CheckConstraint(
            "reservado >= 0",
            name="ck_consumos_reservado_nao_negativo"
        ),
        db.CheckConstraint(
            """
            tipo_controle IN (
                'quantidade_atual',
                'consumo_periodico',
                'armazenamento'
            )
            """,
            name="ck_consumos_tipo_controle"
        ),
    )

    id = db.Column(
        db.Integer,
        primary_key=True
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

    codigo_recurso = db.Column(
        db.String(100),
        nullable=False,
        index=True
    )

    nome_recurso = db.Column(
        db.String(150),
        nullable=True
    )

    tipo_controle = db.Column(
        db.String(30),
        nullable=False,
        index=True
    )

    unidade = db.Column(
        db.String(30),
        nullable=True
    )

    limite = db.Column(
        db.Numeric(
            precision=18,
            scale=4
        ),
        nullable=False,
        default=Decimal("0")
    )

    utilizado = db.Column(
        db.Numeric(
            precision=18,
            scale=4
        ),
        nullable=False,
        default=Decimal("0")
    )

    reservado = db.Column(
        db.Numeric(
            precision=18,
            scale=4
        ),
        nullable=False,
        default=Decimal("0")
    )

    permite_excedente = db.Column(
        db.Boolean,
        nullable=False,
        default=False
    )

    valor_excedente = db.Column(
        db.Numeric(
            precision=14,
            scale=4
        ),
        nullable=True
    )

    periodo_inicio = db.Column(
        db.DateTime,
        nullable=False,
        index=True
    )

    periodo_fim = db.Column(
        db.DateTime,
        nullable=False,
        index=True
    )

    estado = db.Column(
        db.String(20),
        nullable=False,
        default="ativo",
        index=True
    )

    versao = db.Column(
        db.Integer,
        nullable=False,
        default=1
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

    licenca = db.relationship(
        "LicencaEscola",
        backref=db.backref(
            "consumos_recursos",
            lazy="dynamic",
            cascade="all, delete-orphan"
        )
    )

    escola = db.relationship(
        "Escola",
        backref=db.backref(
            "consumos_recursos",
            lazy="dynamic"
        )
    )

    @property
    def total_comprometido(self):
        return (
            Decimal(self.utilizado or 0)
            + Decimal(self.reservado or 0)
        )

    @property
    def disponivel(self):
        restante = (
            Decimal(self.limite or 0)
            - self.total_comprometido
        )

        return max(
            restante,
            Decimal("0")
        )

    @property
    def percentagem_utilizada(self):
        limite = Decimal(self.limite or 0)

        if limite <= 0:
            return Decimal("0")

        return (
            self.total_comprometido
            / limite
            * Decimal("100")
        )

    @property
    def esgotado(self):
        if self.permite_excedente:
            return False

        return self.total_comprometido >= Decimal(
            self.limite or 0
        )

    def __repr__(self):
        return (
            f"<ConsumoRecurso id={self.id} "
            f"codigo='{self.codigo_recurso}' "
            f"utilizado={self.utilizado} "
            f"limite={self.limite}>"
        )