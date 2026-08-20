from datetime import datetime, timezone

from app.extensions import db


class MensagemGrupoItem(db.Model):
    __tablename__ = "mensagens_grupos_itens"

    id = db.Column(db.Integer, primary_key=True)

    grupo_id = db.Column(
        db.Integer,
        db.ForeignKey("mensagens_grupos.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    remetente_id = db.Column(
        db.Integer,
        db.ForeignKey("utilizadores.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    mensagem_pai_id = db.Column(
        db.Integer,
        db.ForeignKey("mensagens_grupos_itens.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    conteudo = db.Column(db.Text, nullable=False)

    criada_em = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        index=True,
    )

    editada_em = db.Column(db.DateTime, nullable=True)
    removida_em = db.Column(db.DateTime, nullable=True, index=True)

    grupo = db.relationship(
        "MensagemGrupo",
        backref=db.backref(
            "mensagens",
            lazy="selectin",
            cascade="all, delete-orphan",
        ),
    )

    remetente = db.relationship("Utilizador", foreign_keys=[remetente_id])

    mensagem_pai = db.relationship(
        "MensagemGrupoItem",
        remote_side=[id],
        foreign_keys=[mensagem_pai_id],
    )
