from datetime import datetime, timezone

from app.extensions import db


class NotaAluno(db.Model):
    """
    Nota de um aluno numa avaliação.

    O vínculo à matrícula congela o contexto escolar do aluno.
    """

    __tablename__ = "notas_alunos"

    id = db.Column(db.Integer, primary_key=True)

    escola_id = db.Column(
        db.Integer,
        db.ForeignKey("escolas.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    avaliacao_id = db.Column(
        db.Integer,
        db.ForeignKey("avaliacoes.id", ondelete="CASCADE"),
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

    nota = db.Column(
        db.Numeric(8, 2),
        nullable=True,
    )

    ausente = db.Column(
        db.Boolean,
        nullable=False,
        default=False,
    )

    justificada = db.Column(
        db.Boolean,
        nullable=False,
        default=False,
    )

    observacoes = db.Column(
        db.String(255),
        nullable=True,
    )

    estado = db.Column(
        db.String(20),
        nullable=False,
        default="lancada",
        index=True,
    )

    lancado_por_id = db.Column(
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
        default=lambda: datetime.now(timezone.utc),
    )

    atualizado_em = db.Column(
        db.DateTime,
        nullable=True,
        onupdate=lambda: datetime.now(timezone.utc),
    )

    avaliacao = db.relationship(
        "Avaliacao",
        back_populates="notas",
        foreign_keys=[avaliacao_id],
    )

    matricula = db.relationship(
        "Matricula",
        foreign_keys=[matricula_id],
    )

    aluno = db.relationship(
        "Aluno",
        foreign_keys=[aluno_id],
    )

    lancado_por = db.relationship(
        "Utilizador",
        foreign_keys=[lancado_por_id],
    )

    __table_args__ = (
        db.UniqueConstraint(
            "avaliacao_id",
            "matricula_id",
            name="uq_nota_avaliacao_matricula",
        ),
        db.CheckConstraint(
            "nota IS NULL OR nota >= 0",
            name="ck_nota_aluno_nao_negativa",
        ),
    )
