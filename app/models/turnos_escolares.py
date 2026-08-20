from datetime import datetime, timezone

from app.extensions import db


class TurnoEscolar(db.Model):
    """
    Janela horária oficial de um turno da escola.

    O código deve coincidir com o valor operacional usado
    atualmente em Turma.turno:
    - manha
    - tarde
    - noite
    - integral

    Isso permite introduzir validação horária sem quebrar
    as turmas históricas que ainda guardam o turno em String.
    """

    __tablename__ = "turnos_escolares"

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

    codigo = db.Column(
        db.String(30),
        nullable=False,
    )

    nome = db.Column(
        db.String(80),
        nullable=False,
    )

    hora_inicio = db.Column(
        db.Time,
        nullable=False,
    )

    hora_fim = db.Column(
        db.Time,
        nullable=False,
    )

    ordem = db.Column(
        db.Integer,
        nullable=False,
        default=0,
    )

    estado = db.Column(
        db.String(20),
        nullable=False,
        default="ativo",
        index=True,
    )

    observacoes = db.Column(
        db.Text,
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
        foreign_keys=[escola_id],
    )

    criado_por = db.relationship(
        "Utilizador",
        foreign_keys=[criado_por_id],
    )

    __table_args__ = (
        db.UniqueConstraint(
            "escola_id",
            "codigo",
            name="uq_turno_escolar_escola_codigo",
        ),
        db.UniqueConstraint(
            "escola_id",
            "nome",
            name="uq_turno_escolar_escola_nome",
        ),
        db.CheckConstraint(
            "hora_fim > hora_inicio",
            name="ck_turno_escolar_horas",
        ),
    )

    @property
    def esta_ativo(self):
        return (
            self.estado == "ativo"
            and self.arquivado_em is None
        )

    def __repr__(self):
        return (
            f"<TurnoEscolar "
            f"id={self.id} "
            f"codigo='{self.codigo}' "
            f"nome='{self.nome}'>"
        )
