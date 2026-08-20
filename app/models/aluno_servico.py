from datetime import datetime, timezone

from app.extensions import db


class AlunoServico(db.Model):
    """Serviço escolar escolhido para um aluno.

    Esta associação representa a configuração do aluno. Não cria dívida.
    A cobrança continua a ser responsabilidade do MotorFinanceiroEscolar,
    normalmente no momento da matrícula.
    """

    __tablename__ = "aluno_servicos"

    id = db.Column(db.Integer, primary_key=True)
    escola_id = db.Column(
        db.Integer,
        db.ForeignKey("escolas.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    aluno_id = db.Column(
        db.Integer,
        db.ForeignKey("alunos.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    servico_id = db.Column(
        db.Integer,
        db.ForeignKey("servicos_escola.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    estado = db.Column(db.String(20), nullable=False, default="ativo", index=True)
    origem = db.Column(db.String(30), nullable=False, default="cadastro_aluno")
    obrigatorio_no_momento = db.Column(db.Boolean, nullable=False, default=False)
    valor_referencia = db.Column(db.Numeric(14, 2), nullable=False, default=0)
    criado_por_id = db.Column(
        db.Integer,
        db.ForeignKey("utilizadores.id", ondelete="SET NULL"),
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
    cancelado_em = db.Column(db.DateTime, nullable=True)

    aluno = db.relationship("Aluno", back_populates="servicos_associados")
    servico = db.relationship("ServicoEscola")
    criado_por = db.relationship("Utilizador", foreign_keys=[criado_por_id])

    __table_args__ = (
        db.UniqueConstraint(
            "aluno_id",
            "servico_id",
            name="uq_aluno_servico",
        ),
    )

    @property
    def esta_ativo(self):
        return self.estado == "ativo"
