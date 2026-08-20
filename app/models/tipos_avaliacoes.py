from datetime import datetime, timezone

from app.extensions import db


class TipoAvaliacao(db.Model):
    """
    Tipo configurável de avaliação da escola.

    Exemplos:
    - MAC
    - Prova
    - Trabalho
    - Teste
    - Exame

    O peso é percentual e serve para composição futura
    das médias do período.
    """

    __tablename__ = "tipos_avaliacoes"

    id = db.Column(db.Integer, primary_key=True)

    escola_id = db.Column(
        db.Integer,
        db.ForeignKey("escolas.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    codigo = db.Column(
        db.String(40),
        nullable=False,
    )

    nome = db.Column(
        db.String(120),
        nullable=False,
    )

    peso_percentual = db.Column(
        db.Numeric(6, 2),
        nullable=False,
        default=100,
    )

    ordem = db.Column(
        db.Integer,
        nullable=False,
        default=0,
    )

    estado = db.Column(
        db.String(20),
        nullable=False,
        default="ativo",
        index=True,
    )

    observacoes = db.Column(
        db.Text,
        nullable=True,
    )

    criado_por_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "utilizadores.id",
            ondelete="SET NULL",
        ),
        nullable=True,
    )

    criado_em = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    atualizado_em = db.Column(
        db.DateTime,
        nullable=True,
        onupdate=lambda: datetime.now(timezone.utc),
    )

    arquivado_em = db.Column(
        db.DateTime,
        nullable=True,
    )

    escola = db.relationship(
        "Escola",
        foreign_keys=[escola_id],
    )

    criado_por = db.relationship(
        "Utilizador",
        foreign_keys=[criado_por_id],
    )

    __table_args__ = (
        db.UniqueConstraint(
            "escola_id",
            "codigo",
            name="uq_tipo_avaliacao_escola_codigo",
        ),
        db.UniqueConstraint(
            "escola_id",
            "nome",
            name="uq_tipo_avaliacao_escola_nome",
        ),
        db.CheckConstraint(
            "peso_percentual > 0 AND peso_percentual <= 100",
            name="ck_tipo_avaliacao_peso",
        ),
    )

    @property
    def esta_ativo(self):
        return (
            self.estado == "ativo"
            and self.arquivado_em is None
        )
