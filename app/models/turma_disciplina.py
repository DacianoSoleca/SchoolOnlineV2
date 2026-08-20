from datetime import datetime, timezone

from app.extensions import db


class TurmaDisciplina(db.Model):
    __tablename__ = "turmas_disciplinas"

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

    turma_id = db.Column(
        db.Integer,
        db.ForeignKey("turmas.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    classe_disciplina_id = db.Column(
        db.Integer,
        db.ForeignKey("classes_disciplinas.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    disciplina_id = db.Column(
        db.Integer,
        db.ForeignKey("disciplinas.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    professor_id = db.Column(
        db.Integer,
        db.ForeignKey("funcionarios.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    codigo = db.Column(db.String(80), nullable=False)
    carga_horaria_semanal = db.Column(db.Numeric(6, 2), nullable=True)
    aulas_semanais = db.Column(db.Integer, nullable=True)
    estado = db.Column(db.String(20), nullable=False, default="ativo", index=True)
    data_inicio = db.Column(db.Date, nullable=True)
    data_fim = db.Column(db.Date, nullable=True)
    observacoes = db.Column(db.Text, nullable=True)

    criado_por_id = db.Column(
        db.Integer,
        db.ForeignKey("utilizadores.id", ondelete="SET NULL"),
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

    arquivado_em = db.Column(db.DateTime, nullable=True)

    escola = db.relationship("Escola", foreign_keys=[escola_id])
    ano_letivo = db.relationship("AnoLetivo", foreign_keys=[ano_letivo_id])
    turma = db.relationship("Turma", foreign_keys=[turma_id])

    classe_disciplina = db.relationship(
        "ClasseDisciplina",
        foreign_keys=[classe_disciplina_id],
        back_populates="turmas",
    )

    disciplina = db.relationship(
        "Disciplina",
        foreign_keys=[disciplina_id],
        back_populates="turmas_associadas",
    )

    professor = db.relationship("Funcionario", foreign_keys=[professor_id])
    criado_por = db.relationship("Utilizador", foreign_keys=[criado_por_id])

    __table_args__ = (
        db.UniqueConstraint(
            "escola_id",
            "ano_letivo_id",
            "turma_id",
            "disciplina_id",
            name="uq_turma_disciplina_escola_ano_turma_disc",
        ),
        db.UniqueConstraint(
            "escola_id",
            "ano_letivo_id",
            "codigo",
            name="uq_turma_disciplina_escola_ano_codigo",
        ),
    )

    @property
    def esta_ativa(self):
        return self.estado == "ativo"

    def __repr__(self):
        return (
            f"<TurmaDisciplina id={self.id} "
            f"turma_id={self.turma_id} "
            f"disciplina_id={self.disciplina_id} "
            f"professor_id={self.professor_id}>"
        )
