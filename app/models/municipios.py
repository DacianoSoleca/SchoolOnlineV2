from datetime import datetime, timezone

from app.extensions import db


class Municipio(db.Model):

    __tablename__ = "municipios"

    id = db.Column(
        db.Integer,
        primary_key=True,
    )

    provincia_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "provincias.id",
            ondelete="CASCADE",
        ),
        nullable=False,
        index=True,
    )

    codigo = db.Column(
        db.String(30),
        nullable=False,
        unique=True,
        index=True,
    )

    nome = db.Column(
        db.String(120),
        nullable=False,
        index=True,
    )

    estado = db.Column(
        db.String(20),
        nullable=False,
        default="ativo",
        index=True,
    )

    ordem = db.Column(
        db.Integer,
        nullable=False,
        default=0,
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

    provincia = db.relationship(
        "Provincia",
        back_populates="municipios",
    )

    __table_args__ = (
        db.UniqueConstraint(
            "provincia_id",
            "nome",
            name="uq_municipio_provincia_nome",
        ),
    )

    @property
    def esta_ativo(self):
        return self.estado == "ativo"

    def __repr__(self):
        return (
            f"<Municipio id={self.id} "
            f"provincia_id={self.provincia_id} "
            f"nome='{self.nome}'>"
        )