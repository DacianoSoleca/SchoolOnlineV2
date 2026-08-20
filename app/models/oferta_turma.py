from datetime import datetime, timezone

from app.extensions import db


class OfertaTurma(db.Model):
    """
    Contextualiza uma Turma dentro de uma OfertaClasse
    e de uma MatrizCurricular.

    A tabela Turma continua representando a turma permanente
    criada para um ano letivo/classe.

    OfertaTurma define a estrutura curricular efetivamente
    aplicada àquela turma.
    """

    __tablename__ = "ofertas_turmas"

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

    turma_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "turmas.id",
            ondelete="CASCADE",
        ),
        nullable=False,
        index=True,
    )

    oferta_classe_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "ofertas_classes.id",
            ondelete="RESTRICT",
        ),
        nullable=False,
        index=True,
    )

    matriz_curricular_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "matrizes_curriculares.id",
            ondelete="RESTRICT",
        ),
        nullable=False,
        index=True,
    )

    codigo = db.Column(
        db.String(120),
        nullable=False,
    )

    nome = db.Column(
        db.String(180),
        nullable=False,
    )

    estado = db.Column(
        db.String(20),
        nullable=False,
        default="ativo",
        index=True,
    )

    data_inicio = db.Column(
        db.Date,
        nullable=True,
    )

    data_fim = db.Column(
        db.Date,
        nullable=True,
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

    ano_letivo = db.relationship(
        "AnoLetivo",
        foreign_keys=[ano_letivo_id],
    )

    turma = db.relationship(
        "Turma",
        foreign_keys=[turma_id],
        back_populates="ofertas_academicas",
    )

    oferta_classe = db.relationship(
        "OfertaClasse",
        foreign_keys=[oferta_classe_id],
        back_populates="ofertas_turmas",
    )

    matriz_curricular = db.relationship(
        "MatrizCurricular",
        foreign_keys=[matriz_curricular_id],
        back_populates="ofertas_turmas",
    )

    disciplinas = db.relationship(
        "OfertaTurmaDisciplina",
        back_populates="oferta_turma",
        cascade="all, delete-orphan",
        order_by=(
            "OfertaTurmaDisciplina.ordem.asc(), "
            "OfertaTurmaDisciplina.id.asc()"
        ),
    )

    criado_por = db.relationship(
        "Utilizador",
        foreign_keys=[criado_por_id],
    )

    __table_args__ = (
        db.UniqueConstraint(
            "escola_id",
            "ano_letivo_id",
            "turma_id",
            name=(
                "uq_oferta_turma_"
                "escola_ano_turma"
            ),
        ),
        db.UniqueConstraint(
            "escola_id",
            "ano_letivo_id",
            "codigo",
            name=(
                "uq_oferta_turma_"
                "escola_ano_codigo"
            ),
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
            f"<OfertaTurma "
            f"id={self.id} "
            f"turma_id={self.turma_id} "
            f"oferta_classe_id={self.oferta_classe_id} "
            f"matriz_curricular_id={self.matriz_curricular_id} "
            f"codigo='{self.codigo}'>"
        )
