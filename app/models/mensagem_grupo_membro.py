from datetime import datetime, timezone

from app.extensions import db


class MensagemGrupoMembro(db.Model):
    __tablename__ = "mensagens_grupos_membros"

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

    papel = db.Column(
        db.String(30),
        nullable=False,
        default="membro",
        index=True,
    )

    pode_publicar = db.Column(
        db.Boolean,
        nullable=False,
        default=True,
    )

    estado = db.Column(
        db.String(20),
        nullable=False,
        default="ativo",
        index=True,
    )

    entrou_em = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    saiu_em = db.Column(db.DateTime, nullable=True)

    grupo = db.relationship(
        "MensagemGrupo",
        backref=db.backref(
            "membros",
            lazy="selectin",
            cascade="all, delete-orphan",
        ),
    )

    utilizador = db.relationship("Utilizador", foreign_keys=[utilizador_id])

    __table_args__ = (
        db.UniqueConstraint(
            "grupo_id",
            "utilizador_id",
            name="uq_grupo_membro",
        ),
    )
