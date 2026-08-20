from app.extensions import db
from app.models import (
    AlocacaoPagamentoEscolar,
    Aluno,
    CobrancaAluno,
    EstornoPagamentoEscolar,
    PagamentoEscolar,
    ParcelaCobranca,
    Utilizador,
)


class DocumentosFinanceirosEscolaresService:
    """
    Consolida recibos e auditoria do Financeiro Escolar.

    Somente leitura.
    Não cria pagamentos, estornos, cobranças ou parcelas.
    """

    @staticmethod
    def recibo(*, escola_id, pagamento_id):
        pagamento = (
            db.session.execute(
                db.select(PagamentoEscolar).where(
                    PagamentoEscolar.id == pagamento_id,
                    PagamentoEscolar.escola_id == escola_id,
                )
            )
            .scalar_one_or_none()
        )

        if pagamento is None:
            return None

        aluno = (
            db.session.execute(
                db.select(Aluno).where(
                    Aluno.id == pagamento.aluno_id,
                    Aluno.escola_id == escola_id,
                )
            )
            .scalar_one_or_none()
        )

        operador = None
        if pagamento.criado_por_id:
            operador = db.session.get(
                Utilizador,
                pagamento.criado_por_id,
            )

        alocacoes = (
            db.session.execute(
                db.select(AlocacaoPagamentoEscolar)
                .where(
                    AlocacaoPagamentoEscolar.escola_id == escola_id,
                    AlocacaoPagamentoEscolar.pagamento_id == pagamento.id,
                )
                .order_by(AlocacaoPagamentoEscolar.id.asc())
            )
            .scalars()
            .all()
        )

        parcelas_ids = [
            alocacao.parcela_id
            for alocacao in alocacoes
        ]

        parcelas = {}
        if parcelas_ids:
            parcelas = {
                parcela.id: parcela
                for parcela in (
                    db.session.execute(
                        db.select(ParcelaCobranca).where(
                            ParcelaCobranca.escola_id == escola_id,
                            ParcelaCobranca.id.in_(parcelas_ids),
                        )
                    )
                    .scalars()
                    .all()
                )
            }

        cobrancas_ids = {
            parcela.cobranca_id
            for parcela in parcelas.values()
            if parcela.cobranca_id
        }

        cobrancas = {}
        if cobrancas_ids:
            cobrancas = {
                cobranca.id: cobranca
                for cobranca in (
                    db.session.execute(
                        db.select(CobrancaAluno).where(
                            CobrancaAluno.escola_id == escola_id,
                            CobrancaAluno.id.in_(cobrancas_ids),
                        )
                    )
                    .scalars()
                    .all()
                )
            }

        itens = []
        for alocacao in alocacoes:
            parcela = parcelas.get(alocacao.parcela_id)
            cobranca = (
                cobrancas.get(parcela.cobranca_id)
                if parcela is not None
                else None
            )

            itens.append(
                {
                    "alocacao": alocacao,
                    "parcela": parcela,
                    "cobranca": cobranca,
                }
            )

        estorno = (
            db.session.execute(
                db.select(EstornoPagamentoEscolar)
                .where(
                    EstornoPagamentoEscolar.escola_id == escola_id,
                    EstornoPagamentoEscolar.pagamento_id == pagamento.id,
                )
                .order_by(EstornoPagamentoEscolar.id.desc())
            )
            .scalars()
            .first()
        )

        responsavel_estorno = None
        if estorno is not None and estorno.criado_por_id:
            responsavel_estorno = db.session.get(
                Utilizador,
                estorno.criado_por_id,
            )

        return {
            "pagamento": pagamento,
            "aluno": aluno,
            "operador": operador,
            "itens": itens,
            "estorno": estorno,
            "responsavel_estorno": responsavel_estorno,
        }

    @staticmethod
    def auditoria(*, escola_id, limite=200):
        pagamentos = (
            db.session.execute(
                db.select(PagamentoEscolar)
                .where(PagamentoEscolar.escola_id == escola_id)
                .order_by(
                    PagamentoEscolar.id.desc(),
                )
                .limit(limite)
            )
            .scalars()
            .all()
        )

        estornos = (
            db.session.execute(
                db.select(EstornoPagamentoEscolar)
                .where(EstornoPagamentoEscolar.escola_id == escola_id)
                .order_by(EstornoPagamentoEscolar.id.desc())
                .limit(limite)
            )
            .scalars()
            .all()
        )

        aluno_ids = {
            pagamento.aluno_id
            for pagamento in pagamentos
            if pagamento.aluno_id
        }

        utilizador_ids = {
            pagamento.criado_por_id
            for pagamento in pagamentos
            if pagamento.criado_por_id
        }
        utilizador_ids.update(
            estorno.criado_por_id
            for estorno in estornos
            if estorno.criado_por_id
        )

        alunos = {}
        if aluno_ids:
            alunos = {
                aluno.id: aluno
                for aluno in (
                    db.session.execute(
                        db.select(Aluno).where(
                            Aluno.escola_id == escola_id,
                            Aluno.id.in_(aluno_ids),
                        )
                    )
                    .scalars()
                    .all()
                )
            }

        utilizadores = {}
        if utilizador_ids:
            utilizadores = {
                utilizador.id: utilizador
                for utilizador in (
                    db.session.execute(
                        db.select(Utilizador).where(
                            Utilizador.id.in_(utilizador_ids)
                        )
                    )
                    .scalars()
                    .all()
                )
            }

        pagamentos_por_id = {
            pagamento.id: pagamento
            for pagamento in pagamentos
        }

        eventos = []

        for pagamento in pagamentos:
            eventos.append(
                {
                    "tipo": "pagamento",
                    "momento": (
                        getattr(pagamento, "criado_em", None)
                        or pagamento.data_pagamento
                    ),
                    "pagamento": pagamento,
                    "estorno": None,
                    "aluno": alunos.get(pagamento.aluno_id),
                    "utilizador": utilizadores.get(
                        pagamento.criado_por_id
                    ),
                }
            )

        for estorno in estornos:
            pagamento = pagamentos_por_id.get(estorno.pagamento_id)

            # Se o limite excluiu o pagamento original, ainda tentamos buscá-lo.
            if pagamento is None:
                pagamento = db.session.get(
                    PagamentoEscolar,
                    estorno.pagamento_id,
                )

            eventos.append(
                {
                    "tipo": "estorno",
                    "momento": estorno.criado_em,
                    "pagamento": pagamento,
                    "estorno": estorno,
                    "aluno": (
                        alunos.get(pagamento.aluno_id)
                        if pagamento is not None
                        else None
                    ),
                    "utilizador": utilizadores.get(
                        estorno.criado_por_id
                    ),
                }
            )

        def chave(evento):
            momento = evento.get("momento")
            if momento is None:
                return (0, 0)

            if hasattr(momento, "timestamp"):
                try:
                    return (1, momento.timestamp())
                except Exception:
                    pass

            return (1, 0)

        eventos.sort(
            key=chave,
            reverse=True,
        )

        return eventos[:limite]
