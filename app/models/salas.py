from datetime import datetime, timezone

from app.extensions import db


class Sala(db.Model):
    """
    Sala física pertencente a uma escola.

    A sala é um recurso institucional permanente.
    Turmas apenas referenciam uma sala já cadastrada.

    A disponibilidade da sala é validada operacionalmente
    por ano letivo + turno.
    """

    __tablename__ = "salas"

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

    codigo = db.Column(
        db.String(50),
        nullable=False,
    )

    nome = db.Column(
        db.String(120),
        nullable=False,
    )

    bloco = db.Column(
        db.String(100),
        nullable=True,
    )

    localizacao = db.Column(
        db.String(180),
        nullable=True,
    )

    capacidade = db.Column(
        db.Integer,
        nullable=True,
    )

    estado = db.Column(
        db.String(20),
        nullable=False,
        default="ativo",
        index=True,
    )

    observacoes = db.Column(
        db.Text,
        nullable=True,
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
        foreign_keys=[escola_id],
    )

    criado_por = db.relationship(
        "Utilizador",
        foreign_keys=[criado_por_id],
    )

    turmas = db.relationship(
        "Turma",
        back_populates="sala_obj",
        foreign_keys="Turma.sala_id",
    )

    __table_args__ = (
        db.UniqueConstraint(
            "escola_id",
            "codigo",
            name="uq_sala_escola_codigo",
        ),
        db.UniqueConstraint(
            "escola_id",
            "nome",
            name="uq_sala_escola_nome",
        ),
        db.CheckConstraint(
            "capacidade IS NULL OR capacidade > 0",
            name="ck_sala_capacidade",
        ),
    )

    @property
    def esta_ativa(self):
        return (
            self.estado == "ativo"
            and self.arquivado_em is None
        )

    def __repr__(self):
        return (
            f"<Sala "
            f"id={self.id} "
            f"escola_id={self.escola_id} "
            f"codigo='{self.codigo}' "
            f"nome='{self.nome}'>"
        )
