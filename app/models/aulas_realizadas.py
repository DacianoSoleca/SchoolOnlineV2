from datetime import datetime, timezone

from app.extensions import db


class AulaRealizada(db.Model):
    """
    Ocorrência real de uma aula prevista no HorarioAula.

    HorarioAula é a programação semanal.
    AulaRealizada congela a ocorrência numa data concreta para
    permitir frequência, conteúdo lecionado, fecho e auditoria.
    """

    __tablename__ = "aulas_realizadas"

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
    horario_aula_id = db.Column(
        db.Integer,
        db.ForeignKey("horarios_aulas.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    oferta_turma_id = db.Column(
        db.Integer,
        db.ForeignKey("ofertas_turmas.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    oferta_turma_disciplina_id = db.Column(
        db.Integer,
        db.ForeignKey("ofertas_turmas_disciplinas.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    turma_id = db.Column(
        db.Integer,
        db.ForeignKey("turmas.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    professor_id = db.Column(
        db.Integer,
        db.ForeignKey("funcionarios.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    data_aula = db.Column(db.Date, nullable=False, index=True)
    hora_inicio = db.Column(db.Time, nullable=False)
    hora_fim = db.Column(db.Time, nullable=False)

    estado = db.Column(
        db.String(20),
        nullable=False,
        default="aberta",
        index=True,
    )

    conteudo_lecionado = db.Column(db.Text, nullable=True)
    observacoes = db.Column(db.Text, nullable=True)

    criado_por_id = db.Column(
        db.Integer,
        db.ForeignKey("utilizadores.id", ondelete="SET NULL"),
        nullable=True,
    )
    fechado_por_id = db.Column(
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
    fechado_em = db.Column(db.DateTime, nullable=True)
    arquivado_em = db.Column(db.DateTime, nullable=True)

    horario_aula = db.relationship("HorarioAula", foreign_keys=[horario_aula_id])
    oferta_turma = db.relationship("OfertaTurma", foreign_keys=[oferta_turma_id])
    oferta_turma_disciplina = db.relationship(
        "OfertaTurmaDisciplina",
        foreign_keys=[oferta_turma_disciplina_id],
    )
    turma = db.relationship("Turma", foreign_keys=[turma_id])
    professor = db.relationship("Funcionario", foreign_keys=[professor_id])
    criado_por = db.relationship("Utilizador", foreign_keys=[criado_por_id])
    fechado_por = db.relationship("Utilizador", foreign_keys=[fechado_por_id])

    frequencias = db.relationship(
        "FrequenciaAluno",
        back_populates="aula_realizada",
        cascade="all, delete-orphan",
        order_by="FrequenciaAluno.aluno_id.asc()",
    )

    historico = db.relationship(
        "HistoricoChamada",
        back_populates="aula_realizada",
        cascade="all, delete-orphan",
        order_by="HistoricoChamada.criado_em.desc()",
    )

    __table_args__ = (
        db.UniqueConstraint(
            "horario_aula_id",
            "data_aula",
            name="uq_aula_realizada_horario_data",
        ),
        db.CheckConstraint(
            "hora_fim > hora_inicio",
            name="ck_aula_realizada_horas",
        ),
    )

    @property
    def esta_aberta(self):
        return self.estado == "aberta" and self.arquivado_em is None

    @property
    def esta_fechada(self):
        return self.estado == "fechada" and self.arquivado_em is None
