from datetime import datetime, timezone

from app.extensions import db


class ServicoEscola(db.Model):
    """
    Serviço disponibilizado por uma escola.

    Exemplos:
    - Matrícula
    - Confirmação
    - Propina
    - Transporte
    - Biblioteca
    - Certificado
    - Declaração
    - Uniforme
    - Alimentação
    """

    __tablename__ = "servicos_escola"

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

    codigo = db.Column(
        db.String(40),
        nullable=False,
    )

    nome = db.Column(
        db.String(150),
        nullable=False,
    )

    descricao = db.Column(
        db.Text,
        nullable=True,
    )

    categoria = db.Column(
        db.String(50),
        nullable=False,
        default="outro",
        index=True,
    )

    tipo_cobranca = db.Column(
        db.String(30),
        nullable=False,
        default="unica",
    )

    periodicidade = db.Column(
        db.String(30),
        nullable=False,
        default="nenhuma",
    )

    valor = db.Column(
        db.Numeric(
            14,
            2,
        ),
        nullable=False,
        default=0,
    )

    moeda = db.Column(
        db.String(10),
        nullable=False,
        default="AOA",
    )

    obrigatorio = db.Column(
        db.Boolean,
        nullable=False,
        default=False,
    )

    permite_desconto = db.Column(
        db.Boolean,
        nullable=False,
        default=True,
    )

    permite_isencao = db.Column(
        db.Boolean,
        nullable=False,
        default=True,
    )

    aplica_multa = db.Column(
        db.Boolean,
        nullable=False,
        default=False,
    )

    gera_divida = db.Column(
        db.Boolean,
        nullable=False,
        default=True,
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
        default=lambda: datetime.now(
            timezone.utc
        ),
    )

    atualizado_em = db.Column(
        db.DateTime,
        nullable=True,
        onupdate=lambda: datetime.now(
            timezone.utc
        ),
    )

    arquivado_em = db.Column(
        db.DateTime,
        nullable=True,
    )

    escola = db.relationship(
        "Escola",
        foreign_keys=[
            escola_id
        ],
    )

    criado_por = db.relationship(
        "Utilizador",
        foreign_keys=[
            criado_por_id
        ],
    )

    __table_args__ = (
        db.UniqueConstraint(
            "escola_id",
            "codigo",
            name=(
                "uq_servico_escola_codigo"
            ),
        ),
        db.UniqueConstraint(
            "escola_id",
            "nome",
            name=(
                "uq_servico_escola_nome"
            ),
        ),
    )

    @property
    def esta_ativo(self):
        return (
            self.estado
            == "ativo"
        )

    @property
    def e_recorrente(self):
        return (
            self.periodicidade
            not in {
                None,
                "",
                "nenhuma",
            }
        )

    def __repr__(self):

        return (
            f"<ServicoEscola "
            f"id={self.id} "
            f"escola_id={self.escola_id} "
            f"codigo='{self.codigo}' "
            f"nome='{self.nome}'>"
        )