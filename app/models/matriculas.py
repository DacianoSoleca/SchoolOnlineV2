from datetime import datetime, timezone

from app.extensions import db


class Matricula(db.Model):
    """
    Matrícula académica do aluno num determinado ano letivo.

    Liga:
    - aluno;
    - escola;
    - ano letivo;
    - classe;
    - turma.

    O histórico académico é preservado por matrícula.
    Um aluno pode ter várias matrículas ao longo dos anos.
    """

    __tablename__ = "matriculas"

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

    aluno_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "alunos.id",
            ondelete="CASCADE",
        ),
        nullable=False,
        index=True,
    )

    ano_letivo_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "anos_letivos.id",
            ondelete="RESTRICT",
        ),
        nullable=False,
        index=True,
    )

    classe_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "classes.id",
            ondelete="RESTRICT",
        ),
        nullable=False,
        index=True,
    )

    turma_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "turmas.id",
            ondelete="SET NULL",
        ),
        nullable=True,
        index=True,
    )

    codigo = db.Column(
        db.String(40),
        nullable=False,
    )

    numero_matricula = db.Column(
        db.String(50),
        nullable=False,
    )

    data_matricula = db.Column(
        db.Date,
        nullable=False,
    )

    data_inicio = db.Column(
        db.Date,
        nullable=True,
    )

    data_fim = db.Column(
        db.Date,
        nullable=True,
    )

    tipo = db.Column(
        db.String(30),
        nullable=False,
        default="matricula",
        index=True,
    )

    origem = db.Column(
        db.String(40),
        nullable=True,
    )

    estado = db.Column(
        db.String(30),
        nullable=False,
        default="ativa",
        index=True,
    )

    situacao_academica = db.Column(
        db.String(40),
        nullable=True,
        index=True,
    )

    observacoes = db.Column(
        db.Text,
        nullable=True,
    )

    motivo_cancelamento = db.Column(
        db.Text,
        nullable=True,
    )

    cancelada_em = db.Column(
        db.DateTime,
        nullable=True,
    )

    concluida_em = db.Column(
        db.DateTime,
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
        foreign_keys=[
            escola_id
        ],
    )

    aluno = db.relationship(
        "Aluno",
        foreign_keys=[
            aluno_id
        ],
        back_populates="matriculas",
    )

    ano_letivo = db.relationship(
        "AnoLetivo",
        foreign_keys=[
            ano_letivo_id
        ],
    )

    classe = db.relationship(
        "Classe",
        foreign_keys=[
            classe_id
        ],
    )

    turma = db.relationship(
        "Turma",
        foreign_keys=[
            turma_id
        ],
    )

    criado_por = db.relationship(
        "Utilizador",
        foreign_keys=[
            criado_por_id
        ],
    )

    __table_args__ = (
        db.UniqueConstraint(
            "escola_id",
            "numero_matricula",
            name=(
                "uq_matricula_escola_numero"
            ),
        ),

        db.UniqueConstraint(
            "aluno_id",
            "ano_letivo_id",
            name=(
                "uq_matricula_aluno_ano"
            ),
        ),
    )

    @property
    def esta_ativa(self):
        return (
            self.estado
            == "ativa"
        )

    @property
    def esta_cancelada(self):
        return (
            self.estado
            == "cancelada"
        )

    @property
    def esta_concluida(self):
        return (
            self.estado
            == "concluida"
        )

    def __repr__(self):
        return (
            f"<Matricula "
            f"id={self.id} "
            f"aluno_id={self.aluno_id} "
            f"ano_letivo_id={self.ano_letivo_id} "
            f"classe_id={self.classe_id} "
            f"turma_id={self.turma_id} "
            f"numero='{self.numero_matricula}'>"
        )