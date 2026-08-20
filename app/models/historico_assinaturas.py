from datetime import datetime

from app.extensions import db


class HistoricoAssinatura(db.Model):
    __tablename__ = "historico_assinaturas"

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    assinatura_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "assinaturas_escolas.id",
            ondelete="CASCADE"
        ),
        nullable=False,
        index=True
    )

    escola_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "escolas.id",
            ondelete="RESTRICT"
        ),
        nullable=False,
        index=True
    )

    plano_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "planos.id",
            ondelete="RESTRICT"
        ),
        nullable=False,
        index=True
    )

    pagamento_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "pagamentos_plataforma.id",
            ondelete="SET NULL"
        ),
        nullable=True,
        index=True
    )

    utilizador_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "utilizadores.id",
            ondelete="SET NULL"
        ),
        nullable=True,
        index=True
    )

    acao = db.Column(
        db.String(50),
        nullable=False,
        index=True
    )

    estado_anterior = db.Column(
        db.String(30),
        nullable=True
    )

    estado_novo = db.Column(
        db.String(30),
        nullable=False
    )

    data_inicio_anterior = db.Column(
        db.DateTime,
        nullable=True
    )

    data_fim_anterior = db.Column(
        db.DateTime,
        nullable=True
    )

    data_inicio_nova = db.Column(
        db.DateTime,
        nullable=True
    )

    data_fim_nova = db.Column(
        db.DateTime,
        nullable=True
    )

    limite_alunos_anterior = db.Column(
        db.Integer,
        nullable=True
    )

    limite_alunos_novo = db.Column(
        db.Integer,
        nullable=True
    )

    observacoes = db.Column(
        db.Text,
        nullable=True
    )

    dados_adicionais = db.Column(
        db.JSON,
        nullable=True
    )

    criado_em = db.Column(
        db.DateTime,
        nullable=False,
        default=datetime.utcnow,
        index=True
    )

    assinatura = db.relationship(
        "AssinaturaEscola",
        backref=db.backref(
            "historico",
            lazy="dynamic",
            cascade="all, delete-orphan"
        )
    )

    escola = db.relationship(
        "Escola",
        backref=db.backref(
            "historico_assinaturas",
            lazy="dynamic"
        )
    )

    plano = db.relationship(
        "Plano",
        backref=db.backref(
            "historico_assinaturas",
            lazy="dynamic"
        )
    )

    pagamento = db.relationship(
        "PagamentoPlataforma",
        backref=db.backref(
            "historico_assinaturas",
            lazy="dynamic"
        )
    )

    utilizador = db.relationship(
        "Utilizador",
        backref=db.backref(
            "alteracoes_assinaturas",
            lazy="dynamic"
        )
    )

    def __repr__(self):
        return (
            f"<HistoricoAssinatura id={self.id} "
            f"acao='{self.acao}' "
            f"assinatura_id={self.assinatura_id}>"
        )