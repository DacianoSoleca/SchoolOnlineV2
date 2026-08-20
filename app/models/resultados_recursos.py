from datetime import datetime, timezone

from app.extensions import db


class ResultadoRecurso(db.Model):
    """Resultado de um exame de recurso de uma disciplina."""

    __tablename__ = "resultados_recursos"

    id = db.Column(db.Integer, primary_key=True)

    escola_id = db.Column(
        db.Integer,
        db.ForeignKey("escolas.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    ano_letivo_id = db.Column(
        db.Integer,
        db.ForeignKey("anos_letivos.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    matricula_id = db.Column(
        db.Integer,
        db.ForeignKey("matriculas.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    oferta_turma_disciplina_id = db.Column(
        db.Integer,
        db.ForeignKey("ofertas_turmas_disciplinas.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    disciplina_id = db.Column(
        db.Integer,
        db.ForeignKey("disciplinas.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    nota_recurso = db.Column(db.Numeric(8, 2), nullable=True)
    nota_maxima = db.Column(db.Numeric(8, 2), nullable=False, default=20)
    nota_minima_aprovacao = db.Column(db.Numeric(8, 2), nullable=False, default=10)

    resultado = db.Column(
        db.String(20),
        nullable=False,
        default="pendente",
        index=True,
    )

    observacoes = db.Column(db.Text, nullable=True)

    lancado_por_id = db.Column(
        db.Integer,
        db.ForeignKey("utilizadores.id", ondelete="SET NULL"),
        nullable=True,
    )

    lancado_em = db.Column(
        db.DateTime,
        nullable=True,
    )

    criado_em = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    atualizado_em = db.Column(
        db.DateTime,
        nullable=True,
        onupdate=lambda: datetime.now(timezone.utc),
    )

    matricula = db.relationship("Matricula", foreign_keys=[matricula_id])
    oferta_turma_disciplina = db.relationship(
        "OfertaTurmaDisciplina",
        foreign_keys=[oferta_turma_disciplina_id],
    )
    disciplina = db.relationship("Disciplina", foreign_keys=[disciplina_id])
    lancado_por = db.relationship("Utilizador", foreign_keys=[lancado_por_id])

    __table_args__ = (
        db.UniqueConstraint(
            "matricula_id",
            "oferta_turma_disciplina_id",
            name="uq_resultado_recurso_matricula_disciplina",
        ),
        db.CheckConstraint(
            "nota_recurso IS NULL OR nota_recurso >= 0",
            name="ck_resultado_recurso_nota_nao_negativa",
        ),
        db.CheckConstraint(
            "nota_maxima > 0",
            name="ck_resultado_recurso_nota_maxima",
        ),
        db.CheckConstraint(
            "nota_minima_aprovacao >= 0 AND nota_minima_aprovacao <= nota_maxima",
            name="ck_resultado_recurso_nota_minima",
        ),
    )

    def __repr__(self):
        return (
            f"<ResultadoRecurso id={self.id} "
            f"matricula_id={self.matricula_id} "
            f"disciplina_id={self.disciplina_id} "
            f"resultado='{self.resultado}'>"
        )
