from datetime import datetime
from decimal import Decimal

from app.extensions import db


class Plano(db.Model):
    __tablename__ = "planos"

    __table_args__ = (
        db.CheckConstraint(
            "limite_alunos > 0",
            name="ck_planos_limite_alunos_positivo"
        ),
        db.CheckConstraint(
            "duracao_dias > 0",
            name="ck_planos_duracao_positiva"
        ),
        db.CheckConstraint(
            "carencia_dias >= 0",
            name="ck_planos_carencia_nao_negativa"
        ),
        db.CheckConstraint(
            "valor >= 0",
            name="ck_planos_valor_nao_negativo"
        ),
    )

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    codigo = db.Column(
        db.String(60),
        nullable=False,
        unique=True,
        index=True
    )

    nome = db.Column(
        db.String(120),
        nullable=False
    )

    descricao = db.Column(
        db.Text,
        nullable=True
    )

    limite_alunos = db.Column(
        db.Integer,
        nullable=False
    )

    duracao_dias = db.Column(
        db.Integer,
        nullable=False,
        default=30
    )

    carencia_dias = db.Column(
        db.Integer,
        nullable=False,
        default=0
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

    destaque = db.Column(
        db.Boolean,
        nullable=False,
        default=False
    )

    ordem_exibicao = db.Column(
        db.Integer,
        nullable=False,
        default=0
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

    arquivado_em = db.Column(
        db.DateTime,
        nullable=True
    )

    @property
    def esta_ativo(self):
        return self.estado == "ativo"

    def __repr__(self):
        return (
            f"<Plano id={self.id} "
            f"codigo='{self.codigo}' "
            f"limite_alunos={self.limite_alunos}>"
        )