from datetime import datetime, timezone

from app.extensions import db


class Provincia(db.Model):

    __tablename__ = "provincias"

    id = db.Column(
        db.Integer,
        primary_key=True,
    )

    codigo = db.Column(
        db.String(20),
        nullable=False,
        unique=True,
        index=True,
    )

    nome = db.Column(
        db.String(100),
        nullable=False,
        unique=True,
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

    municipios = db.relationship(
        "Municipio",
        back_populates="provincia",
        cascade="all, delete-orphan",
        lazy="selectin",
    )

    @property
    def esta_ativa(self):
        return self.estado == "ativo"

    def __repr__(self):
        return (
            f"<Provincia id={self.id} "
            f"codigo='{self.codigo}' "
            f"nome='{self.nome}'>"
        )