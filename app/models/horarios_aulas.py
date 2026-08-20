from datetime import datetime, timezone

from app.extensions import db


class HorarioAula(db.Model):
    """
    Aula semanal programada para uma disciplina de uma turma.

    Cada registo representa UM tempo/aula curricular.
    A duração é herdada de OfertaTurmaDisciplina.

    Conflitos de sobreposição são validados pelo MotorHorarioEscolar:
    - turma;
    - professor;
    - sala;
    - turno;
    - quantidade semanal da disciplina.
    """

    __tablename__ = "horarios_aulas"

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

    oferta_turma_disciplina_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "ofertas_turmas_disciplinas.id",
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

    professor_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "funcionarios.id",
            ondelete="SET NULL",
        ),
        nullable=True,
        index=True,
    )

    sala_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "salas.id",
            ondelete="SET NULL",
        ),
        nullable=True,
        index=True,
    )

    dia_semana = db.Column(
        db.Integer,
        nullable=False,
        index=True,
    )

    hora_inicio = db.Column(
        db.Time,
        nullable=False,
        index=True,
    )

    hora_fim = db.Column(
        db.Time,
        nullable=False,
        index=True,
    )

    estado = db.Column(
        db.String(20),
        nullable=False,
        default="ativo",
        index=True,
    )

    observacoes = db.Column(
        db.String(255),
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

    oferta_turma = db.relationship(
        "OfertaTurma",
        foreign_keys=[oferta_turma_id],
    )

    oferta_turma_disciplina = db.relationship(
        "OfertaTurmaDisciplina",
        foreign_keys=[oferta_turma_disciplina_id],
    )

    turma = db.relationship(
        "Turma",
        foreign_keys=[turma_id],
    )

    professor = db.relationship(
        "Funcionario",
        foreign_keys=[professor_id],
    )

    sala = db.relationship(
        "Sala",
        foreign_keys=[sala_id],
    )

    criado_por = db.relationship(
        "Utilizador",
        foreign_keys=[criado_por_id],
    )

    __table_args__ = (
        db.CheckConstraint(
            "dia_semana >= 1 AND dia_semana <= 7",
            name="ck_horario_aula_dia_semana",
        ),
        db.CheckConstraint(
            "hora_fim > hora_inicio",
            name="ck_horario_aula_horas",
        ),
    )

    @property
    def esta_ativo(self):
        return (
            self.estado == "ativo"
            and self.arquivado_em is None
        )

    @property
    def dia_nome(self):
        return {
            1: "Segunda-feira",
            2: "Terça-feira",
            3: "Quarta-feira",
            4: "Quinta-feira",
            5: "Sexta-feira",
            6: "Sábado",
            7: "Domingo",
        }.get(
            self.dia_semana,
            "—",
        )

    def __repr__(self):
        return (
            f"<HorarioAula "
            f"id={self.id} "
            f"turma_id={self.turma_id} "
            f"dia={self.dia_semana} "
            f"inicio={self.hora_inicio}>"
        )
