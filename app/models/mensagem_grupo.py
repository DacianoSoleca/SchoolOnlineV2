from datetime import datetime, timezone

from app.extensions import db


class MensagemGrupo(db.Model):
    __tablename__ = "mensagens_grupos"

    id = db.Column(db.Integer, primary_key=True)

    escola_id = db.Column(
        db.Integer,
        db.ForeignKey("escolas.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    nome = db.Column(db.String(180), nullable=False)
    descricao = db.Column(db.String(500), nullable=True)

    imagem_nome_original = db.Column(
        db.String(255),
        nullable=True,
    )

    imagem_nome_guardado = db.Column(
        db.String(255),
        nullable=True,
        unique=True,
    )

    imagem_caminho = db.Column(
        db.String(500),
        nullable=True,
    )

    imagem_mime_type = db.Column(
        db.String(120),
        nullable=True,
    )

    tipo = db.Column(
        db.String(30),
        nullable=False,
        default="manual",
        index=True,
    )

    # Vínculos automáticos opcionais.
    turma_id = db.Column(
        db.Integer,
        db.ForeignKey("turmas.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    ano_letivo_id = db.Column(
        db.Integer,
        db.ForeignKey("anos_letivos.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    oferta_turma_disciplina_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "ofertas_turmas_disciplinas.id",
            ondelete="SET NULL",
        ),
        nullable=True,
        index=True,
    )

    criado_por_id = db.Column(
        db.Integer,
        db.ForeignKey("utilizadores.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    estado = db.Column(
        db.String(20),
        nullable=False,
        default="ativo",
        index=True,
    )

    criado_em = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        index=True,
    )

    atualizado_em = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    escola = db.relationship("Escola", foreign_keys=[escola_id])
    turma = db.relationship("Turma", foreign_keys=[turma_id])
    ano_letivo = db.relationship("AnoLetivo", foreign_keys=[ano_letivo_id])
    criado_por = db.relationship("Utilizador", foreign_keys=[criado_por_id])

    __table_args__ = (
        db.UniqueConstraint(
            "escola_id",
            "tipo",
            "turma_id",
            "ano_letivo_id",
            name="uq_grupo_tipo_turma_ano",
        ),
    )
