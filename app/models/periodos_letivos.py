from datetime import datetime, timezone

from app.extensions import db


class PeriodoLetivo(db.Model):

    __tablename__ = "periodos_letivos"

    id = db.Column(
        db.Integer,
        primary_key=True,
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

    codigo = db.Column(
        db.String(30),
        nullable=False,
    )

    nome = db.Column(
        db.String(100),
        nullable=False,
    )

    tipo = db.Column(
        db.String(30),
        nullable=False,
        default="trimestre",
    )

    ordem = db.Column(
        db.Integer,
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

    permite_lancamento_notas = db.Column(
        db.Boolean,
        nullable=False,
        default=False,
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

    ano_letivo = db.relationship(
        "AnoLetivo",
        back_populates="periodos",
    )

    __table_args__ = (
        db.UniqueConstraint(
            "ano_letivo_id",
            "codigo",
            name="uq_periodo_ano_codigo",
        ),
        db.UniqueConstraint(
            "ano_letivo_id",
            "ordem",
            name="uq_periodo_ano_ordem",
        ),
    )

    def __repr__(self):

        return (
            f"<PeriodoLetivo id={self.id} "
            f"ano_letivo_id={self.ano_letivo_id} "
            f"codigo='{self.codigo}'>"
        )