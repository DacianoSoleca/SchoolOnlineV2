from datetime import date, datetime, timezone
from decimal import Decimal, ROUND_HALF_UP

from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from app.extensions import db
from app.models import (
    Aluno,
    CobrancaAluno,
    MultaPropina,
    NotificacaoFinanceira,
    ParcelaCobranca,
    PoliticaFinanceiraEscola,
)


class MotorRegularidadeFinanceira:
    """
    Motor central de regularidade financeira escolar.

    Responsabilidades:
    - política de propina;
    - multa idempotente;
    - mapa de irregularidade;
    - fila/auditoria de notificações;
    - regra central para bloqueio de documentos.
    """

    CATEGORIAS_PROPINA = {
        "propina",
        "mensalidade",
        "mensalidade_escolar",
    }

    @staticmethod
    def _decimal(valor):
        if valor is None:
            return Decimal("0.00")

        if isinstance(valor, Decimal):
            return valor.quantize(
                Decimal("0.01"),
                rounding=ROUND_HALF_UP,
            )

        return Decimal(
            str(valor)
        ).quantize(
            Decimal("0.01"),
            rounding=ROUND_HALF_UP,
        )

    @staticmethod
    def politica(*, escola_id, criar=True):
        politica = (
            db.session.execute(
                db.select(
                    PoliticaFinanceiraEscola
                ).where(
                    PoliticaFinanceiraEscola.escola_id
                    == escola_id
                )
            )
            .scalar_one_or_none()
        )

        if (
            politica is None
            and criar
        ):
            politica = (
                PoliticaFinanceiraEscola(
                    escola_id=escola_id
                )
            )

            db.session.add(
                politica
            )

            db.session.flush()

        return politica

    @staticmethod
    def atualizar_politica(
        *,
        escola_id,
        dados,
        utilizador,
        commit=True,
    ):
        politica = (
            MotorRegularidadeFinanceira
            .politica(
                escola_id=escola_id,
                criar=True,
            )
        )

        try:
            dia_inicio = int(
                dados.get(
                    "dia_inicio_pagamento",
                    1,
                )
            )

            dia_limite = int(
                dados.get(
                    "dia_limite_sem_multa",
                    10,
                )
            )
        except (
            TypeError,
            ValueError,
        ):
            return {
                "sucesso": False,
                "mensagem": (
                    "Os dias da política "
                    "financeira são inválidos."
                ),
            }

        if not (
            1 <= dia_inicio <= 28
        ):
            return {
                "sucesso": False,
                "mensagem": (
                    "O dia inicial deve estar "
                    "entre 1 e 28."
                ),
            }

        if not (
            dia_inicio
            <= dia_limite
            <= 28
        ):
            return {
                "sucesso": False,
                "mensagem": (
                    "O dia limite deve estar "
                    "entre o dia inicial e 28."
                ),
            }

        tipo_multa = (
            dados.get(
                "tipo_multa",
                "fixa",
            )
            or "fixa"
        ).strip().lower()

        if tipo_multa not in {
            "fixa",
            "percentual",
        }:
            return {
                "sucesso": False,
                "mensagem": (
                    "O tipo de multa deve ser "
                    "fixa ou percentual."
                ),
            }

        valor_multa = (
            MotorRegularidadeFinanceira
            ._decimal(
                dados.get(
                    "valor_multa",
                    0,
                )
            )
        )

        percentual = (
            MotorRegularidadeFinanceira
            ._decimal(
                dados.get(
                    "percentual_multa",
                    0,
                )
            )
        )

        if (
            valor_multa < 0
            or percentual < 0
        ):
            return {
                "sucesso": False,
                "mensagem": (
                    "A multa não pode possuir "
                    "valor negativo."
                ),
            }

        try:
            politica.dia_inicio_pagamento = (
                dia_inicio
            )

            politica.dia_limite_sem_multa = (
                dia_limite
            )

            politica.aplicar_multa_automatica = (
                dados.get(
                    "aplicar_multa_automatica"
                )
                == "1"
            )

            politica.tipo_multa = (
                tipo_multa
            )

            politica.valor_multa = (
                valor_multa
            )

            politica.percentual_multa = (
                percentual
            )

            politica.notificar_automaticamente = (
                dados.get(
                    "notificar_automaticamente"
                )
                == "1"
            )

            try:
                politica.dias_intervalo_notificacao = max(
                    int(
                        dados.get(
                            "dias_intervalo_notificacao",
                            7,
                        )
                    ),
                    1,
                )
            except (
                TypeError,
                ValueError,
            ):
                politica.dias_intervalo_notificacao = 7

            politica.bloquear_boletim = (
                dados.get(
                    "bloquear_boletim"
                )
                == "1"
            )

            politica.bloquear_pauta_portal = (
                dados.get(
                    "bloquear_pauta_portal"
                )
                == "1"
            )

            politica.bloquear_declaracao = (
                dados.get(
                    "bloquear_declaracao"
                )
                == "1"
            )

            politica.bloquear_certificado = (
                dados.get(
                    "bloquear_certificado"
                )
                == "1"
            )

            politica.bloquear_historico = (
                dados.get(
                    "bloquear_historico"
                )
                == "1"
            )

            politica.atualizado_por_id = (
                getattr(
                    utilizador,
                    "id",
                    None,
                )
            )

            db.session.flush()

            if commit:
                db.session.commit()

            return {
                "sucesso": True,
                "mensagem": (
                    "Política financeira "
                    "atualizada com sucesso."
                ),
                "politica": politica,
            }

        except (
            IntegrityError,
            SQLAlchemyError,
        ):
            db.session.rollback()

            return {
                "sucesso": False,
                "mensagem": (
                    "Não foi possível guardar "
                    "a política financeira."
                ),
            }

    @staticmethod
    def _e_propina(cobranca):
        categoria = (
            (
                cobranca.servico_categoria
                or ""
            )
            .strip()
            .lower()
        )

        if (
            categoria
            in MotorRegularidadeFinanceira
            .CATEGORIAS_PROPINA
        ):
            return True

        texto = (
            f"{cobranca.servico_codigo or ''} "
            f"{cobranca.servico_nome or ''}"
        ).lower()

        return (
            "propina" in texto
            or "mensalidade" in texto
        )

    @staticmethod
    def _parcelas_propina_em_atraso(
        *,
        escola_id,
        aluno_id=None,
        hoje=None,
    ):
        hoje = (
            hoje
            or date.today()
        )

        consulta = (
            db.select(
                ParcelaCobranca,
                CobrancaAluno,
                Aluno,
            )
            .join(
                CobrancaAluno,
                CobrancaAluno.id
                == ParcelaCobranca.cobranca_id,
            )
            .join(
                Aluno,
                Aluno.id
                == CobrancaAluno.aluno_id,
            )
            .where(
                ParcelaCobranca.escola_id
                == escola_id,
                CobrancaAluno.escola_id
                == escola_id,
                Aluno.escola_id
                == escola_id,
                ParcelaCobranca.data_vencimento
                < hoje,
                ParcelaCobranca.saldo
                > 0,
                ParcelaCobranca.estado
                != "cancelada",
                CobrancaAluno.estado
                != "cancelada",
            )
        )

        if aluno_id is not None:
            consulta = consulta.where(
                CobrancaAluno.aluno_id
                == aluno_id
            )

        linhas = (
            db.session.execute(
                consulta.order_by(
                    ParcelaCobranca
                    .data_vencimento
                    .asc(),
                    Aluno.nome_completo
                    .asc(),
                )
            )
            .all()
        )

        return [
            (
                parcela,
                cobranca,
                aluno,
            )
            for (
                parcela,
                cobranca,
                aluno,
            )
            in linhas
            if (
                MotorRegularidadeFinanceira
                ._e_propina(
                    cobranca
                )
            )
        ]

    @staticmethod
    def _calcular_multa(
        *,
        parcela,
        politica,
    ):
        base = (
            MotorRegularidadeFinanceira
            ._decimal(
                parcela.valor_base
            )
        )

        if (
            politica.tipo_multa
            == "percentual"
        ):
            percentual = (
                MotorRegularidadeFinanceira
                ._decimal(
                    politica.percentual_multa
                )
            )

            return (
                base
                * percentual
                / Decimal("100")
            ).quantize(
                Decimal("0.01"),
                rounding=ROUND_HALF_UP,
            )

        return (
            MotorRegularidadeFinanceira
            ._decimal(
                politica.valor_multa
            )
        )

    @staticmethod
    def aplicar_multas(
        *,
        escola_id,
        utilizador=None,
        hoje=None,
        commit=True,
    ):
        hoje = (
            hoje
            or date.today()
        )

        politica = (
            MotorRegularidadeFinanceira
            .politica(
                escola_id=escola_id,
                criar=True,
            )
        )

        if not (
            politica.aplicar_multa_automatica
        ):
            return {
                "sucesso": True,
                "aplicadas": 0,
                "mensagem": (
                    "Multa automática "
                    "desativada."
                ),
            }

        linhas = (
            MotorRegularidadeFinanceira
            ._parcelas_propina_em_atraso(
                escola_id=escola_id,
                hoje=hoje,
            )
        )

        aplicadas = 0

        try:
            for (
                parcela,
                cobranca,
                aluno,
            ) in linhas:

                existente = (
                    db.session.execute(
                        db.select(
                            MultaPropina
                        ).where(
                            MultaPropina
                            .parcela_id
                            == parcela.id
                        )
                    )
                    .scalar_one_or_none()
                )

                if existente is not None:
                    continue

                # Multa apenas após o dia limite
                # da competência/vencimento.
                if (
                    parcela.data_vencimento
                    is None
                    or hoje
                    <= parcela.data_vencimento
                ):
                    continue

                valor_multa = (
                    MotorRegularidadeFinanceira
                    ._calcular_multa(
                        parcela=parcela,
                        politica=politica,
                    )
                )

                if (
                    valor_multa
                    <= Decimal("0.00")
                ):
                    continue

                parcela.valor_multa = (
                    MotorRegularidadeFinanceira
                    ._decimal(
                        parcela.valor_multa
                    )
                    + valor_multa
                )

                parcela.valor_total = (
                    MotorRegularidadeFinanceira
                    ._decimal(
                        parcela.valor_total
                    )
                    + valor_multa
                )

                parcela.saldo = (
                    MotorRegularidadeFinanceira
                    ._decimal(
                        parcela.saldo
                    )
                    + valor_multa
                )

                cobranca.valor_multa = (
                    MotorRegularidadeFinanceira
                    ._decimal(
                        cobranca.valor_multa
                    )
                    + valor_multa
                )

                cobranca.valor_total = (
                    MotorRegularidadeFinanceira
                    ._decimal(
                        cobranca.valor_total
                    )
                    + valor_multa
                )

                cobranca.saldo = (
                    MotorRegularidadeFinanceira
                    ._decimal(
                        cobranca.saldo
                    )
                    + valor_multa
                )

                if (
                    MotorRegularidadeFinanceira
                    ._decimal(
                        cobranca.valor_pago
                    )
                    > 0
                ):
                    cobranca.estado = "parcial"
                else:
                    cobranca.estado = "pendente"

                multa = MultaPropina(
                    escola_id=escola_id,
                    aluno_id=aluno.id,
                    cobranca_id=cobranca.id,
                    parcela_id=parcela.id,
                    competencia=(
                        parcela.competencia
                    ),
                    tipo_multa=(
                        politica.tipo_multa
                    ),
                    base_calculo=(
                        MotorRegularidadeFinanceira
                        ._decimal(
                            parcela.valor_base
                        )
                    ),
                    valor_multa=valor_multa,
                    aplicada_por_id=(
                        getattr(
                            utilizador,
                            "id",
                            None,
                        )
                    ),
                )

                db.session.add(
                    multa
                )

                aplicadas += 1

            db.session.flush()

            if commit:
                db.session.commit()

            return {
                "sucesso": True,
                "aplicadas": aplicadas,
                "mensagem": (
                    f"{aplicadas} multa(s) "
                    "processada(s)."
                ),
            }

        except (
            IntegrityError,
            SQLAlchemyError,
        ):
            db.session.rollback()

            return {
                "sucesso": False,
                "aplicadas": 0,
                "mensagem": (
                    "Não foi possível processar "
                    "as multas."
                ),
            }

    @staticmethod
    def _destinatarios(aluno):
        return [
            {
                "tipo": "nucleo_familiar",
                "nome": aluno.nome_completo,
                "canal": "sistema",
                "contacto": None,
            }
        ]
    @staticmethod
    def gerar_notificacoes(
        *,
        escola_id,
        utilizador=None,
        aluno_ids=None,
        automatico=False,
        hoje=None,
        commit=True,
    ):
        hoje = (
            hoje
            or date.today()
        )

        politica = (
            MotorRegularidadeFinanceira
            .politica(
                escola_id=escola_id,
                criar=True,
            )
        )

        if (
            automatico
            and not politica
            .notificar_automaticamente
        ):
            return {
                "sucesso": True,
                "criadas": 0,
                "mensagem": (
                    "Notificação automática "
                    "desativada."
                ),
            }

        linhas = (
            MotorRegularidadeFinanceira
            ._parcelas_propina_em_atraso(
                escola_id=escola_id,
                hoje=hoje,
            )
        )

        ids = {
            int(item)
            for item
            in (
                aluno_ids
                or []
            )
            if str(
                item
            ).isdigit()
        }

        criadas = 0

        try:
            for (
                parcela,
                cobranca,
                aluno,
            ) in linhas:

                if (
                    ids
                    and aluno.id
                    not in ids
                ):
                    continue

                saldo = (
                    MotorRegularidadeFinanceira
                    ._decimal(
                        parcela.saldo
                    )
                )

                assunto = (
                    "Propina escolar "
                    "por regularizar"
                )

                mensagem = (
                    f"Informamos que a propina "
                    f"{parcela.competencia or ''} "
                    f"possui saldo por regularizar "
                    f"no valor de {saldo:,.2f} Kz. "
                    f"Solicitamos a regularização "
                    f"junto da escola."
                )

                for destino in (
                    MotorRegularidadeFinanceira
                    ._destinatarios(
                        aluno
                    )
                ):
                    contacto = (
                        destino[
                            "contacto"
                        ]
                        or "sem-contacto"
                    )

                    chave = (
                        f"{escola_id}:"
                        f"{parcela.id}:"
                        f"{destino['tipo']}:"
                        f"{destino['canal']}:"
                        f"{contacto}:"
                        f"{hoje.isoformat()}"
                    )

                    existente = (
                        db.session.execute(
                            db.select(
                                NotificacaoFinanceira
                            ).where(
                                NotificacaoFinanceira
                                .chave_idempotencia
                                == chave
                            )
                        )
                        .scalar_one_or_none()
                    )

                    if (
                        existente
                        is not None
                    ):
                        continue

                    notificacao = (
                        NotificacaoFinanceira(
                            escola_id=escola_id,
                            aluno_id=aluno.id,
                            cobranca_id=(
                                cobranca.id
                            ),
                            parcela_id=(
                                parcela.id
                            ),
                            competencia=(
                                parcela.competencia
                            ),
                            tipo=(
                                "propina_em_atraso"
                            ),
                            destinatario_tipo=(
                                destino[
                                    "tipo"
                                ]
                            ),
                            destinatario_nome=(
                                destino[
                                    "nome"
                                ]
                            ),
                            canal=(
                                destino[
                                    "canal"
                                ]
                            ),
                            contacto=(
                                destino[
                                    "contacto"
                                ]
                            ),
                            assunto=assunto,
                            mensagem=mensagem,
                            estado="pendente",
                            chave_idempotencia=(
                                chave
                            ),
                            solicitado_por_id=(
                                getattr(
                                    utilizador,
                                    "id",
                                    None,
                                )
                            ),
                        )
                    )

                    db.session.add(
                        notificacao
                    )

                    criadas += 1

            db.session.flush()

            if commit:
                db.session.commit()

            return {
                "sucesso": True,
                "criadas": criadas,
                "mensagem": (
                    f"{criadas} notificação(ões) "
                    "colocada(s) na fila."
                ),
            }

        except (
            IntegrityError,
            SQLAlchemyError,
        ):
            db.session.rollback()

            return {
                "sucesso": False,
                "criadas": 0,
                "mensagem": (
                    "Não foi possível gerar "
                    "as notificações."
                ),
            }

    @staticmethod
    def processar_escola(
        *,
        escola_id,
        utilizador=None,
        hoje=None,
        commit=True,
    ):
        hoje = (
            hoje
            or date.today()
        )

        multas = (
            MotorRegularidadeFinanceira
            .aplicar_multas(
                escola_id=escola_id,
                utilizador=utilizador,
                hoje=hoje,
                commit=False,
            )
        )

        if not multas["sucesso"]:
            db.session.rollback()
            return multas

        notificacoes = (
            MotorRegularidadeFinanceira
            .gerar_notificacoes(
                escola_id=escola_id,
                utilizador=utilizador,
                automatico=True,
                hoje=hoje,
                commit=False,
            )
        )

        if not notificacoes[
            "sucesso"
        ]:
            db.session.rollback()
            return notificacoes

        if commit:
            db.session.commit()

        return {
            "sucesso": True,
            "mensagem": (
                "Regularidade financeira "
                "processada."
            ),
            "multas": multas[
                "aplicadas"
            ],
            "notificacoes": (
                notificacoes[
                    "criadas"
                ]
            ),
        }

    @staticmethod
    def mapa(
        *,
        escola_id,
        hoje=None,
    ):
        hoje = (
            hoje
            or date.today()
        )

        linhas = (
            MotorRegularidadeFinanceira
            ._parcelas_propina_em_atraso(
                escola_id=escola_id,
                hoje=hoje,
            )
        )

        itens = []
        total = Decimal(
            "0.00"
        )
        alunos_ids = set()
        meses_encerrados = 0

        for (
            parcela,
            cobranca,
            aluno,
        ) in linhas:
            saldo = (
                MotorRegularidadeFinanceira
                ._decimal(
                    parcela.saldo
                )
            )

            total += saldo
            alunos_ids.add(
                aluno.id
            )

            mes_encerrado = (
                parcela.data_vencimento
                is not None
                and (
                    parcela.data_vencimento.year,
                    parcela.data_vencimento.month,
                )
                < (
                    hoje.year,
                    hoje.month,
                )
            )

            if mes_encerrado:
                meses_encerrados += 1

            ultima_notificacao = (
                db.session.execute(
                    db.select(
                        NotificacaoFinanceira
                    )
                    .where(
                        NotificacaoFinanceira.escola_id
                        == escola_id,
                        NotificacaoFinanceira.parcela_id
                        == parcela.id,
                    )
                    .order_by(
                        NotificacaoFinanceira
                        .criado_em
                        .desc()
                    )
                    .limit(1)
                )
                .scalar_one_or_none()
            )

            multa = (
                db.session.execute(
                    db.select(
                        MultaPropina
                    ).where(
                        MultaPropina.parcela_id
                        == parcela.id
                    )
                )
                .scalar_one_or_none()
            )

            itens.append(
                {
                    "aluno": aluno,
                    "cobranca": cobranca,
                    "parcela": parcela,
                    "saldo": saldo,
                    "multa": multa,
                    "dias_atraso": (
                        hoje
                        - parcela.data_vencimento
                    ).days,
                    "mes_encerrado": (
                        mes_encerrado
                    ),
                    "ultima_notificacao": (
                        ultima_notificacao
                    ),
                }
            )

        return {
            "itens": itens,
            "total_vencido": (
                total.quantize(
                    Decimal("0.01")
                )
            ),
            "total_alunos": len(
                alunos_ids
            ),
            "total_parcelas": len(
                itens
            ),
            "parcelas_meses_encerrados": (
                meses_encerrados
            ),
        }

    @staticmethod
    def regularidade_aluno(
        *,
        escola_id,
        aluno_id,
        hoje=None,
    ):
        linhas = (
            MotorRegularidadeFinanceira
            ._parcelas_propina_em_atraso(
                escola_id=escola_id,
                aluno_id=aluno_id,
                hoje=(
                    hoje
                    or date.today()
                ),
            )
        )

        saldo = sum(
            (
                MotorRegularidadeFinanceira
                ._decimal(
                    parcela.saldo
                )
                for (
                    parcela,
                    _,
                    __,
                )
                in linhas
            ),
            Decimal("0.00"),
        )

        return {
            "regular": (
                len(linhas)
                == 0
            ),
            "saldo_vencido": (
                saldo.quantize(
                    Decimal("0.01")
                )
            ),
            "parcelas_vencidas": len(
                linhas
            ),
            "competencias": [
                parcela.competencia
                for (
                    parcela,
                    _,
                    __,
                )
                in linhas
                if parcela.competencia
            ],
        }

    @staticmethod
    def verificar_documento(
        *,
        escola_id,
        aluno_id,
        tipo_documento,
    ):
        politica = (
            MotorRegularidadeFinanceira
            .politica(
                escola_id=escola_id,
                criar=True,
            )
        )

        regularidade = (
            MotorRegularidadeFinanceira
            .regularidade_aluno(
                escola_id=escola_id,
                aluno_id=aluno_id,
            )
        )

        mapa_bloqueio = {
            "boletim": (
                politica.bloquear_boletim
            ),
            "pauta": (
                politica.bloquear_pauta_portal
            ),
            "declaracao": (
                politica.bloquear_declaracao
            ),
            "certificado": (
                politica.bloquear_certificado
            ),
            "historico": (
                politica.bloquear_historico
            ),
        }

        politica_bloqueia = (
            mapa_bloqueio.get(
                tipo_documento,
                False,
            )
        )

        bloqueado = (
            politica_bloqueia
            and not regularidade[
                "regular"
            ]
        )

        return {
            "permitido": (
                not bloqueado
            ),
            "bloqueado": (
                bloqueado
            ),
            "regularidade": (
                regularidade
            ),
            "mensagem": (
                "Documento bloqueado para "
                "entrega enquanto existirem "
                "propinas vencidas."
                if bloqueado
                else "Documento disponível."
            ),
        }
