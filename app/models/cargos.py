from datetime import datetime, timezone

from app.extensions import db


class Cargo(db.Model):
    """
    Cargo institucional ocupado por um funcionário.

    Exemplos:
    - Diretor
    - Subdiretor
    - Coordenador Pedagógico
    - Professor
    - Secretário
    """

    __tablename__ = "cargos"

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

    departamento_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "departamentos.id",
            ondelete="SET NULL",
        ),
        nullable=True,
        index=True,
    )

    codigo = db.Column(
        db.String(60),
        nullable=False,
    )

    nome = db.Column(
        db.String(120),
        nullable=False,
    )

    descricao = db.Column(
        db.String(255),
        nullable=True,
    )

    nivel_hierarquico = db.Column(
        db.Integer,
        nullable=False,
        default=0,
    )

    e_gestao = db.Column(
        db.Boolean,
        nullable=False,
        default=False,
    )

    ordem = db.Column(
        db.Integer,
        nullable=False,
        default=0,
    )

    estado = db.Column(
        db.String(20),
        nullable=False,
        default="ativo",
        index=True,
    )

    e_sistema = db.Column(
        db.Boolean,
        nullable=False,
        default=False,
    )

    criado_por_id = db.Column(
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

    arquivado_em = db.Column(
        db.DateTime,
        nullable=True,
    )

    escola = db.relationship(
        "Escola",
        foreign_keys=[
            escola_id
        ],
    )

    departamento = db.relationship(
        "Departamento",
        foreign_keys=[
            departamento_id
        ],
    )

    criado_por = db.relationship(
        "Utilizador",
        foreign_keys=[
            criado_por_id
        ],
    )

    __table_args__ = (
        db.UniqueConstraint(
            "escola_id",
            "codigo",
            name="uq_cargo_escola_codigo",
        ),
        db.UniqueConstraint(
            "escola_id",
            "nome",
            name="uq_cargo_escola_nome",
        ),
    )

    @property
    def ativo(self):
        return self.estado == "ativo"

    def __repr__(self):
        return (
            f"<Cargo "
            f"id={self.id} "
            f"escola_id={self.escola_id} "
            f"codigo='{self.codigo}' "
            f"nome='{self.nome}'>"
        )