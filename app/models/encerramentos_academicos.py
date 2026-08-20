from datetime import datetime, timezone

from app.extensions import db


class EncerramentoAcademico(db.Model):
    """
    Snapshot da decisão académica anual de uma matrícula.

    Não substitui a matrícula nem as notas.
    Regista a decisão final que encerrou o ano letivo
    e prepara a transição académica quando aplicável.
    """

    __tablename__ = "encerramentos_academicos"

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
        db.ForeignKey("matriculas.id", ondelete="RESTRICT"),
        nullable=False,
        unique=True,
        index=True,
    )

    aluno_id = db.Column(
        db.Integer,
        db.ForeignKey("alunos.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    turma_id = db.Column(
        db.Integer,
        db.ForeignKey("turmas.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    classe_id = db.Column(
        db.Integer,
        db.ForeignKey("classes.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    resultado_final = db.Column(
        db.String(40),
        nullable=False,
        index=True,
    )

    situacao_final = db.Column(
        db.String(80),
        nullable=False,
        index=True,
    )

    total_disciplinas = db.Column(
        db.Integer,
        nullable=False,
        default=0,
    )

    disciplinas_positivas = db.Column(
        db.Integer,
        nullable=False,
        default=0,
    )

    disciplinas_negativas = db.Column(
        db.Integer,
        nullable=False,
        default=0,
    )

    disciplinas_incompletas = db.Column(
        db.Integer,
        nullable=False,
        default=0,
    )

    detalhes_resultado = db.Column(
        db.JSON,
        nullable=True,
    )

    proximo_ano_letivo_id = db.Column(
        db.Integer,
        db.ForeignKey("anos_letivos.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    proxima_classe_id = db.Column(
        db.Integer,
        db.ForeignKey("classes.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    nova_matricula_id = db.Column(
        db.Integer,
        db.ForeignKey("matriculas.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    observacoes = db.Column(
        db.Text,
        nullable=True,
    )

    encerrado_por_id = db.Column(
        db.Integer,
        db.ForeignKey("utilizadores.id", ondelete="SET NULL"),
        nullable=True,
    )

    encerrado_em = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        index=True,
    )

    escola = db.relationship(
        "Escola",
        foreign_keys=[escola_id],
    )

    ano_letivo = db.relationship(
        "AnoLetivo",
        foreign_keys=[ano_letivo_id],
    )

    matricula = db.relationship(
        "Matricula",
        foreign_keys=[matricula_id],
    )

    aluno = db.relationship(
        "Aluno",
        foreign_keys=[aluno_id],
    )

    turma = db.relationship(
        "Turma",
        foreign_keys=[turma_id],
    )

    classe = db.relationship(
        "Classe",
        foreign_keys=[classe_id],
    )

    proximo_ano_letivo = db.relationship(
        "AnoLetivo",
        foreign_keys=[proximo_ano_letivo_id],
    )

    proxima_classe = db.relationship(
        "Classe",
        foreign_keys=[proxima_classe_id],
    )

    nova_matricula = db.relationship(
        "Matricula",
        foreign_keys=[nova_matricula_id],
    )

    encerrado_por = db.relationship(
        "Utilizador",
        foreign_keys=[encerrado_por_id],
    )

    __table_args__ = (
        db.CheckConstraint(
            "total_disciplinas >= 0",
            name="ck_encerramento_total_disciplinas",
        ),
        db.CheckConstraint(
            "disciplinas_positivas >= 0",
            name="ck_encerramento_disciplinas_positivas",
        ),
        db.CheckConstraint(
            "disciplinas_negativas >= 0",
            name="ck_encerramento_disciplinas_negativas",
        ),
        db.CheckConstraint(
            "disciplinas_incompletas >= 0",
            name="ck_encerramento_disciplinas_incompletas",
        ),
    )

    @property
    def esta_encerrado(self):
        return self.resultado_final in {
            "aprovado",
            "reprovado",
            "recurso",
            "transita_pendente",
        }

    def __repr__(self):
        return (
            f"<EncerramentoAcademico "
            f"id={self.id} "
            f"matricula_id={self.matricula_id} "
            f"resultado='{self.resultado_final}'>"
        )
