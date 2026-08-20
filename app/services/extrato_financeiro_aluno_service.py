from decimal import Decimal

from app.extensions import db
from app.models import Aluno, CobrancaAluno, PagamentoEscolar


class ExtratoFinanceiroAlunoService:
    """Extrato financeiro consolidado do aluno. Somente leitura."""

    @staticmethod
    def _decimal(valor):
        if valor is None:
            return Decimal("0.00")
        if isinstance(valor, Decimal):
            return valor.quantize(Decimal("0.01"))
        return Decimal(str(valor)).quantize(Decimal("0.01"))

    @staticmethod
    def listar_alunos(*, escola_id):
        return (
            db.session.execute(
                db.select(Aluno)
                .where(
                    Aluno.escola_id == escola_id,
                    Aluno.estado == "ativo",
                )
                .order_by(Aluno.nome_completo.asc())
            )
            .scalars()
            .all()
        )

    @staticmethod
    def obter(*, escola_id, aluno_id):
        aluno = (
            db.session.execute(
                db.select(Aluno).where(
                    Aluno.id == aluno_id,
                    Aluno.escola_id == escola_id,
                )
            )
            .scalar_one_or_none()
        )

        if aluno is None:
            return {
                "sucesso": False,
                "mensagem": "Aluno não encontrado.",
            }

        cobrancas = (
            db.session.execute(
                db.select(CobrancaAluno)
                .where(
                    CobrancaAluno.escola_id == escola_id,
                    CobrancaAluno.aluno_id == aluno.id,
                )
                .order_by(
                    CobrancaAluno.data_emissao.asc(),
                    CobrancaAluno.id.asc(),
                )
            )
            .scalars()
            .all()
        )

        pagamentos = (
            db.session.execute(
                db.select(PagamentoEscolar)
                .where(
                    PagamentoEscolar.escola_id == escola_id,
                    PagamentoEscolar.aluno_id == aluno.id,
                )
                .order_by(
                    PagamentoEscolar.data_pagamento.asc(),
                    PagamentoEscolar.id.asc(),
                )
            )
            .scalars()
            .all()
        )

        total_faturado = Decimal("0.00")
        total_pago = Decimal("0.00")
        total_estornado = Decimal("0.00")
        saldo_atual = Decimal("0.00")

        for cobranca in cobrancas:
            if cobranca.estado == "cancelada":
                continue

            total_faturado += (
                ExtratoFinanceiroAlunoService._decimal(
                    cobranca.valor_total
                )
            )

            saldo_atual += (
                ExtratoFinanceiroAlunoService._decimal(
                    cobranca.saldo
                )
            )

        for pagamento in pagamentos:
            valor = ExtratoFinanceiroAlunoService._decimal(
                pagamento.valor
            )

            if pagamento.estado == "confirmado":
                total_pago += valor
            elif pagamento.estado == "estornado":
                total_estornado += valor

        movimentos = []

        for cobranca in cobrancas:
            movimentos.append(
                {
                    "tipo": "cobranca",
                    "data": cobranca.data_emissao,
                    "referencia": (
                        cobranca.codigo
                        or cobranca.referencia
                    ),
                    "descricao": (
                        cobranca.servico_nome
                        or "Cobrança escolar"
                    ),
                    "debito": (
                        ExtratoFinanceiroAlunoService._decimal(
                            cobranca.valor_total
                        )
                    ),
                    "credito": Decimal("0.00"),
                }
            )

        for pagamento in pagamentos:
            valor = ExtratoFinanceiroAlunoService._decimal(
                pagamento.valor
            )

            movimentos.append(
                {
                    "tipo": (
                        "estorno"
                        if pagamento.estado == "estornado"
                        else "pagamento"
                    ),
                    "data": pagamento.data_pagamento,
                    "referencia": (
                        pagamento.recibo_numero
                        or pagamento.codigo
                    ),
                    "descricao": (
                        "Pagamento estornado"
                        if pagamento.estado == "estornado"
                        else "Pagamento escolar"
                    ),
                    "debito": (
                        valor
                        if pagamento.estado == "estornado"
                        else Decimal("0.00")
                    ),
                    "credito": (
                        valor
                        if pagamento.estado == "confirmado"
                        else Decimal("0.00")
                    ),
                }
            )

        movimentos.sort(
            key=lambda item: (
                item["data"],
                0 if item["tipo"] == "cobranca" else 1,
                item["referencia"] or "",
            )
        )

        saldo_movimento = Decimal("0.00")

        for item in movimentos:
            saldo_movimento += (
                item["debito"]
                - item["credito"]
            )

            item["saldo_movimento"] = (
                saldo_movimento.quantize(
                    Decimal("0.01")
                )
            )

        return {
            "sucesso": True,
            "mensagem": "Extrato financeiro carregado.",
            "aluno": aluno,
            "movimentos": movimentos,
            "total_faturado": total_faturado.quantize(
                Decimal("0.01")
            ),
            "total_pago": total_pago.quantize(
                Decimal("0.01")
            ),
            "total_estornado": total_estornado.quantize(
                Decimal("0.01")
            ),
            "saldo_atual": saldo_atual.quantize(
                Decimal("0.01")
            ),
        }
