from datetime import datetime

from app.extensions import db


perfil_permissoes = db.Table(
    "perfil_permissoes",

    db.Column(
        "perfil_id",
        db.Integer,
        db.ForeignKey(
            "perfis.id",
            ondelete="CASCADE"
        ),
        primary_key=True
    ),

    db.Column(
        "permissao_id",
        db.Integer,
        db.ForeignKey(
            "permissoes.id",
            ondelete="CASCADE"
        ),
        primary_key=True
    ),

    db.Column(
        "atribuido_em",
        db.DateTime,
        nullable=False,
        default=datetime.utcnow
    )
)


class Permissao(db.Model):
    __tablename__ = "permissoes"

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    codigo = db.Column(
        db.String(120),
        nullable=False,
        unique=True,
        index=True
    )

    nome = db.Column(
        db.String(150),
        nullable=False
    )

    modulo = db.Column(
        db.String(80),
        nullable=False,
        index=True
    )

    descricao = db.Column(
        db.String(255),
        nullable=True
    )

    estado = db.Column(
        db.Boolean,
        nullable=False,
        default=True,
        index=True
    )

    criado_em = db.Column(
        db.DateTime,
        nullable=False,
        default=datetime.utcnow
    )

    atualizado_em = db.Column(
        db.DateTime,
        nullable=True,
        default=datetime.utcnow,
        onupdate=datetime.utcnow
    )

    def __repr__(self):
        return (
            f"<Permissao codigo='{self.codigo}' "
            f"modulo='{self.modulo}'>"
        )