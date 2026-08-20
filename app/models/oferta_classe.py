from datetime import datetime, timezone

from app.extensions import db


class OfertaClasse(db.Model):
    """
    Contextualiza uma Classe dentro da estrutura académica
    de um determinado ano letivo.

    A tabela Classe continua sendo o catálogo permanente:
        1.ª Classe
        2.ª Classe
        ...
        12.ª Classe

    OfertaClasse diz COMO aquela classe é oferecida:

        Ano letivo
            ↓
        Subsistema
            ↓
        Ciclo (opcional)
            ↓
        Área de formação (opcional)
            ↓
        Curso (opcional)
            ↓
        Classe

    Exemplos:

    2026/2027
    Ensino Secundário Geral
    II Ciclo
    Ciências Físicas e Biológicas
    10.ª Classe

    2026/2027
    Ensino Secundário Pedagógico
    Curso Secundário em Ensino Primário
    10.ª Classe

    2026/2027
    Ensino Técnico-Profissional
    Informática
    Técnico de Informática
    10.ª Classe
    """

    __tablename__ = "ofertas_classes"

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

    subsistema_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "subsistemas_ensino.id",
            ondelete="RESTRICT",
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

    curso_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "cursos.id",
            ondelete="SET NULL",
        ),
        nullable=True,
        index=True,
    )

    codigo = db.Column(
        db.String(100),
        nullable=False,
    )

    nome = db.Column(
        db.String(180),
        nullable=False,
    )

    descricao = db.Column(
        db.String(255),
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

    permite_matriculas = db.Column(
        db.Boolean,
        nullable=False,
        default=True,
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
        back_populates="ofertas_academicas",
    )

    subsistema = db.relationship(
        "SubsistemaEnsino",
        foreign_keys=[subsistema_id],
        back_populates="ofertas_classes",
    )

    ciclo = db.relationship(
        "CicloEnsino",
        foreign_keys=[ciclo_id],
        back_populates="ofertas_classes",
    )

    area = db.relationship(
        "AreaFormacao",
        foreign_keys=[area_id],
        back_populates="ofertas_classes",
    )

    curso = db.relationship(
        "Curso",
        foreign_keys=[curso_id],
        back_populates="ofertas_classes",
    )

    matrizes_curriculares = db.relationship(
    "MatrizCurricular",
    back_populates="oferta_classe",
    cascade="all, delete-orphan",
    order_by="MatrizCurricular.criado_em.desc()",
)

    ofertas_turmas = db.relationship(
    "OfertaTurma",
    back_populates="oferta_classe",
    order_by="OfertaTurma.criado_em.asc()",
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
                "uq_oferta_classe_"
                "escola_ano_codigo"
            ),
        ),
        db.CheckConstraint(
            "ordem >= 0",
            name="ck_oferta_classe_ordem",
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
            f"<OfertaClasse "
            f"id={self.id} "
            f"ano_letivo_id={self.ano_letivo_id} "
            f"classe_id={self.classe_id} "
            f"subsistema_id={self.subsistema_id} "
            f"ciclo_id={self.ciclo_id} "
            f"area_id={self.area_id} "
            f"curso_id={self.curso_id} "
            f"codigo='{self.codigo}'>"
        )
