from datetime import datetime, timezone

from app.extensions import db


class MensagemGrupoLeitura(db.Model):
    __tablename__ = "mensagens_grupos_leituras"

    id = db.Column(db.Integer, primary_key=True)

    grupo_id = db.Column(
        db.Integer,
        db.ForeignKey("mensagens_grupos.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    utilizador_id = db.Column(
        db.Integer,
        db.ForeignKey("utilizadores.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    ultima_mensagem_id = db.Column(
        db.Integer,
        db.ForeignKey("mensagens_grupos_itens.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    lido_em = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    __table_args__ = (
        db.UniqueConstraint(
            "grupo_id",
            "utilizador_id",
            name="uq_grupo_leitura_utilizador",
        ),
    )
