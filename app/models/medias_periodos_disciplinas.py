from datetime import datetime, timezone

from app.extensions import db


class MediaPeriodoDisciplina(db.Model):
    """
    Snapshot calculado da média de um aluno numa disciplina
    e período letivo.

    As notas brutas permanecem em NotaAluno.
    Este registo pode ser recalculado enquanto o período
    estiver aberto e fica congelado quando o período fecha.
    """

    __tablename__ = "medias_periodos_disciplinas"

    id = db.Column(db.Integer, primary_key=True)

    escola_id = db.Column(
        db.Integer,
        db.ForeignKey("escolas.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    ano_letivo_id = db.Column(
        db.Integer,
        db.ForeignKey("anos_letivos.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    periodo_letivo_id = db.Column(
        db.Integer,
        db.ForeignKey("periodos_letivos.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    oferta_turma_disciplina_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "ofertas_turmas_disciplinas.id",
            ondelete="CASCADE",
        ),
        nullable=False,
        index=True,
    )

    matricula_id = db.Column(
        db.Integer,
        db.ForeignKey("matriculas.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    aluno_id = db.Column(
        db.Integer,
        db.ForeignKey("alunos.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    media = db.Column(
        db.Numeric(8, 2),
        nullable=True,
    )

    nota_maxima = db.Column(
        db.Numeric(8, 2),
        nullable=False,
    )

    nota_minima_aprovacao = db.Column(
        db.Numeric(8, 2),
        nullable=False,
    )

    total_avaliacoes = db.Column(
        db.Integer,
        nullable=False,
        default=0,
    )

    total_avaliacoes_com_nota = db.Column(
        db.Integer,
        nullable=False,
        default=0,
    )

    soma_pesos = db.Column(
        db.Numeric(10, 2),
        nullable=False,
        default=0,
    )

    resultado = db.Column(
        db.String(30),
        nullable=False,
        default="sem_nota",
        index=True,
    )

    estado = db.Column(
        db.String(20),
        nullable=False,
        default="calculada",
        index=True,
    )

    detalhes_calculo = db.Column(
        db.JSON,
        nullable=True,
    )

    calculado_por_id = db.Column(
        db.Integer,
        db.ForeignKey("utilizadores.id", ondelete="SET NULL"),
        nullable=True,
    )

    calculado_em = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    atualizado_em = db.Column(
        db.DateTime,
        nullable=True,
        onupdate=lambda: datetime.now(timezone.utc),
    )

    escola = db.relationship("Escola", foreign_keys=[escola_id])
    periodo_letivo = db.relationship(
        "PeriodoLetivo",
        foreign_keys=[periodo_letivo_id],
    )
    oferta_turma_disciplina = db.relationship(
        "OfertaTurmaDisciplina",
        foreign_keys=[oferta_turma_disciplina_id],
    )
    matricula = db.relationship("Matricula", foreign_keys=[matricula_id])
    aluno = db.relationship("Aluno", foreign_keys=[aluno_id])
    calculado_por = db.relationship(
        "Utilizador",
        foreign_keys=[calculado_por_id],
    )

    __table_args__ = (
        db.UniqueConstraint(
            "periodo_letivo_id",
            "oferta_turma_disciplina_id",
            "matricula_id",
            name="uq_media_periodo_disciplina_matricula",
        ),
        db.CheckConstraint(
            "media IS NULL OR media >= 0",
            name="ck_media_periodo_nao_negativa",
        ),
        db.CheckConstraint(
            "nota_maxima > 0",
            name="ck_media_periodo_nota_maxima",
        ),
        db.CheckConstraint(
            "nota_minima_aprovacao >= 0",
            name="ck_media_periodo_nota_minima",
        ),
    )
