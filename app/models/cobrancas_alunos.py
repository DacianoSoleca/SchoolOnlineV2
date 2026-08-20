from datetime import datetime, timezone

from app.extensions import db


class CobrancaAluno(db.Model):
    """
    Obrigação financeira atribuída a um aluno.

    Pode nascer de:
    - matrícula;
    - propina;
    - transporte;
    - alimentação;
    - uniforme;
    - certificado;
    - outro serviço escolar.

    Os dados financeiros do serviço são congelados
    nesta tabela no momento da criação da cobrança.

    Alterações futuras em ServicoEscola não alteram
    cobranças já emitidas.
    """

    __tablename__ = "cobrancas_alunos"

    # =========================================================
    # IDENTIFICAÇÃO
    # =========================================================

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

    aluno_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "alunos.id",
            ondelete="RESTRICT",
        ),
        nullable=False,
        index=True,
    )

    matricula_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "matriculas.id",
            ondelete="SET NULL",
        ),
        nullable=True,
        index=True,
    )

    servico_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "servicos_escola.id",
            ondelete="SET NULL",
        ),
        nullable=True,
        index=True,
    )

    codigo = db.Column(
        db.String(50),
        nullable=False,
    )

    referencia = db.Column(
        db.String(80),
        nullable=False,
        index=True,
    )

    # =========================================================
    # SNAPSHOT DO SERVIÇO
    # =========================================================

    servico_codigo = db.Column(
        db.String(40),
        nullable=False,
    )

    servico_nome = db.Column(
        db.String(150),
        nullable=False,
    )

    servico_categoria = db.Column(
        db.String(50),
        nullable=False,
    )

    tipo_cobranca = db.Column(
        db.String(30),
        nullable=False,
    )

    periodicidade = db.Column(
        db.String(30),
        nullable=False,
        default="nenhuma",
    )

    # =========================================================
    # REGRAS FINANCEIRAS CONGELADAS
    # =========================================================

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

    obrigatorio = db.Column(
        db.Boolean,
        nullable=False,
        default=False,
    )

    # =========================================================
    # VALORES
    # =========================================================

    valor_unitario = db.Column(
        db.Numeric(
            14,
            2,
        ),
        nullable=False,
        default=0,
    )

    valor_base = db.Column(
        db.Numeric(
            14,
            2,
        ),
        nullable=False,
        default=0,
    )

    valor_desconto = db.Column(
        db.Numeric(
            14,
            2,
        ),
        nullable=False,
        default=0,
    )

    valor_multa = db.Column(
        db.Numeric(
            14,
            2,
        ),
        nullable=False,
        default=0,
    )

    valor_acrescimo = db.Column(
        db.Numeric(
            14,
            2,
        ),
        nullable=False,
        default=0,
    )

    valor_total = db.Column(
        db.Numeric(
            14,
            2,
        ),
        nullable=False,
        default=0,
    )

    valor_pago = db.Column(
        db.Numeric(
            14,
            2,
        ),
        nullable=False,
        default=0,
    )

    saldo = db.Column(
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

    # =========================================================
    # PERÍODO / EMISSÃO
    # =========================================================

    data_emissao = db.Column(
        db.Date,
        nullable=False,
    )

    primeiro_vencimento = db.Column(
        db.Date,
        nullable=True,
    )

    periodo_inicio = db.Column(
        db.Date,
        nullable=True,
    )

    periodo_fim = db.Column(
        db.Date,
        nullable=True,
    )

    quantidade_parcelas = db.Column(
        db.Integer,
        nullable=False,
        default=1,
    )

    # =========================================================
    # ORIGEM
    # =========================================================

    origem = db.Column(
        db.String(40),
        nullable=False,
        default="manual",
        index=True,
    )

    origem_referencia = db.Column(
        db.String(100),
        nullable=True,
        index=True,
    )

    # =========================================================
    # ESTADO
    # =========================================================

    estado = db.Column(
        db.String(30),
        nullable=False,
        default="pendente",
        index=True,
    )

    motivo_cancelamento = db.Column(
        db.Text,
        nullable=True,
    )

    cancelada_em = db.Column(
        db.DateTime,
        nullable=True,
    )

    # =========================================================
    # OBSERVAÇÕES
    # =========================================================

    observacoes = db.Column(
        db.Text,
        nullable=True,
    )

    # =========================================================
    # AUDITORIA
    # =========================================================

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

    # =========================================================
    # RELAÇÕES
    # =========================================================

    escola = db.relationship(
        "Escola",
        foreign_keys=[
            escola_id
        ],
    )

    aluno = db.relationship(
        "Aluno",
        foreign_keys=[
            aluno_id
        ],
        back_populates="cobrancas",
    )

    matricula = db.relationship(
        "Matricula",
        foreign_keys=[
            matricula_id
        ],
    )

    servico = db.relationship(
        "ServicoEscola",
        foreign_keys=[
            servico_id
        ],
    )

    criado_por = db.relationship(
        "Utilizador",
        foreign_keys=[
            criado_por_id
        ],
    )

    parcelas = db.relationship(
        "ParcelaCobranca",
        back_populates="cobranca",
        cascade="all, delete-orphan",
        order_by="ParcelaCobranca.numero.asc()",
    )

    # =========================================================
    # RESTRIÇÕES
    # =========================================================

    __table_args__ = (
        db.UniqueConstraint(
            "escola_id",
            "codigo",
            name="uq_cobranca_escola_codigo",
        ),
        db.UniqueConstraint(
            "escola_id",
            "referencia",
            name="uq_cobranca_escola_referencia",
        ),
    )

    # =========================================================
    # PROPRIEDADES
    # =========================================================

    @property
    def esta_pendente(self):
        return self.estado == "pendente"

    @property
    def esta_parcial(self):
        return self.estado == "parcial"

    @property
    def esta_paga(self):
        return self.estado == "paga"

    @property
    def esta_cancelada(self):
        return self.estado == "cancelada"

    @property
    def esta_isenta(self):
        return self.estado == "isenta"

    def __repr__(self):
        return (
            f"<CobrancaAluno "
            f"id={self.id} "
            f"aluno_id={self.aluno_id} "
            f"referencia='{self.referencia}' "
            f"estado='{self.estado}'>"
        )