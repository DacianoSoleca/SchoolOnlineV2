from datetime import datetime

from app.extensions import db


class AdesaoPlataforma(db.Model):
    __tablename__ = "adesoes_plataforma"

    __table_args__ = (
        db.UniqueConstraint(
            "codigo_proposto",
            name="uq_adesoes_codigo_proposto"
        ),
    )

    id = db.Column(
        db.Integer,
        primary_key=True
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

    criado_por_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "utilizadores.id",
            ondelete="RESTRICT"
        ),
        nullable=False,
        index=True
    )

    escola_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "escolas.id",
            ondelete="SET NULL"
        ),
        nullable=True,
        unique=True,
        index=True
    )

    nome_escola = db.Column(
        db.String(150),
        nullable=False
    )

    nome_curto = db.Column(
        db.String(60),
        nullable=True
    )

    codigo_proposto = db.Column(
        db.String(30),
        nullable=False,
        index=True
    )

    nif = db.Column(
        db.String(30),
        nullable=True,
        index=True
    )

    email_escola = db.Column(
        db.String(150),
        nullable=True
    )

    telefone_escola = db.Column(
        db.String(30),
        nullable=True
    )

    telefone_alternativo = db.Column(
        db.String(30),
        nullable=True
    )

    endereco = db.Column(
        db.String(255),
        nullable=True
    )

    municipio = db.Column(
        db.String(100),
        nullable=True
    )

    provincia = db.Column(
        db.String(100),
        nullable=True
    )

    pais = db.Column(
        db.String(100),
        nullable=False,
        default="Angola"
    )

    diretor_nome = db.Column(
        db.String(100),
        nullable=False
    )

    diretor_apelido = db.Column(
        db.String(100),
        nullable=True
    )

    diretor_username = db.Column(
        db.String(80),
        nullable=False,
        index=True
    )

    diretor_email = db.Column(
        db.String(150),
        nullable=True,
        index=True
    )

    diretor_telefone = db.Column(
        db.String(30),
        nullable=True
    )

    diretor_password_hash = db.Column(
        db.String(255),
        nullable=False
    )

    valor_contratado = db.Column(
        db.Numeric(
            precision=14,
            scale=2
        ),
        nullable=False
    )

    moeda = db.Column(
        db.String(10),
        nullable=False,
        default="AOA"
    )

    limite_alunos_contratado = db.Column(
        db.Integer,
        nullable=False
    )

    duracao_dias_contratada = db.Column(
        db.Integer,
        nullable=False
    )

    estado = db.Column(
        db.String(30),
        nullable=False,
        default="rascunho",
        index=True
    )

    observacoes = db.Column(
        db.Text,
        nullable=True
    )

    pagamento_confirmado_em = db.Column(
        db.DateTime,
        nullable=True
    )

    ativado_em = db.Column(
        db.DateTime,
        nullable=True
    )

    cancelado_em = db.Column(
        db.DateTime,
        nullable=True
    )

    criado_em = db.Column(
        db.DateTime,
        nullable=False,
        default=datetime.utcnow,
        index=True
    )

    atualizado_em = db.Column(
        db.DateTime,
        nullable=True,
        default=datetime.utcnow,
        onupdate=datetime.utcnow
    )

    plano = db.relationship(
        "Plano",
        backref=db.backref(
            "adesoes",
            lazy="dynamic"
        )
    )

    criado_por = db.relationship(
        "Utilizador",
        foreign_keys=[criado_por_id],
        backref=db.backref(
            "adesoes_criadas",
            lazy="dynamic"
        )
    )

    escola = db.relationship(
        "Escola",
        backref=db.backref(
            "adesao_plataforma",
            uselist=False
        )
    )

    @property
    def pode_receber_pagamento(self):
        return self.estado in {
            "rascunho",
            "aguardando_pagamento"
        }

    @property
    def pode_ser_ativada(self):
        return (
            self.estado == "pago"
            and self.escola_id is None
        )

    def __repr__(self):
        return (
            f"<AdesaoPlataforma id={self.id} "
            f"codigo='{self.codigo_proposto}' "
            f"estado='{self.estado}'>"
        )