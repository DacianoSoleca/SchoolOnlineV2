from datetime import datetime, timezone

from app.extensions import db


class Curso(db.Model):
    """
    Curso académico ou profissional oferecido pela escola.

    É especialmente útil para:
    - Ensino Secundário Pedagógico;
    - Ensino Secundário Técnico-Profissional;
    - outros subsistemas que organizem a formação por cursos.

    O curso pertence sempre a um subsistema.
    Ciclo e área de formação são opcionais para permitir
    diferentes organizações curriculares.
    """

    __tablename__ = "cursos"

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

    subsistema_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "subsistemas_ensino.id",
            ondelete="CASCADE",
        ),
        nullable=False,
        index=True,
    )

    ciclo_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "ciclos_ensino.id",
            ondelete="SET NULL",
        ),
        nullable=True,
        index=True,
    )

    area_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "areas_formacao.id",
            ondelete="SET NULL",
        ),
        nullable=True,
        index=True,
    )

    codigo = db.Column(
        db.String(70),
        nullable=False,
    )

    nome = db.Column(
        db.String(180),
        nullable=False,
    )

    nome_curto = db.Column(
        db.String(80),
        nullable=True,
    )

    tipo = db.Column(
        db.String(50),
        nullable=False,
        default="curso",
        index=True,
    )

    modalidade = db.Column(
        db.String(60),
        nullable=True,
        index=True,
    )

    duracao_anos = db.Column(
        db.Integer,
        nullable=True,
    )

    carga_horaria_total = db.Column(
        db.Numeric(
            10,
            2,
        ),
        nullable=True,
    )

    nivel_qualificacao = db.Column(
        db.String(80),
        nullable=True,
    )

    habilitacao_saida = db.Column(
        db.String(180),
        nullable=True,
    )

    descricao = db.Column(
        db.Text,
        nullable=True,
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

    subsistema = db.relationship(
        "SubsistemaEnsino",
        foreign_keys=[
            subsistema_id
        ],
        back_populates="cursos",
    )

    ciclo = db.relationship(
        "CicloEnsino",
        foreign_keys=[
            ciclo_id
        ],
        back_populates="cursos",
    )

    area = db.relationship(
        "AreaFormacao",
        foreign_keys=[
            area_id
        ],
        back_populates="cursos",
    )

    ofertas_classes = db.relationship(
    "OfertaClasse",
    back_populates="curso",
    foreign_keys="OfertaClasse.curso_id",
    order_by="OfertaClasse.ordem.asc()",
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
            "subsistema_id",
            "codigo",
            name=(
                "uq_curso_"
                "escola_subsistema_codigo"
            ),
        ),
        db.UniqueConstraint(
            "escola_id",
            "subsistema_id",
            "nome",
            name=(
                "uq_curso_"
                "escola_subsistema_nome"
            ),
        ),
        db.CheckConstraint(
            """
            duracao_anos IS NULL
            OR duracao_anos > 0
            """,
            name="ck_curso_duracao_anos",
        ),
        db.CheckConstraint(
            """
            carga_horaria_total IS NULL
            OR carga_horaria_total >= 0
            """,
            name="ck_curso_carga_horaria_total",
        ),
    )

    @property
    def esta_ativo(self):
        return self.estado == "ativo"

    def __repr__(self):
        return (
            f"<Curso "
            f"id={self.id} "
            f"escola_id={self.escola_id} "
            f"subsistema_id={self.subsistema_id} "
            f"ciclo_id={self.ciclo_id} "
            f"area_id={self.area_id} "
            f"codigo='{self.codigo}' "
            f"nome='{self.nome}'>"
        )
