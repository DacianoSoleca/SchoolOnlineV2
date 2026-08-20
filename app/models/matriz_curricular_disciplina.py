from datetime import datetime, timezone

from app.extensions import db


class MatrizCurricularDisciplina(db.Model):
    """
    Disciplina pertencente a uma MatrizCurricular.

    Aqui ficam congeladas as regras da disciplina para
    aquele plano curricular específico.

    A Disciplina continua sendo apenas o catálogo permanente.
    """

    __tablename__ = "matrizes_curriculares_disciplinas"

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

    matriz_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "matrizes_curriculares.id",
            ondelete="CASCADE",
        ),
        nullable=False,
        index=True,
    )

    disciplina_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "disciplinas.id",
            ondelete="RESTRICT",
        ),
        nullable=False,
        index=True,
    )

    codigo = db.Column(
        db.String(120),
        nullable=False,
    )

    componente = db.Column(
        db.String(60),
        nullable=True,
        index=True,
    )

    natureza = db.Column(
        db.String(40),
        nullable=False,
        default="obrigatoria",
        index=True,
    )

    obrigatoria = db.Column(
        db.Boolean,
        nullable=False,
        default=True,
        index=True,
    )

    carga_horaria_semanal = db.Column(
        db.Numeric(
            8,
            2,
        ),
        nullable=True,
    )

    carga_horaria_anual = db.Column(
        db.Numeric(
            10,
            2,
        ),
        nullable=True,
    )

    aulas_semanais = db.Column(
        db.Integer,
        nullable=True,
    )

    duracao_aula_minutos = db.Column(
        db.Integer,
        nullable=True,
    )

    coeficiente = db.Column(
        db.Numeric(
            8,
            3,
        ),
        nullable=False,
        default=1,
    )

    nota_maxima = db.Column(
        db.Numeric(
            8,
            2,
        ),
        nullable=False,
        default=20,
    )

    nota_minima_aprovacao = db.Column(
        db.Numeric(
            8,
            2,
        ),
        nullable=False,
        default=10,
    )

    # =========================================================
    # FREQUÊNCIA / ASSIDUIDADE
    # =========================================================

    frequencia_minima_percentual = db.Column(
        db.Numeric(5, 2),
        nullable=False,
        default=75,
    )

    reprova_por_frequencia = db.Column(
        db.Boolean,
        nullable=False,
        default=True,
    )

    faltas_justificadas_contam_limite = db.Column(
        db.Boolean,
        nullable=False,
        default=True,
    )

    permite_exame = db.Column(
        db.Boolean,
        nullable=False,
        default=True,
    )

    permite_recurso = db.Column(
        db.Boolean,
        nullable=False,
        default=True,
    )

    permite_dispensa = db.Column(
        db.Boolean,
        nullable=False,
        default=False,
    )

    conta_media_geral = db.Column(
        db.Boolean,
        nullable=False,
        default=True,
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

    matriz = db.relationship(
        "MatrizCurricular",
        foreign_keys=[matriz_id],
        back_populates="disciplinas",
    )

    disciplina = db.relationship(
        "Disciplina",
        foreign_keys=[disciplina_id],
        back_populates="itens_matrizes",
    )

    ofertas_turmas = db.relationship(
    "OfertaTurmaDisciplina",
    back_populates="matriz_disciplina",
    foreign_keys="OfertaTurmaDisciplina.matriz_disciplina_id",
    order_by="OfertaTurmaDisciplina.criado_em.asc()",
)

    criado_por = db.relationship(
        "Utilizador",
        foreign_keys=[criado_por_id],
    )

    __table_args__ = (
        db.UniqueConstraint(
            "matriz_id",
            "disciplina_id",
            name=(
                "uq_matriz_disciplina_"
                "matriz_disciplina"
            ),
        ),
        db.UniqueConstraint(
            "escola_id",
            "matriz_id",
            "codigo",
            name=(
                "uq_matriz_disciplina_"
                "escola_matriz_codigo"
            ),
        ),
        db.CheckConstraint(
            "coeficiente > 0",
            name=(
                "ck_matriz_disciplina_"
                "coeficiente"
            ),
        ),
        db.CheckConstraint(
            "nota_maxima > 0",
            name=(
                "ck_matriz_disciplina_"
                "nota_maxima"
            ),
        ),
        db.CheckConstraint(
            "frequencia_minima_percentual >= 0 AND frequencia_minima_percentual <= 100",
            name="ck_matriz_disciplina_frequencia_minima",
        ),
        db.CheckConstraint(
            """
            nota_minima_aprovacao >= 0
            AND nota_minima_aprovacao <= nota_maxima
            """,
            name=(
                "ck_matriz_disciplina_"
                "nota_aprovacao"
            ),
        ),
        db.CheckConstraint(
            """
            carga_horaria_semanal IS NULL
            OR carga_horaria_semanal >= 0
            """,
            name=(
                "ck_matriz_disciplina_"
                "carga_semanal"
            ),
        ),
        db.CheckConstraint(
            """
            carga_horaria_anual IS NULL
            OR carga_horaria_anual >= 0
            """,
            name=(
                "ck_matriz_disciplina_"
                "carga_anual"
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
            f"<MatrizCurricularDisciplina "
            f"id={self.id} "
            f"matriz_id={self.matriz_id} "
            f"disciplina_id={self.disciplina_id}>"
        )
