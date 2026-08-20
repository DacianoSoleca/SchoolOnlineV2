from datetime import datetime, timezone

from app.extensions import db


class FrequenciaAluno(db.Model):
    """Frequência de um aluno numa AulaRealizada."""

    __tablename__ = "frequencias_alunos"

    id = db.Column(db.Integer, primary_key=True)

    escola_id = db.Column(
        db.Integer,
        db.ForeignKey("escolas.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    aula_realizada_id = db.Column(
        db.Integer,
        db.ForeignKey("aulas_realizadas.id", ondelete="CASCADE"),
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

    situacao = db.Column(
        db.String(30),
        nullable=False,
        default="presente",
        index=True,
    )
    observacoes = db.Column(db.String(255), nullable=True)

    registado_por_id = db.Column(
        db.Integer,
        db.ForeignKey("utilizadores.id", ondelete="SET NULL"),
        nullable=True,
    )
    justificado_por_id = db.Column(
        db.Integer,
        db.ForeignKey("utilizadores.id", ondelete="SET NULL"),
        nullable=True,
    )
    justificado_em = db.Column(db.DateTime, nullable=True)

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

    aula_realizada = db.relationship(
        "AulaRealizada",
        back_populates="frequencias",
        foreign_keys=[aula_realizada_id],
    )
    matricula = db.relationship("Matricula", foreign_keys=[matricula_id])
    aluno = db.relationship("Aluno", foreign_keys=[aluno_id])
    registado_por = db.relationship("Utilizador", foreign_keys=[registado_por_id])
    justificado_por = db.relationship("Utilizador", foreign_keys=[justificado_por_id])

    justificativas = db.relationship(
        "JustificativaFalta",
        back_populates="frequencia",
        cascade="all, delete-orphan",
        order_by="JustificativaFalta.registado_em.desc()",
    )

    __table_args__ = (
        db.UniqueConstraint(
            "aula_realizada_id",
            "matricula_id",
            name="uq_frequencia_aula_matricula",
        ),
        db.CheckConstraint(
            "situacao IN ('presente', 'falta', 'falta_justificada')",
            name="ck_frequencia_aluno_situacao",
        ),
    )

    @property
    def presente(self):
        return self.situacao == "presente"

    @property
    def falta(self):
        return self.situacao == "falta"

    @property
    def falta_justificada(self):
        return self.situacao == "falta_justificada"
