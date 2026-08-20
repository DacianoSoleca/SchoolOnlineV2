from datetime import datetime, timezone

from app.extensions import db


class MensagemAnexo(db.Model):
    __tablename__ = "mensagens_anexos"

    id = db.Column(db.Integer, primary_key=True)

    mensagem_id = db.Column(
        db.Integer,
        db.ForeignKey("mensagens.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    nome_original = db.Column(db.String(255), nullable=False)
    nome_guardado = db.Column(
        db.String(255),
        nullable=False,
        unique=True,
    )
    caminho = db.Column(db.String(500), nullable=False)
    mime_type = db.Column(db.String(120), nullable=True)
    tamanho_bytes = db.Column(
        db.BigInteger,
        nullable=False,
        default=0,
    )
    tipo = db.Column(
        db.String(30),
        nullable=False,
        default="arquivo",
        index=True,
    )
    criado_em = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        index=True,
    )

    mensagem = db.relationship(
        "Mensagem",
        backref=db.backref(
            "anexos",
            lazy="selectin",
            cascade="all, delete-orphan",
        ),
    )
