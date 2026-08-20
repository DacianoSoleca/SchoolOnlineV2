from datetime import datetime, timezone

from app.extensions import db


class AnoLetivo(db.Model):

    __tablename__ = "anos_letivos"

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
        db.String(100),
        nullable=False,
    )

    data_inicio = db.Column(
        db.Date,
        nullable=False,
    )

    data_fim = db.Column(
        db.Date,
        nullable=False,
    )

    estado = db.Column(
        db.String(20),
        nullable=False,
        default="planeado",
        index=True,
    )

    atual = db.Column(
        db.Boolean,
        nullable=False,
        default=False,
        index=True,
    )

    permite_matriculas = db.Column(
        db.Boolean,
        nullable=False,
        default=True,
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

    periodos = db.relationship(
        "PeriodoLetivo",
        back_populates="ano_letivo",
        cascade="all, delete-orphan",
        order_by="PeriodoLetivo.ordem",
    )

    __table_args__ = (
        db.UniqueConstraint(
            "escola_id",
            "codigo",
            name="uq_ano_letivo_escola_codigo",
        ),
        db.UniqueConstraint(
            "escola_id",
            "nome",
            name="uq_ano_letivo_escola_nome",
        ),
    )

    @property
    def esta_ativo(self):
        return self.estado == "ativo"

    @property
    def esta_encerrado(self):
        return self.estado == "encerrado"

    def __repr__(self):

        return (
            f"<AnoLetivo id={self.id} "
            f"escola_id={self.escola_id} "
            f"codigo='{self.codigo}' "
            f"estado='{self.estado}'>"
        )