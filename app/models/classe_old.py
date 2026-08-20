from datetime import datetime, timezone

from app.extensions import db


class Classe(db.Model):
    """
    Classe/nível académico permanente de uma escola.

    Exemplos:
    - Iniciação
    - 1.ª Classe
    - 2.ª Classe
    - 7.ª Classe
    - 10.ª Classe

    A classe não determina, por si só, subsistema, ciclo,
    área ou curso.

    Esse contexto é definido por OfertaClasse.
    """

    __tablename__ = "classes"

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
        db.String(40),
        nullable=False,
    )

    nome = db.Column(
        db.String(100),
        nullable=False,
    )

    descricao = db.Column(
        db.String(255),
        nullable=True,
    )

    nivel = db.Column(
        db.Integer,
        nullable=True,
        index=True,
    )

    ciclo = db.Column(
        db.String(60),
        nullable=True,
        index=True,
    )

    ordem = db.Column(
        db.Integer,
        nullable=False,
        default=0,
    )

    idade_minima = db.Column(
        db.Integer,
        nullable=True,
    )

    idade_maxima = db.Column(
        db.Integer,
        nullable=True,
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
        foreign_keys=[escola_id],
    )

    criado_por = db.relationship(
        "Utilizador",
        foreign_keys=[criado_por_id],
    )

    ofertas_academicas = db.relationship(
        "OfertaClasse",
        back_populates="classe",
        order_by="OfertaClasse.criado_em.desc()",
    )

    ofertas_academicas = db.relationship(
    "OfertaClasse",
    back_populates="classe",
    order_by="OfertaClasse.criado_em.desc()",
)

    __table_args__ = (
        db.UniqueConstraint(
            "escola_id",
            "codigo",
            name="uq_classe_escola_codigo",
        ),
        db.UniqueConstraint(
            "escola_id",
            "nome",
            name="uq_classe_escola_nome",
        ),
    )

    @property
    def esta_ativa(self):
        return self.estado == "ativo"

    def __repr__(self):
        return (
            f"<Classe "
            f"id={self.id} "
            f"escola_id={self.escola_id} "
            f"codigo='{self.codigo}' "
            f"nome='{self.nome}'>"
        )
