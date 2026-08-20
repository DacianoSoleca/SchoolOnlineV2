from datetime import datetime

from app.extensions import db


class Auditoria(db.Model):
    __tablename__ = "auditorias"

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    # Será NULL em ações globais da plataforma que ainda
    # não estejam associadas a uma escola específica.
    escola_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "escolas.id",
            ondelete="SET NULL"
        ),
        nullable=True,
        index=True
    )

    # Pode ficar NULL quando o utilizador for eliminado,
    # preservando o histórico da ação.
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
        db.String(100),
        nullable=False,
        index=True
    )

    modulo = db.Column(
        db.String(100),
        nullable=False,
        index=True
    )

    entidade = db.Column(
        db.String(100),
        nullable=True,
        index=True
    )

    entidade_id = db.Column(
        db.Integer,
        nullable=True,
        index=True
    )

    descricao = db.Column(
        db.String(500),
        nullable=True
    )

    dados_anteriores = db.Column(
        db.JSON,
        nullable=True
    )

    dados_novos = db.Column(
        db.JSON,
        nullable=True
    )

    endereco_ip = db.Column(
        db.String(45),
        nullable=True
    )

    user_agent = db.Column(
        db.String(500),
        nullable=True
    )

    metodo_http = db.Column(
        db.String(10),
        nullable=True
    )

    rota = db.Column(
        db.String(255),
        nullable=True
    )

    sucesso = db.Column(
        db.Boolean,
        nullable=False,
        default=True,
        index=True
    )

    mensagem_erro = db.Column(
        db.Text,
        nullable=True
    )

    criado_em = db.Column(
        db.DateTime,
        nullable=False,
        default=datetime.utcnow,
        index=True
    )

    escola = db.relationship(
        "Escola",
        backref=db.backref(
            "registos_auditoria",
            lazy="dynamic"
        )
    )

    utilizador = db.relationship(
        "Utilizador",
        backref=db.backref(
            "registos_auditoria",
            lazy="dynamic"
        )
    )

    def __repr__(self):
        return (
            f"<Auditoria id={self.id} "
            f"acao='{self.acao}' "
            f"modulo='{self.modulo}' "
            f"sucesso={self.sucesso}>"
        )