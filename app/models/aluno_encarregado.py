from datetime import datetime, timezone

from app.extensions import db


class AlunoEncarregado(db.Model):
    """
    Associação entre aluno e encarregado de educação.

    Permite:
    - vários encarregados por aluno;
    - um encarregado associado a vários alunos;
    - definir encarregado principal;
    - definir responsável financeiro;
    - controlar autorização para recolher o aluno;
    - controlar receção de notificações.
    """

    __tablename__ = "alunos_encarregados"

    id = db.Column(
        db.Integer,
        primary_key=True,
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

    encarregado_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "encarregados_educacao.id",
            ondelete="CASCADE",
        ),
        nullable=False,
        index=True,
    )

    parentesco = db.Column(
        db.String(50),
        nullable=False,
        default="outro",
    )

    e_principal = db.Column(
        db.Boolean,
        nullable=False,
        default=False,
        index=True,
    )

    responsavel_financeiro = db.Column(
        db.Boolean,
        nullable=False,
        default=False,
        index=True,
    )

    autorizado_recolher = db.Column(
        db.Boolean,
        nullable=False,
        default=False,
    )

    recebe_notificacoes = db.Column(
        db.Boolean,
        nullable=False,
        default=True,
    )

    estado = db.Column(
        db.String(20),
        nullable=False,
        default="ativo",
        index=True,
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

    aluno = db.relationship(
        "Aluno",
        back_populates="encarregados_associados",
        foreign_keys=[
            aluno_id
        ],
    )

    encarregado = db.relationship(
        "EncarregadoEducacao",
        back_populates="alunos_associados",
        foreign_keys=[
            encarregado_id
        ],
    )

    __table_args__ = (
        db.UniqueConstraint(
            "aluno_id",
            "encarregado_id",
            name="uq_aluno_encarregado",
        ),
    )

    @property
    def esta_ativo(self):
        return (
            self.estado
            == "ativo"
        )

    def __repr__(self):
        return (
            f"<AlunoEncarregado "
            f"id={self.id} "
            f"aluno_id={self.aluno_id} "
            f"encarregado_id={self.encarregado_id} "
            f"principal={self.e_principal}>"
        )