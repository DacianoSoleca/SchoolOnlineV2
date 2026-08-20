from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation
from uuid import uuid4

from flask import current_app
from sqlalchemy import or_

from app.extensions import db
from app.models import (
    AlocacaoPagamentoEscolar,
    Aluno,
    CobrancaAluno,
    EstornoPagamentoEscolar,
    PagamentoEscolar,
    ParcelaCobranca,
)


class MotorPagamentoEscolar:
    FORMAS_PAGAMENTO = {
        "dinheiro", "transferencia", "deposito", "tpa", "multicaixa_express", "outro"
    }

    @staticmethod
    def _decimal(valor):
        try:
            return Decimal(str(valor).replace(",", ".")).quantize(Decimal("0.01"))
        except (InvalidOperation, TypeError, ValueError):
            return None

    @staticmethod
    def _texto(valor):
        return str(valor).strip() if valor is not None else ""

    @staticmethod
    def _gerar_codigo():
        return f"PAG-{uuid4().hex[:12].upper()}"

    @staticmethod
    def _gerar_recibo():
        hoje = date.today()
        return f"REC-{hoje:%Y%m%d}-{uuid4().hex[:8].upper()}"

    @staticmethod
    def listar_contas_receber(*, escola_id, pesquisa=None, estado=None):
        consulta = db.select(CobrancaAluno).join(Aluno, CobrancaAluno.aluno_id == Aluno.id).where(
            CobrancaAluno.escola_id == escola_id,
            CobrancaAluno.estado != "cancelada",
        )
        pesquisa = MotorPagamentoEscolar._texto(pesquisa)
        if pesquisa:
            termo = f"%{pesquisa}%"
            consulta = consulta.where(or_(
                Aluno.nome_completo.ilike(termo),
                Aluno.codigo.ilike(termo),
                CobrancaAluno.codigo.ilike(termo),
                CobrancaAluno.servico_nome.ilike(termo),
            ))
        if estado:
            consulta = consulta.where(CobrancaAluno.estado == estado)
        return db.session.execute(consulta.order_by(CobrancaAluno.data_emissao.desc(), CobrancaAluno.id.desc())).scalars().all()

    @staticmethod
    def obter_cobranca(*, escola_id, cobranca_id):
        return db.session.execute(db.select(CobrancaAluno).where(
            CobrancaAluno.id == cobranca_id,
            CobrancaAluno.escola_id == escola_id,
        )).scalar_one_or_none()

    @staticmethod
    def obter_pagamento(*, escola_id, pagamento_id):
        return db.session.execute(db.select(PagamentoEscolar).where(
            PagamentoEscolar.id == pagamento_id,
            PagamentoEscolar.escola_id == escola_id,
        )).scalar_one_or_none()

    @staticmethod
    def _atualizar_parcela(parcela):
        total = MotorPagamentoEscolar._decimal(parcela.valor_total) or Decimal("0.00")
        pago = MotorPagamentoEscolar._decimal(parcela.valor_pago) or Decimal("0.00")
        saldo = max(total - pago, Decimal("0.00"))
        parcela.saldo = saldo
        if saldo == 0 and total > 0:
            parcela.estado = "paga"
            parcela.paga_em = datetime.now(timezone.utc)
        elif pago > 0:
            parcela.estado = "parcial"
            parcela.paga_em = None
        else:
            parcela.estado = "vencida" if parcela.data_vencimento < date.today() else "pendente"
            parcela.paga_em = None

    @staticmethod
    def _atualizar_cobranca(cobranca):
        parcelas = list(cobranca.parcelas)
        cobranca.valor_pago = sum((MotorPagamentoEscolar._decimal(p.valor_pago) or Decimal("0.00")) for p in parcelas)
        cobranca.saldo = sum((MotorPagamentoEscolar._decimal(p.saldo) or Decimal("0.00")) for p in parcelas)
        if cobranca.saldo == 0 and cobranca.valor_total > 0:
            cobranca.estado = "paga"
        elif cobranca.valor_pago > 0:
            cobranca.estado = "parcial"
        else:
            cobranca.estado = "pendente"

    @staticmethod
    def registar_pagamento(*, escola_id, cobranca_id, utilizador, valor, forma_pagamento, referencia_externa=None, banco=None, observacoes=None, parcelas_ids=None, commit=True):
        cobranca = MotorPagamentoEscolar.obter_cobranca(escola_id=escola_id, cobranca_id=cobranca_id)
        if cobranca is None:
            return {"sucesso": False, "mensagem": "Cobrança não encontrada."}
        if cobranca.estado in {"cancelada", "isenta", "paga"}:
            return {"sucesso": False, "mensagem": "Esta cobrança não aceita novos pagamentos."}

        valor = MotorPagamentoEscolar._decimal(valor)
        if valor is None or valor <= 0:
            return {"sucesso": False, "mensagem": "Informe um valor de pagamento válido."}

        saldo_cobranca = MotorPagamentoEscolar._decimal(cobranca.saldo) or Decimal("0.00")
        if valor > saldo_cobranca:
            return {"sucesso": False, "mensagem": "O valor não pode ser superior ao saldo da cobrança."}

        forma = MotorPagamentoEscolar._texto(forma_pagamento).lower()
        if forma not in MotorPagamentoEscolar.FORMAS_PAGAMENTO:
            return {"sucesso": False, "mensagem": "Forma de pagamento inválida."}

        ids = {int(x) for x in (parcelas_ids or []) if str(x).isdigit()}
        parcelas = [p for p in cobranca.parcelas if p.estado not in {"cancelada", "isenta", "paga"}]
        if ids:
            parcelas = [p for p in parcelas if p.id in ids]
        parcelas.sort(key=lambda p: (p.data_vencimento, p.numero))
        if not parcelas:
            return {"sucesso": False, "mensagem": "Nenhuma parcela disponível para pagamento."}

        try:
            pagamento = PagamentoEscolar(
                escola_id=escola_id,
                aluno_id=cobranca.aluno_id,
                codigo=MotorPagamentoEscolar._gerar_codigo(),
                recibo_numero=MotorPagamentoEscolar._gerar_recibo(),
                data_pagamento=date.today(),
                valor=valor,
                moeda=cobranca.moeda,
                forma_pagamento=forma,
                referencia_externa=MotorPagamentoEscolar._texto(referencia_externa) or None,
                banco=MotorPagamentoEscolar._texto(banco) or None,
                observacoes=MotorPagamentoEscolar._texto(observacoes) or None,
                estado="confirmado",
                criado_por_id=utilizador.id if utilizador else None,
            )
            db.session.add(pagamento)
            db.session.flush()

            restante = valor
            afetadas = []
            for parcela in parcelas:
                if restante <= 0:
                    break
                saldo = MotorPagamentoEscolar._decimal(parcela.saldo) or Decimal("0.00")
                if saldo <= 0:
                    continue
                aplicar = min(restante, saldo)
                parcela.valor_pago = (MotorPagamentoEscolar._decimal(parcela.valor_pago) or Decimal("0.00")) + aplicar
                MotorPagamentoEscolar._atualizar_parcela(parcela)
                db.session.add(AlocacaoPagamentoEscolar(
                    escola_id=escola_id, pagamento_id=pagamento.id, parcela_id=parcela.id, valor=aplicar
                ))
                afetadas.append(parcela)
                restante -= aplicar

            if restante > 0:
                db.session.rollback()
                return {"sucesso": False, "mensagem": "O valor excede o saldo das parcelas selecionadas."}

            MotorPagamentoEscolar._atualizar_cobranca(cobranca)
            db.session.flush()
            if commit:
                db.session.commit()
            return {"sucesso": True, "mensagem": "Pagamento registado com sucesso.", "pagamento": pagamento, "cobranca": cobranca}
        except Exception as erro:
            db.session.rollback()
            current_app.logger.exception("Erro ao registar pagamento escolar: %s", erro)
            return {"sucesso": False, "mensagem": "Não foi possível registar o pagamento."}

    @staticmethod
    def estornar_pagamento(*, escola_id, pagamento_id, utilizador, motivo, commit=True):
        pagamento = MotorPagamentoEscolar.obter_pagamento(escola_id=escola_id, pagamento_id=pagamento_id)
        if pagamento is None:
            return {"sucesso": False, "mensagem": "Pagamento não encontrado."}
        if pagamento.estado == "estornado":
            return {"sucesso": False, "mensagem": "O pagamento já foi estornado."}
        motivo = MotorPagamentoEscolar._texto(motivo)
        if not motivo:
            return {"sucesso": False, "mensagem": "Informe o motivo do estorno."}

        try:
            cobrancas = set()
            for alocacao in pagamento.alocacoes:
                parcela = alocacao.parcela
                atual = MotorPagamentoEscolar._decimal(parcela.valor_pago) or Decimal("0.00")
                valor_alocado = MotorPagamentoEscolar._decimal(alocacao.valor) or Decimal("0.00")
                parcela.valor_pago = max(atual - valor_alocado, Decimal("0.00"))
                MotorPagamentoEscolar._atualizar_parcela(parcela)
                cobrancas.add(parcela.cobranca)

            for cobranca in cobrancas:
                MotorPagamentoEscolar._atualizar_cobranca(cobranca)

            pagamento.estado = "estornado"
            pagamento.estornado_em = datetime.now(timezone.utc)
            db.session.add(EstornoPagamentoEscolar(
                escola_id=escola_id, pagamento_id=pagamento.id, motivo=motivo, criado_por_id=utilizador.id if utilizador else None
            ))
            db.session.flush()
            if commit:
                db.session.commit()
            return {"sucesso": True, "mensagem": "Pagamento estornado com sucesso.", "pagamento": pagamento}
        except Exception as erro:
            db.session.rollback()
            current_app.logger.exception("Erro ao estornar pagamento escolar: %s", erro)
            return {"sucesso": False, "mensagem": "Não foi possível estornar o pagamento."}
