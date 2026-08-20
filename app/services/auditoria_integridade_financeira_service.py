from decimal import Decimal

from sqlalchemy import func

from app.extensions import db
from app.models import (
    CobrancaAluno,
    MultaPropina,
    NotificacaoFinanceira,
    PagamentoEscolar,
    ParcelaCobranca,
)


class AuditoriaIntegridadeFinanceiraService:
    """Diagnóstico somente leitura do Financeiro Escolar."""

    @staticmethod
    def _decimal(valor):
        if valor is None:
            return Decimal("0.00")
        if isinstance(valor, Decimal):
            return valor.quantize(Decimal("0.01"))
        return Decimal(str(valor)).quantize(Decimal("0.01"))

    @staticmethod
    def _problema(codigo, nivel, titulo, detalhe, referencia=None):
        return {
            "codigo": codigo,
            "nivel": nivel,
            "titulo": titulo,
            "detalhe": detalhe,
            "referencia": referencia,
        }

    @staticmethod
    def auditar_escola(*, escola_id):
        problemas = []

        cobrancas = (
            db.session.execute(
                db.select(CobrancaAluno).where(
                    CobrancaAluno.escola_id == escola_id
                )
            ).scalars().all()
        )

        parcelas = (
            db.session.execute(
                db.select(ParcelaCobranca).where(
                    ParcelaCobranca.escola_id == escola_id
                )
            ).scalars().all()
        )

        pagamentos = (
            db.session.execute(
                db.select(PagamentoEscolar).where(
                    PagamentoEscolar.escola_id == escola_id
                )
            ).scalars().all()
        )

        for cobranca in cobrancas:
            total = AuditoriaIntegridadeFinanceiraService._decimal(
                cobranca.valor_total
            )
            pago = AuditoriaIntegridadeFinanceiraService._decimal(
                cobranca.valor_pago
            )
            saldo = AuditoriaIntegridadeFinanceiraService._decimal(
                cobranca.saldo
            )

            if total < 0 or pago < 0 or saldo < 0:
                problemas.append(
                    AuditoriaIntegridadeFinanceiraService._problema(
                        "COBRANCA_VALOR_INVALIDO",
                        "critico",
                        "Cobrança com valor negativo",
                        f"total={total}; pago={pago}; saldo={saldo}",
                        cobranca.id,
                    )
                )

            if cobranca.estado not in {"cancelada", "isenta"}:
                esperado = (total - pago).quantize(Decimal("0.01"))
                if abs(saldo - esperado) > Decimal("0.01"):
                    problemas.append(
                        AuditoriaIntegridadeFinanceiraService._problema(
                            "COBRANCA_SALDO_DIVERGENTE",
                            "alto",
                            "Saldo da cobrança divergente",
                            (
                                f"total={total}; pago={pago}; "
                                f"saldo={saldo}; esperado={esperado}"
                            ),
                            cobranca.id,
                        )
                    )

            if cobranca.estado == "paga" and saldo > 0:
                problemas.append(
                    AuditoriaIntegridadeFinanceiraService._problema(
                        "COBRANCA_PAGA_COM_SALDO",
                        "alto",
                        "Cobrança paga ainda possui saldo",
                        f"saldo={saldo}",
                        cobranca.id,
                    )
                )

        cobrancas_por_id = {c.id: c for c in cobrancas}

        for parcela in parcelas:
            cobranca = cobrancas_por_id.get(parcela.cobranca_id)

            if cobranca is None:
                problemas.append(
                    AuditoriaIntegridadeFinanceiraService._problema(
                        "PARCELA_SEM_COBRANCA",
                        "critico",
                        "Parcela sem cobrança válida",
                        f"cobranca_id={parcela.cobranca_id}",
                        parcela.id,
                    )
                )
                continue

            if cobranca.escola_id != parcela.escola_id:
                problemas.append(
                    AuditoriaIntegridadeFinanceiraService._problema(
                        "PARCELA_ESCOLA_DIVERGENTE",
                        "critico",
                        "Parcela ligada a cobrança de outra escola",
                        (
                            f"parcela.escola_id={parcela.escola_id}; "
                            f"cobranca.escola_id={cobranca.escola_id}"
                        ),
                        parcela.id,
                    )
                )

            total = AuditoriaIntegridadeFinanceiraService._decimal(
                parcela.valor_total
            )
            pago = AuditoriaIntegridadeFinanceiraService._decimal(
                parcela.valor_pago
            )
            saldo = AuditoriaIntegridadeFinanceiraService._decimal(
                parcela.saldo
            )

            if pago > total:
                problemas.append(
                    AuditoriaIntegridadeFinanceiraService._problema(
                        "PARCELA_PAGAMENTO_EXCESSIVO",
                        "critico",
                        "Pagamento superior ao total da parcela",
                        f"total={total}; pago={pago}",
                        parcela.id,
                    )
                )

            esperado = (total - pago).quantize(Decimal("0.01"))
            if abs(saldo - esperado) > Decimal("0.01"):
                problemas.append(
                    AuditoriaIntegridadeFinanceiraService._problema(
                        "PARCELA_SALDO_DIVERGENTE",
                        "alto",
                        "Saldo da parcela divergente",
                        (
                            f"total={total}; pago={pago}; "
                            f"saldo={saldo}; esperado={esperado}"
                        ),
                        parcela.id,
                    )
                )

        for pagamento in pagamentos:
            valor = AuditoriaIntegridadeFinanceiraService._decimal(
                pagamento.valor
            )

            if valor <= 0:
                problemas.append(
                    AuditoriaIntegridadeFinanceiraService._problema(
                        "PAGAMENTO_VALOR_INVALIDO",
                        "critico",
                        "Pagamento com valor inválido",
                        f"valor={valor}",
                        pagamento.id,
                    )
                )

            estornado_em = getattr(pagamento, "estornado_em", None)

            if pagamento.estado == "confirmado" and estornado_em is not None:
                problemas.append(
                    AuditoriaIntegridadeFinanceiraService._problema(
                        "PAGAMENTO_CONFIRMADO_ESTORNADO",
                        "critico",
                        "Pagamento confirmado possui data de estorno",
                        str(estornado_em),
                        pagamento.id,
                    )
                )

            if pagamento.estado == "estornado" and estornado_em is None:
                problemas.append(
                    AuditoriaIntegridadeFinanceiraService._problema(
                        "PAGAMENTO_ESTORNADO_SEM_DATA",
                        "alto",
                        "Pagamento estornado sem data de estorno",
                        "estornado_em está vazio.",
                        pagamento.id,
                    )
                )

        duplicadas = db.session.execute(
            db.select(
                MultaPropina.parcela_id,
                func.count(MultaPropina.id),
            )
            .where(MultaPropina.escola_id == escola_id)
            .group_by(MultaPropina.parcela_id)
            .having(func.count(MultaPropina.id) > 1)
        ).all()

        for parcela_id, quantidade in duplicadas:
            problemas.append(
                AuditoriaIntegridadeFinanceiraService._problema(
                    "MULTA_DUPLICADA",
                    "critico",
                    "Multa duplicada na mesma parcela",
                    f"{quantidade} multas encontradas.",
                    parcela_id,
                )
            )

        pendentes = (
            db.session.execute(
                db.select(func.count(NotificacaoFinanceira.id)).where(
                    NotificacaoFinanceira.escola_id == escola_id,
                    NotificacaoFinanceira.estado == "pendente",
                )
            ).scalar_one()
            or 0
        )

        criticos = sum(
            1 for p in problemas if p["nivel"] == "critico"
        )
        altos = sum(
            1 for p in problemas if p["nivel"] == "alto"
        )

        return {
            "escola_id": escola_id,
            "total_cobrancas": len(cobrancas),
            "total_parcelas": len(parcelas),
            "total_pagamentos": len(pagamentos),
            "notificacoes_pendentes": int(pendentes),
            "problemas": problemas,
            "total_problemas": len(problemas),
            "criticos": criticos,
            "altos": altos,
            "integro": len(problemas) == 0,
        }
