from datetime import datetime, timezone

from app.extensions import db


class OfertaTurmaDisciplina(db.Model):
    """
    Disciplina efetivamente ministrada numa OfertaTurma.

    A regra curricular vem de MatrizCurricularDisciplina.

    Aqui ficam apenas os dados operacionais da turma:
    - professor;
    - carga efetiva;
    - aulas semanais;
    - datas de vigência;
    - estado;
    - observações.

    Horários, avaliações, notas e presenças deverão
    referenciar esta entidade.
    """

    __tablename__ = "ofertas_turmas_disciplinas"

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

    oferta_turma_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "ofertas_turmas.id",
            ondelete="CASCADE",
        ),
        nullable=False,
        index=True,
    )

    matriz_disciplina_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "matrizes_curriculares_disciplinas.id",
            ondelete="RESTRICT",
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

    professor_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "funcionarios.id",
            ondelete="SET NULL",
        ),
        nullable=True,
        index=True,
    )

    codigo = db.Column(
        db.String(140),
        nullable=False,
    )

    carga_horaria_semanal = db.Column(
        db.Numeric(
            8,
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

    oferta_turma = db.relationship(
        "OfertaTurma",
        foreign_keys=[oferta_turma_id],
        back_populates="disciplinas",
    )

    matriz_disciplina = db.relationship(
        "MatrizCurricularDisciplina",
        foreign_keys=[matriz_disciplina_id],
        back_populates="ofertas_turmas",
    )

    disciplina = db.relationship(
        "Disciplina",
        foreign_keys=[disciplina_id],
        back_populates="ofertas_turmas",
    )

    professor = db.relationship(
        "Funcionario",
        foreign_keys=[professor_id],
    )

    criado_por = db.relationship(
        "Utilizador",
        foreign_keys=[criado_por_id],
    )

    __table_args__ = (
        db.UniqueConstraint(
            "oferta_turma_id",
            "matriz_disciplina_id",
            name=(
                "uq_oferta_turma_disciplina_"
                "oferta_matriz_disc"
            ),
        ),
        db.UniqueConstraint(
            "escola_id",
            "ano_letivo_id",
            "codigo",
            name=(
                "uq_oferta_turma_disciplina_"
                "escola_ano_codigo"
            ),
        ),
        db.CheckConstraint(
            """
            carga_horaria_semanal IS NULL
            OR carga_horaria_semanal >= 0
            """,
            name=(
                "ck_oferta_turma_disciplina_"
                "carga_semanal"
            ),
        ),
        db.CheckConstraint(
            """
            aulas_semanais IS NULL
            OR aulas_semanais >= 0
            """,
            name=(
                "ck_oferta_turma_disciplina_"
                "aulas_semanais"
            ),
        ),
        db.CheckConstraint(
            """
            duracao_aula_minutos IS NULL
            OR duracao_aula_minutos > 0
            """,
            name=(
                "ck_oferta_turma_disciplina_"
                "duracao_aula"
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
            f"<OfertaTurmaDisciplina "
            f"id={self.id} "
            f"oferta_turma_id={self.oferta_turma_id} "
            f"disciplina_id={self.disciplina_id} "
            f"professor_id={self.professor_id}>"
        )
