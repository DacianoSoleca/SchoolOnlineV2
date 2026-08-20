from datetime import datetime, timezone

from app.extensions import db


class Mensagem(db.Model):
    """
    Mensagem interna do Gestão Escolar V2.

    Uma conversa é identificada por conversa_id.
    A primeira mensagem de uma conversa aponta conversa_id
    para o seu próprio id após o primeiro flush.

    Arquivamento é individual:
    arquivada_remetente não remove a mensagem do destinatário;
    arquivada_destinatario não remove a mensagem do remetente.
    """

    __tablename__ = "mensagens"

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

    conversa_id = db.Column(
        db.Integer,
        nullable=True,
        index=True,
    )

    mensagem_pai_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "mensagens.id",
            ondelete="SET NULL",
        ),
        nullable=True,
        index=True,
    )

    remetente_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "utilizadores.id",
            ondelete="CASCADE",
        ),
        nullable=False,
        index=True,
    )

    destinatario_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "utilizadores.id",
            ondelete="CASCADE",
        ),
        nullable=False,
        index=True,
    )

    assunto = db.Column(
        db.String(180),
        nullable=False,
    )

    conteudo = db.Column(
        db.Text,
        nullable=False,
    )

    lida_em = db.Column(
        db.DateTime,
        nullable=True,
        index=True,
    )

    arquivada_remetente = db.Column(
        db.Boolean,
        nullable=False,
        default=False,
        index=True,
    )

    arquivada_destinatario = db.Column(
        db.Boolean,
        nullable=False,
        default=False,
        index=True,
    )

    criada_em = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(
            timezone.utc
        ),
        index=True,
    )

    atualizada_em = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(
            timezone.utc
        ),
        onupdate=lambda: datetime.now(
            timezone.utc
        ),
    )

    escola = db.relationship(
        "Escola",
        foreign_keys=[escola_id],
    )

    remetente = db.relationship(
        "Utilizador",
        foreign_keys=[remetente_id],
    )

    destinatario = db.relationship(
        "Utilizador",
        foreign_keys=[destinatario_id],
    )

    mensagem_pai = db.relationship(
        "Mensagem",
        remote_side=[id],
        foreign_keys=[mensagem_pai_id],
    )

    def __repr__(self):
        return (
            f"<Mensagem id={self.id} "
            f"conversa_id={self.conversa_id} "
            f"remetente_id={self.remetente_id} "
            f"destinatario_id={self.destinatario_id}>"
        )
