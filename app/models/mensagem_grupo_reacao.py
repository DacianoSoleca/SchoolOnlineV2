from datetime import datetime, timezone

from app.extensions import db


class MensagemGrupoReacao(db.Model):
    __tablename__ = "mensagens_grupos_reacoes"

    id = db.Column(db.Integer, primary_key=True)

    mensagem_grupo_id = db.Column(
        db.Integer,
        db.ForeignKey("mensagens_grupos_itens.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    utilizador_id = db.Column(
        db.Integer,
        db.ForeignKey("utilizadores.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    emoji = db.Column(db.String(20), nullable=False)

    criado_em = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    mensagem = db.relationship(
        "MensagemGrupoItem",
        backref=db.backref(
            "reacoes",
            lazy="selectin",
            cascade="all, delete-orphan",
        ),
    )

    utilizador = db.relationship("Utilizador", foreign_keys=[utilizador_id])

    __table_args__ = (
        db.UniqueConstraint(
            "mensagem_grupo_id",
            "utilizador_id",
            "emoji",
            name="uq_grupo_reacao_utilizador_emoji",
        ),
    )
