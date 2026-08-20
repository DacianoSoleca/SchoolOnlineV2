from datetime import datetime, timezone

from app.extensions import db


class NotificacaoFinanceira(db.Model):
    __tablename__ = "notificacoes_financeiras"

    id = db.Column(db.Integer, primary_key=True)
    escola_id = db.Column(db.Integer, db.ForeignKey("escolas.id", ondelete="CASCADE"), nullable=False, index=True)
    aluno_id = db.Column(db.Integer, db.ForeignKey("alunos.id", ondelete="CASCADE"), nullable=False, index=True)
    cobranca_id = db.Column(db.Integer, db.ForeignKey("cobrancas_alunos.id", ondelete="CASCADE"), nullable=True, index=True)
    parcela_id = db.Column(db.Integer, db.ForeignKey("parcelas_cobrancas.id", ondelete="CASCADE"), nullable=True, index=True)
    competencia = db.Column(db.String(20), nullable=True, index=True)
    tipo = db.Column(db.String(40), nullable=False, default="propina_em_atraso", index=True)
    destinatario_tipo = db.Column(db.String(30), nullable=False, default="nucleo_familiar", index=True)
    destinatario_nome = db.Column(db.String(180), nullable=True)
    canal = db.Column(db.String(30), nullable=False, default="sistema", index=True)
    contacto = db.Column(db.String(180), nullable=True)
    assunto = db.Column(db.String(180), nullable=False)
    mensagem = db.Column(db.Text, nullable=False)
    estado = db.Column(db.String(20), nullable=False, default="pendente", index=True)
    lida = db.Column(db.Boolean, nullable=False, default=False, index=True)
    lida_em = db.Column(db.DateTime, nullable=True)
    chave_idempotencia = db.Column(db.String(255), nullable=False, unique=True, index=True)
    solicitado_por_id = db.Column(db.Integer, db.ForeignKey("utilizadores.id", ondelete="SET NULL"), nullable=True)
    criado_em = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc), index=True)
    enviado_em = db.Column(db.DateTime, nullable=True)
    erro_envio = db.Column(db.Text, nullable=True)

    aluno = db.relationship("Aluno", foreign_keys=[aluno_id])
    cobranca = db.relationship("CobrancaAluno", foreign_keys=[cobranca_id])
    parcela = db.relationship("ParcelaCobranca", foreign_keys=[parcela_id])
    solicitado_por = db.relationship("Utilizador", foreign_keys=[solicitado_por_id])

    def __repr__(self):
        return f"<NotificacaoFinanceira id={self.id} aluno_id={self.aluno_id} estado='{self.estado}' lida={self.lida}>"
