from datetime import datetime

from app.extensions import db


class HistoricoLicenca(db.Model):
    __tablename__ = "historico_licencas"

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    licenca_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "licencas_escolas.id",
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
        db.String(60),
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

    motivo = db.Column(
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

    criado_em = db.Column(
        db.DateTime,
        nullable=False,
        default=datetime.utcnow,
        index=True
    )

    licenca = db.relationship(
        "LicencaEscola",
        backref=db.backref(
            "historico",
            lazy="dynamic",
            cascade="all, delete-orphan"
        )
    )

    escola = db.relationship(
        "Escola",
        backref=db.backref(
            "historico_licencas",
            lazy="dynamic"
        )
    )

    utilizador = db.relationship(
        "Utilizador",
        backref=db.backref(
            "alteracoes_licencas",
            lazy="dynamic"
        )
    )

    def __repr__(self):
        return (
            f"<HistoricoLicenca id={self.id} "
            f"acao='{self.acao}' "
            f"estado_novo='{self.estado_novo}'>"
        )