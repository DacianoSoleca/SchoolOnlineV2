from datetime import datetime
from decimal import Decimal, InvalidOperation

from app.extensions import db


class RecursoPlano(db.Model):
    __tablename__ = "recursos_plano"

    __table_args__ = (
        db.UniqueConstraint(
            "plano_id",
            "codigo",
            name="uq_recursos_plano_codigo"
        ),
        db.CheckConstraint(
            """
            tipo_valor IN (
                'booleano',
                'inteiro',
                'decimal',
                'texto'
            )
            """,
            name="ck_recursos_plano_tipo_valor"
        ),
        db.CheckConstraint(
            """
            tipo_controle IN (
                'funcionalidade',
                'quantidade_atual',
                'consumo_periodico',
                'armazenamento'
            )
            """,
            name="ck_recursos_plano_tipo_controle"
        ),
        db.CheckConstraint(
            """
            periodicidade IN (
                'nenhuma',
                'diaria',
                'mensal',
                'anual',
                'assinatura'
            )
            """,
            name="ck_recursos_plano_periodicidade"
        ),
    )

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    plano_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "planos.id",
            ondelete="CASCADE"
        ),
        nullable=False,
        index=True
    )

    codigo = db.Column(
        db.String(100),
        nullable=False,
        index=True
    )

    nome = db.Column(
        db.String(150),
        nullable=False
    )

    descricao = db.Column(
        db.String(500),
        nullable=True
    )

    tipo_valor = db.Column(
        db.String(20),
        nullable=False,
        default="booleano"
    )

    tipo_controle = db.Column(
        db.String(30),
        nullable=False,
        default="funcionalidade",
        index=True
    )

    periodicidade = db.Column(
        db.String(20),
        nullable=False,
        default="nenhuma"
    )

    unidade = db.Column(
        db.String(30),
        nullable=True
    )

    valor = db.Column(
        db.String(255),
        nullable=False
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

    estado = db.Column(
        db.String(20),
        nullable=False,
        default="ativo",
        index=True
    )

    criado_em = db.Column(
        db.DateTime,
        nullable=False,
        default=datetime.utcnow
    )

    atualizado_em = db.Column(
        db.DateTime,
        nullable=True,
        default=datetime.utcnow,
        onupdate=datetime.utcnow
    )

    plano = db.relationship(
        "Plano",
        backref=db.backref(
            "recursos",
            lazy="selectin",
            cascade="all, delete-orphan"
        )
    )

    @property
    def ativo(self):
        return self.estado == "ativo"

    @property
    def e_funcionalidade(self):
        return self.tipo_controle == "funcionalidade"

    @property
    def e_quantidade_atual(self):
        return self.tipo_controle == "quantidade_atual"

    @property
    def e_consumo_periodico(self):
        return self.tipo_controle == "consumo_periodico"

    @property
    def e_armazenamento(self):
        return self.tipo_controle == "armazenamento"

    def obter_valor(self):
        """
        Converte o valor armazenado para o tipo configurado.
        """

        if self.tipo_valor == "booleano":
            return str(self.valor).strip().lower() in {
                "1",
                "true",
                "sim",
                "yes",
                "ativo",
            }

        if self.tipo_valor == "inteiro":
            try:
                return int(self.valor)
            except (TypeError, ValueError):
                return 0

        if self.tipo_valor == "decimal":
            try:
                return Decimal(str(self.valor))
            except (
                TypeError,
                ValueError,
                InvalidOperation,
            ):
                return Decimal("0")

        return self.valor

    def __repr__(self):
        return (
            f"<RecursoPlano id={self.id} "
            f"plano_id={self.plano_id} "
            f"codigo='{self.codigo}' "
            f"tipo_controle='{self.tipo_controle}'>"
        )