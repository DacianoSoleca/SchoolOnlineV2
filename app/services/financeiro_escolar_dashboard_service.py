from datetime import date
from decimal import Decimal

from sqlalchemy import func, or_

from app.extensions import db
from app.models import (
    Aluno,
    CobrancaAluno,
    PagamentoEscolar,
    ParcelaCobranca,
)


class FinanceiroEscolarDashboardService:
    """
    Camada de leitura do Financeiro Escolar.

    Não cria cobranças nem pagamentos.
    Toda escrita financeira continua no MotorFinanceiroEscolar.
    """

    @staticmethod
    def _decimal(valor):
        if valor is None:
            return Decimal("0.00")
        if isinstance(valor, Decimal):
            return valor.quantize(Decimal("0.01"))
        return Decimal(str(valor)).quantize(Decimal("0.01"))

    @staticmethod
    def resumo(*, escola_id):
        hoje = date.today()

        # Faturado: cobranças válidas, excluindo canceladas.
        total_faturado = db.session.execute(
            db.select(
                func.coalesce(
                    func.sum(CobrancaAluno.valor_total),
                    0,
                )
            ).where(
                CobrancaAluno.escola_id == escola_id,
                CobrancaAluno.estado != "cancelada",
            )
        ).scalar_one()

        # Saldo atual em aberto.
        total_a_receber = db.session.execute(
            db.select(
                func.coalesce(
                    func.sum(CobrancaAluno.saldo),
                    0,
                )
            ).where(
                CobrancaAluno.escola_id == escola_id,
                CobrancaAluno.estado.notin_(
                    ["cancelada", "isenta", "paga"]
                ),
                CobrancaAluno.saldo > 0,
            )
        ).scalar_one()

        # Recebido líquido: somente pagamentos ainda confirmados.
        total_recebido = db.session.execute(
            db.select(
                func.coalesce(
                    func.sum(PagamentoEscolar.valor),
                    0,
                )
            ).where(
                PagamentoEscolar.escola_id == escola_id,
                PagamentoEscolar.estado == "confirmado",
            )
        ).scalar_one()

        # Valor histórico estornado.
        total_estornado = db.session.execute(
            db.select(
                func.coalesce(
                    func.sum(PagamentoEscolar.valor),
                    0,
                )
            ).where(
                PagamentoEscolar.escola_id == escola_id,
                PagamentoEscolar.estado == "estornado",
            )
        ).scalar_one()

        # Pagamentos confirmados de hoje.
        recebido_hoje = db.session.execute(
            db.select(
                func.coalesce(
                    func.sum(PagamentoEscolar.valor),
                    0,
                )
            ).where(
                PagamentoEscolar.escola_id == escola_id,
                PagamentoEscolar.estado == "confirmado",
                PagamentoEscolar.data_pagamento == hoje,
            )
        ).scalar_one()

        # Parcelas vencidas ainda com saldo.
        total_vencido = db.session.execute(
            db.select(
                func.coalesce(
                    func.sum(ParcelaCobranca.saldo),
                    0,
                )
            ).where(
                ParcelaCobranca.escola_id == escola_id,
                ParcelaCobranca.data_vencimento < hoje,
                ParcelaCobranca.saldo > 0,
                ParcelaCobranca.estado != "cancelada",
            )
        ).scalar_one()

        parcelas_vencidas = db.session.execute(
            db.select(
                func.count(ParcelaCobranca.id)
            ).where(
                ParcelaCobranca.escola_id == escola_id,
                ParcelaCobranca.data_vencimento < hoje,
                ParcelaCobranca.saldo > 0,
                ParcelaCobranca.estado != "cancelada",
            )
        ).scalar_one()

        return {
            "total_faturado": FinanceiroEscolarDashboardService._decimal(
                total_faturado
            ),
            "total_a_receber": FinanceiroEscolarDashboardService._decimal(
                total_a_receber
            ),
            "total_recebido": FinanceiroEscolarDashboardService._decimal(
                total_recebido
            ),
            "total_estornado": FinanceiroEscolarDashboardService._decimal(
                total_estornado
            ),
            "recebido_hoje": FinanceiroEscolarDashboardService._decimal(
                recebido_hoje
            ),
            "total_vencido": FinanceiroEscolarDashboardService._decimal(
                total_vencido
            ),
            "parcelas_vencidas": int(parcelas_vencidas or 0),
        }

    @staticmethod
    def listar_contas_receber(
        *,
        escola_id,
        pesquisa=None,
        estado=None,
        competencia=None,
        apenas_vencidas=False,
    ):
        hoje = date.today()

        consulta = (
            db.select(CobrancaAluno)
            .join(
                Aluno,
                Aluno.id == CobrancaAluno.aluno_id,
            )
            .where(
                CobrancaAluno.escola_id == escola_id
            )
        )

        pesquisa = (pesquisa or "").strip()
        estado = (estado or "").strip()
        competencia = (competencia or "").strip()

        if pesquisa:
            termo = f"%{pesquisa}%"
            consulta = consulta.where(
                or_(
                    Aluno.nome_completo.ilike(termo),
                    CobrancaAluno.codigo.ilike(termo),
                    CobrancaAluno.referencia.ilike(termo),
                    CobrancaAluno.servico_nome.ilike(termo),
                )
            )

        if estado:
            consulta = consulta.where(
                CobrancaAluno.estado == estado
            )

        if competencia:
            ids = (
                db.select(ParcelaCobranca.cobranca_id)
                .where(
                    ParcelaCobranca.escola_id == escola_id,
                    ParcelaCobranca.competencia == competencia,
                )
            )
            consulta = consulta.where(
                CobrancaAluno.id.in_(ids)
            )

        if apenas_vencidas:
            ids = (
                db.select(ParcelaCobranca.cobranca_id)
                .where(
                    ParcelaCobranca.escola_id == escola_id,
                    ParcelaCobranca.data_vencimento < hoje,
                    ParcelaCobranca.saldo > 0,
                    ParcelaCobranca.estado != "cancelada",
                )
            )
            consulta = consulta.where(
                CobrancaAluno.id.in_(ids)
            )

        cobrancas = (
            db.session.execute(
                consulta.order_by(
                    CobrancaAluno.data_emissao.desc(),
                    CobrancaAluno.id.desc(),
                )
            )
            .scalars()
            .all()
        )

        aluno_ids = {
            cobranca.aluno_id
            for cobranca in cobrancas
        }

        alunos = {}

        if aluno_ids:
            alunos = {
                aluno.id: aluno
                for aluno in db.session.execute(
                    db.select(Aluno).where(
                        Aluno.escola_id == escola_id,
                        Aluno.id.in_(aluno_ids),
                    )
                ).scalars().all()
            }

        vencidas_por_cobranca = {}

        if cobrancas:
            vencidas = db.session.execute(
                db.select(ParcelaCobranca).where(
                    ParcelaCobranca.escola_id == escola_id,
                    ParcelaCobranca.cobranca_id.in_(
                        [c.id for c in cobrancas]
                    ),
                    ParcelaCobranca.data_vencimento < hoje,
                    ParcelaCobranca.saldo > 0,
                    ParcelaCobranca.estado != "cancelada",
                )
            ).scalars().all()

            for parcela in vencidas:
                vencidas_por_cobranca.setdefault(
                    parcela.cobranca_id,
                    [],
                ).append(parcela)

        itens = []

        for cobranca in cobrancas:
            parcelas_vencidas = vencidas_por_cobranca.get(
                cobranca.id,
                [],
            )

            saldo_vencido = sum(
                (
                    FinanceiroEscolarDashboardService._decimal(
                        p.saldo
                    )
                    for p in parcelas_vencidas
                ),
                Decimal("0.00"),
            )

            maior_atraso = 0
            for parcela in parcelas_vencidas:
                if parcela.data_vencimento:
                    dias = (
                        hoje - parcela.data_vencimento
                    ).days
                    maior_atraso = max(
                        maior_atraso,
                        dias,
                    )

            itens.append(
                {
                    "cobranca": cobranca,
                    "aluno": alunos.get(
                        cobranca.aluno_id
                    ),
                    "parcelas_vencidas": len(
                        parcelas_vencidas
                    ),
                    "saldo_vencido": saldo_vencido,
                    "dias_atraso": maior_atraso,
                }
            )

        return itens

    @staticmethod
    def pagamentos_recentes(
        *,
        escola_id,
        limite=10,
    ):
        return (
            db.session.execute(
                db.select(PagamentoEscolar)
                .where(
                    PagamentoEscolar.escola_id == escola_id
                )
                .order_by(
                    PagamentoEscolar.data_pagamento.desc(),
                    PagamentoEscolar.id.desc(),
                )
                .limit(limite)
            )
            .scalars()
            .all()
        )
