from datetime import datetime, timezone

from app.extensions import db


class MensagemReacao(db.Model):
    __tablename__ = "mensagens_reacoes"

    id = db.Column(db.Integer, primary_key=True)

    mensagem_id = db.Column(
        db.Integer,
        db.ForeignKey("mensagens.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    utilizador_id = db.Column(
        db.Integer,
        db.ForeignKey("utilizadores.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    emoji = db.Column(
        db.String(20),
        nullable=False,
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
            "reacoes",
            lazy="selectin",
            cascade="all, delete-orphan",
        ),
    )

    utilizador = db.relationship(
        "Utilizador",
        foreign_keys=[utilizador_id],
    )

    __table_args__ = (
        db.UniqueConstraint(
            "mensagem_id",
            "utilizador_id",
            "emoji",
            name="uq_mensagem_reacao_utilizador_emoji",
        ),
    )
