from datetime import date, timedelta
from decimal import Decimal

from app.extensions import db
from app.models import Aluno, CobrancaAluno, PagamentoEscolar, ParcelaCobranca


class RelatoriosFinanceirosEscolaresService:
    """Consultas gerenciais do Financeiro Escolar. Somente leitura."""

    @staticmethod
    def _decimal(valor):
        if valor is None:
            return Decimal("0.00")
        if isinstance(valor, Decimal):
            return valor.quantize(Decimal("0.01"))
        return Decimal(str(valor)).quantize(Decimal("0.01"))

    @staticmethod
    def _data(valor, padrao=None):
        if valor in {None, ""}:
            return padrao
        if isinstance(valor, date):
            return valor
        try:
            return date.fromisoformat(str(valor).strip())
        except (TypeError, ValueError):
            return padrao

    @staticmethod
    def mapa_inadimplencia(*, escola_id, pesquisa=None, dias_minimos=1):
        hoje = date.today()
        try:
            dias_minimos = max(int(dias_minimos or 1), 1)
        except (TypeError, ValueError):
            dias_minimos = 1

        limite = hoje - timedelta(days=dias_minimos - 1)

        consulta = (
            db.select(ParcelaCobranca, CobrancaAluno, Aluno)
            .join(CobrancaAluno, CobrancaAluno.id == ParcelaCobranca.cobranca_id)
            .join(Aluno, Aluno.id == CobrancaAluno.aluno_id)
            .where(
                ParcelaCobranca.escola_id == escola_id,
                CobrancaAluno.escola_id == escola_id,
                Aluno.escola_id == escola_id,
                ParcelaCobranca.data_vencimento < limite,
                ParcelaCobranca.saldo > 0,
                ParcelaCobranca.estado != "cancelada",
                CobrancaAluno.estado != "cancelada",
            )
        )

        pesquisa = (pesquisa or "").strip()
        if pesquisa:
            termo = f"%{pesquisa}%"
            consulta = consulta.where(
                db.or_(
                    Aluno.nome_completo.ilike(termo),
                    CobrancaAluno.codigo.ilike(termo),
                    CobrancaAluno.servico_nome.ilike(termo),
                    ParcelaCobranca.referencia.ilike(termo),
                )
            )

        linhas = db.session.execute(
            consulta.order_by(
                ParcelaCobranca.data_vencimento.asc(),
                Aluno.nome_completo.asc(),
            )
        ).all()

        itens = []
        total_vencido = Decimal("0.00")
        alunos_ids = set()

        for parcela, cobranca, aluno in linhas:
            saldo = RelatoriosFinanceirosEscolaresService._decimal(parcela.saldo)
            total_vencido += saldo
            alunos_ids.add(aluno.id)
            itens.append({
                "parcela": parcela,
                "cobranca": cobranca,
                "aluno": aluno,
                "saldo": saldo,
                "dias_atraso": (hoje - parcela.data_vencimento).days,
            })

        return {
            "itens": itens,
            "total_vencido": total_vencido.quantize(Decimal("0.01")),
            "total_parcelas": len(itens),
            "total_alunos": len(alunos_ids),
            "dias_minimos": dias_minimos,
        }

    @staticmethod
    def caixa(*, escola_id, data_inicio=None, data_fim=None):
        hoje = date.today()
        data_inicio = RelatoriosFinanceirosEscolaresService._data(data_inicio, hoje)
        data_fim = RelatoriosFinanceirosEscolaresService._data(data_fim, data_inicio)

        if data_fim < data_inicio:
            data_inicio, data_fim = data_fim, data_inicio

        pagamentos = (
            db.session.execute(
                db.select(PagamentoEscolar)
                .where(
                    PagamentoEscolar.escola_id == escola_id,
                    PagamentoEscolar.data_pagamento >= data_inicio,
                    PagamentoEscolar.data_pagamento <= data_fim,
                )
                .order_by(
                    PagamentoEscolar.data_pagamento.asc(),
                    PagamentoEscolar.id.asc(),
                )
            )
            .scalars()
            .all()
        )

        aluno_ids = {p.aluno_id for p in pagamentos if p.aluno_id}
        alunos = {}
        if aluno_ids:
            alunos = {
                a.id: a
                for a in db.session.execute(
                    db.select(Aluno).where(
                        Aluno.escola_id == escola_id,
                        Aluno.id.in_(aluno_ids),
                    )
                ).scalars().all()
            }

        total_confirmado = Decimal("0.00")
        total_estornado = Decimal("0.00")
        por_forma = {}
        por_dia = {}
        itens = []

        for pagamento in pagamentos:
            valor = RelatoriosFinanceirosEscolaresService._decimal(pagamento.valor)

            if pagamento.estado == "confirmado":
                total_confirmado += valor
                forma = pagamento.forma_pagamento or "nao_informado"
                por_forma[forma] = por_forma.get(forma, Decimal("0.00")) + valor
                dia = pagamento.data_pagamento
                por_dia[dia] = por_dia.get(dia, Decimal("0.00")) + valor
            elif pagamento.estado == "estornado":
                total_estornado += valor

            itens.append({
                "pagamento": pagamento,
                "aluno": alunos.get(pagamento.aluno_id),
                "valor": valor,
            })

        return {
            "data_inicio": data_inicio,
            "data_fim": data_fim,
            "itens": itens,
            "formas": [
                {"forma": k, "valor": v.quantize(Decimal("0.01"))}
                for k, v in sorted(por_forma.items())
            ],
            "dias": [
                {"data": k, "valor": v.quantize(Decimal("0.01"))}
                for k, v in sorted(por_dia.items())
            ],
            "total_confirmado": total_confirmado.quantize(Decimal("0.01")),
            "total_estornado": total_estornado.quantize(Decimal("0.01")),
            "total_liquido": total_confirmado.quantize(Decimal("0.01")),
        }

    @staticmethod
    def por_servico(*, escola_id):
        cobrancas = (
            db.session.execute(
                db.select(CobrancaAluno)
                .where(
                    CobrancaAluno.escola_id == escola_id,
                    CobrancaAluno.estado != "cancelada",
                )
                .order_by(CobrancaAluno.servico_nome.asc())
            )
            .scalars()
            .all()
        )

        mapa = {}
        for cobranca in cobrancas:
            nome = cobranca.servico_nome or cobranca.servico_codigo or "Serviço não identificado"
            item = mapa.setdefault(nome, {
                "servico": nome,
                "quantidade": 0,
                "faturado": Decimal("0.00"),
                "recebido": Decimal("0.00"),
                "saldo": Decimal("0.00"),
            })
            item["quantidade"] += 1
            item["faturado"] += RelatoriosFinanceirosEscolaresService._decimal(cobranca.valor_total)
            item["recebido"] += RelatoriosFinanceirosEscolaresService._decimal(cobranca.valor_pago)
            item["saldo"] += RelatoriosFinanceirosEscolaresService._decimal(cobranca.saldo)

        itens = []
        for item in mapa.values():
            for campo in ("faturado", "recebido", "saldo"):
                item[campo] = item[campo].quantize(Decimal("0.01"))
            item["taxa_cobranca"] = (
                (item["recebido"] / item["faturado"] * Decimal("100")).quantize(Decimal("0.01"))
                if item["faturado"] > 0
                else Decimal("0.00")
            )
            itens.append(item)

        itens.sort(key=lambda x: (-x["faturado"], x["servico"]))

        return {
            "itens": itens,
            "total_faturado": sum((x["faturado"] for x in itens), Decimal("0.00")).quantize(Decimal("0.01")),
            "total_recebido": sum((x["recebido"] for x in itens), Decimal("0.00")).quantize(Decimal("0.01")),
            "total_saldo": sum((x["saldo"] for x in itens), Decimal("0.00")).quantize(Decimal("0.01")),
        }
