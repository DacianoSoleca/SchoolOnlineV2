from datetime import datetime, timezone

from app.extensions import db


class Turma(db.Model):
    """
    Turma académica de uma escola num determinado ano letivo.

    A turma pertence:
    - a uma escola;
    - a um ano letivo;
    - a uma classe;
    - opcionalmente a uma sala física cadastrada.

    O contexto curricular é aplicado posteriormente por OfertaTurma.
    """

    __tablename__ = "turmas"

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

    ano_letivo_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "anos_letivos.id",
            ondelete="CASCADE",
        ),
        nullable=False,
        index=True,
    )

    classe_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "classes.id",
            ondelete="RESTRICT",
        ),
        nullable=False,
        index=True,
    )

    sala_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "salas.id",
            ondelete="SET NULL",
        ),
        nullable=True,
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

    descricao = db.Column(
        db.String(255),
        nullable=True,
    )

    turno = db.Column(
        db.String(30),
        nullable=True,
        index=True,
    )

    capacidade = db.Column(
        db.Integer,
        nullable=True,
    )

    diretor_turma_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "funcionarios.id",
            ondelete="SET NULL",
        ),
        nullable=True,
        index=True,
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

    ano_letivo = db.relationship(
        "AnoLetivo",
        foreign_keys=[ano_letivo_id],
    )

    classe = db.relationship(
        "Classe",
        foreign_keys=[classe_id],
    )

    sala_obj = db.relationship(
        "Sala",
        foreign_keys=[sala_id],
        back_populates="turmas",
    )

    ofertas_academicas = db.relationship(
        "OfertaTurma",
        back_populates="turma",
        foreign_keys="OfertaTurma.turma_id",
        order_by="OfertaTurma.criado_em.desc()",
    )

    diretor_turma = db.relationship(
        "Funcionario",
        foreign_keys=[diretor_turma_id],
    )

    criado_por = db.relationship(
        "Utilizador",
        foreign_keys=[criado_por_id],
    )

    __table_args__ = (
        db.UniqueConstraint(
            "escola_id",
            "ano_letivo_id",
            "codigo",
            name=(
                "uq_turma_escola_"
                "ano_codigo"
            ),
        ),
        db.UniqueConstraint(
            "escola_id",
            "ano_letivo_id",
            "nome",
            name=(
                "uq_turma_escola_"
                "ano_nome"
            ),
        ),
        db.CheckConstraint(
            "capacidade IS NULL OR capacidade > 0",
            name="ck_turma_capacidade",
        ),
    )

    @property
    def esta_ativa(self):
        return self.estado == "ativo"

    @property
    def tem_limite(self):
        return bool(
            self.capacidade
            and self.capacidade > 0
        )

    @property
    def sala_nome(self):
        return (
            self.sala_obj.nome
            if self.sala_obj
            else None
        )

    def __repr__(self):
        return (
            f"<Turma "
            f"id={self.id} "
            f"escola_id={self.escola_id} "
            f"ano_letivo_id={self.ano_letivo_id} "
            f"classe_id={self.classe_id} "
            f"sala_id={self.sala_id} "
            f"codigo='{self.codigo}' "
            f"nome='{self.nome}'>"
        )
