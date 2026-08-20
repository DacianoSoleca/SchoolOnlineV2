from calendar import monthrange
from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation

from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from app.extensions import db
from app.models import (
    ConsumoRecurso,
    LicencaEscola,
    MovimentoConsumoRecurso,
)


class ConsumoRecursosService:
    """
    Motor central de consumo de recursos.

    Este serviço não deve ser substituído por atualizações diretas
    nas tabelas de consumo.
    """

    @staticmethod
    def converter_decimal(valor):
        try:
            quantidade = Decimal(str(valor))
        except (
            TypeError,
            ValueError,
            InvalidOperation,
        ):
            raise ValueError(
                "A quantidade informada é inválida."
            )

        if quantidade <= 0:
            raise ValueError(
                "A quantidade deve ser maior do que zero."
            )

        return quantidade

    @staticmethod
    def calcular_periodo(
        *,
        periodicidade,
        licenca,
        referencia=None,
    ):
        referencia = referencia or datetime.utcnow()

        if periodicidade == "diaria":
            inicio = referencia.replace(
                hour=0,
                minute=0,
                second=0,
                microsecond=0,
            )

            fim = inicio + timedelta(days=1)

            return inicio, fim

        if periodicidade == "mensal":
            inicio = referencia.replace(
                day=1,
                hour=0,
                minute=0,
                second=0,
                microsecond=0,
            )

            ultimo_dia = monthrange(
                inicio.year,
                inicio.month,
            )[1]

            fim = inicio.replace(
                day=ultimo_dia,
                hour=23,
                minute=59,
                second=59,
                microsecond=999999,
            )

            return inicio, fim

        if periodicidade == "anual":
            inicio = referencia.replace(
                month=1,
                day=1,
                hour=0,
                minute=0,
                second=0,
                microsecond=0,
            )

            fim = inicio.replace(
                year=inicio.year + 1,
            )

            return inicio, fim

        return (
            licenca.data_inicio,
            licenca.data_fim,
        )

    @staticmethod
    def obter_configuracao_recurso(
        *,
        licenca,
        codigo_recurso,
    ):
        recursos = licenca.recursos_snapshot or {}

        configuracao = recursos.get(
            codigo_recurso
        )

        if configuracao is None:
            return None

        if isinstance(
            configuracao,
            dict,
        ):
            return configuracao

        return {
            "valor": configuracao,
            "tipo_controle": "quantidade_atual",
            "periodicidade": "assinatura",
            "unidade": "registos",
            "permite_excedente": False,
            "valor_excedente": None,
            "nome": codigo_recurso,
        }

    @staticmethod
    def obter_ou_criar_consumo(
        *,
        licenca,
        codigo_recurso,
        bloquear=False,
    ):
        configuracao = (
            ConsumoRecursosService.obter_configuracao_recurso(
                licenca=licenca,
                codigo_recurso=codigo_recurso,
            )
        )

        if configuracao is None:
            return {
                "sucesso": False,
                "mensagem": (
                    f"O recurso {codigo_recurso} não está disponível "
                    "na licença."
                ),
                "consumo": None,
            }

        tipo_controle = configuracao.get(
            "tipo_controle",
            "quantidade_atual",
        )

        if tipo_controle == "funcionalidade":
            return {
                "sucesso": False,
                "mensagem": (
                    "Recursos do tipo funcionalidade não possuem "
                    "contador de consumo."
                ),
                "consumo": None,
            }

        periodo_inicio, periodo_fim = (
            ConsumoRecursosService.calcular_periodo(
                periodicidade=configuracao.get(
                    "periodicidade",
                    "assinatura",
                ),
                licenca=licenca,
            )
        )

        consulta = db.select(
            ConsumoRecurso
        ).where(
            ConsumoRecurso.licenca_id == licenca.id,
            ConsumoRecurso.codigo_recurso == codigo_recurso,
            ConsumoRecurso.periodo_inicio == periodo_inicio,
        )

        if bloquear:
            consulta = consulta.with_for_update()

        consumo = db.session.execute(
            consulta
        ).scalar_one_or_none()

        if consumo is None:
            try:
                limite = Decimal(
                    str(
                        configuracao.get(
                            "valor",
                            0,
                        )
                    )
                )
            except (
                TypeError,
                ValueError,
                InvalidOperation,
            ):
                return {
                    "sucesso": False,
                    "mensagem": (
                        f"O limite do recurso {codigo_recurso} "
                        "é inválido."
                    ),
                    "consumo": None,
                }

            consumo = ConsumoRecurso(
                licenca_id=licenca.id,
                escola_id=licenca.escola_id,
                codigo_recurso=codigo_recurso,
                nome_recurso=configuracao.get(
                    "nome",
                    codigo_recurso,
                ),
                tipo_controle=tipo_controle,
                unidade=configuracao.get("unidade"),
                limite=limite,
                utilizado=Decimal("0"),
                reservado=Decimal("0"),
                permite_excedente=bool(
                    configuracao.get(
                        "permite_excedente",
                        False,
                    )
                ),
                valor_excedente=configuracao.get(
                    "valor_excedente"
                ),
                periodo_inicio=periodo_inicio,
                periodo_fim=periodo_fim,
                estado="ativo",
            )

            db.session.add(consumo)
            db.session.flush()

        return {
            "sucesso": True,
            "mensagem": None,
            "consumo": consumo,
        }

    @staticmethod
    def obter_licenca_valida(escola_id):
        licenca = db.session.execute(
            db.select(LicencaEscola)
            .where(
                LicencaEscola.escola_id == escola_id,
                LicencaEscola.estado.in_(
                    [
                        "ativa",
                        "carencia",
                    ]
                ),
            )
            .order_by(
                LicencaEscola.data_fim.desc()
            )
            .limit(1)
        ).scalar_one_or_none()

        if licenca is None:
            return {
                "sucesso": False,
                "mensagem": (
                    "A escola não possui uma licença com acesso ativo."
                ),
                "licenca": None,
            }

        return {
            "sucesso": True,
            "mensagem": None,
            "licenca": licenca,
        }

    @staticmethod
    def verificar_idempotencia(chave_idempotencia):
        if not chave_idempotencia:
            return None

        return db.session.execute(
            db.select(
                MovimentoConsumoRecurso
            ).where(
                MovimentoConsumoRecurso.chave_idempotencia
                == chave_idempotencia
            )
        ).scalar_one_or_none()

    @staticmethod
    def criar_movimento(
        *,
        consumo,
        operacao,
        quantidade,
        utilizado_antes,
        reservado_antes,
        utilizador_id=None,
        referencia_tipo=None,
        referencia_id=None,
        chave_idempotencia=None,
        descricao=None,
        dados_adicionais=None,
    ):
        movimento = MovimentoConsumoRecurso(
            consumo_id=consumo.id,
            licenca_id=consumo.licenca_id,
            escola_id=consumo.escola_id,
            utilizador_id=utilizador_id,
            codigo_recurso=consumo.codigo_recurso,
            operacao=operacao,
            quantidade=quantidade,
            utilizado_antes=utilizado_antes,
            utilizado_depois=consumo.utilizado,
            reservado_antes=reservado_antes,
            reservado_depois=consumo.reservado,
            referencia_tipo=referencia_tipo,
            referencia_id=(
                str(referencia_id)
                if referencia_id is not None
                else None
            ),
            chave_idempotencia=chave_idempotencia,
            descricao=descricao,
            dados_adicionais=dados_adicionais,
        )

        db.session.add(movimento)

        return movimento

    @staticmethod
    def consumir(
        *,
        escola_id,
        codigo_recurso,
        quantidade=1,
        utilizador_id=None,
        referencia_tipo=None,
        referencia_id=None,
        chave_idempotencia=None,
        descricao=None,
        commit=True,
    ):
        """
        Consome imediatamente uma quantidade do recurso.
        """

        try:
            quantidade = (
                ConsumoRecursosService.converter_decimal(
                    quantidade
                )
            )

            movimento_existente = (
                ConsumoRecursosService.verificar_idempotencia(
                    chave_idempotencia
                )
            )

            if movimento_existente is not None:
                return {
                    "sucesso": True,
                    "mensagem": (
                        "A operação já tinha sido processada."
                    ),
                    "movimento": movimento_existente,
                    "consumo": movimento_existente.consumo,
                    "idempotente": True,
                }

            resultado_licenca = (
                ConsumoRecursosService.obter_licenca_valida(
                    escola_id
                )
            )

            if not resultado_licenca["sucesso"]:
                return resultado_licenca

            resultado_consumo = (
                ConsumoRecursosService.obter_ou_criar_consumo(
                    licenca=resultado_licenca["licenca"],
                    codigo_recurso=codigo_recurso,
                    bloquear=True,
                )
            )

            if not resultado_consumo["sucesso"]:
                return resultado_consumo

            consumo = resultado_consumo["consumo"]

            utilizado_antes = Decimal(
                consumo.utilizado or 0
            )

            reservado_antes = Decimal(
                consumo.reservado or 0
            )

            total_futuro = (
                utilizado_antes
                + reservado_antes
                + quantidade
            )

            if (
                not consumo.permite_excedente
                and total_futuro
                > Decimal(consumo.limite or 0)
            ):
                return {
                    "sucesso": False,
                    "mensagem": (
                        f"O limite do recurso "
                        f"{consumo.nome_recurso or codigo_recurso} "
                        f"foi atingido. Limite: {consumo.limite}; "
                        f"utilizado: {consumo.utilizado}; "
                        f"reservado: {consumo.reservado}."
                    ),
                    "consumo": consumo,
                }

            consumo.utilizado = (
                utilizado_antes + quantidade
            )

            consumo.versao += 1

            movimento = (
                ConsumoRecursosService.criar_movimento(
                    consumo=consumo,
                    operacao="CONSUMIR",
                    quantidade=quantidade,
                    utilizado_antes=utilizado_antes,
                    reservado_antes=reservado_antes,
                    utilizador_id=utilizador_id,
                    referencia_tipo=referencia_tipo,
                    referencia_id=referencia_id,
                    chave_idempotencia=chave_idempotencia,
                    descricao=descricao,
                )
            )

            if commit:
                db.session.commit()
            else:
                db.session.flush()

            return {
                "sucesso": True,
                "mensagem": "Recurso consumido com sucesso.",
                "consumo": consumo,
                "movimento": movimento,
                "idempotente": False,
            }

        except IntegrityError:
            db.session.rollback()

            return {
                "sucesso": False,
                "mensagem": (
                    "A operação de consumo já foi processada "
                    "ou possui dados duplicados."
                ),
            }

        except (
            ValueError,
            SQLAlchemyError,
        ) as erro:
            db.session.rollback()

            return {
                "sucesso": False,
                "mensagem": str(erro),
            }

    @staticmethod
    def libertar(
        *,
        escola_id,
        codigo_recurso,
        quantidade=1,
        utilizador_id=None,
        referencia_tipo=None,
        referencia_id=None,
        chave_idempotencia=None,
        descricao=None,
        commit=True,
    ):
        """
        Liberta consumo anteriormente registado.

        Exemplo: aluno arquivado ou funcionário desativado.
        """

        try:
            quantidade = (
                ConsumoRecursosService.converter_decimal(
                    quantidade
                )
            )

            movimento_existente = (
                ConsumoRecursosService.verificar_idempotencia(
                    chave_idempotencia
                )
            )

            if movimento_existente is not None:
                return {
                    "sucesso": True,
                    "mensagem": (
                        "A operação já tinha sido processada."
                    ),
                    "movimento": movimento_existente,
                    "consumo": movimento_existente.consumo,
                    "idempotente": True,
                }

            resultado_licenca = (
                ConsumoRecursosService.obter_licenca_valida(
                    escola_id
                )
            )

            if not resultado_licenca["sucesso"]:
                return resultado_licenca

            resultado_consumo = (
                ConsumoRecursosService.obter_ou_criar_consumo(
                    licenca=resultado_licenca["licenca"],
                    codigo_recurso=codigo_recurso,
                    bloquear=True,
                )
            )

            if not resultado_consumo["sucesso"]:
                return resultado_consumo

            consumo = resultado_consumo["consumo"]

            utilizado_antes = Decimal(
                consumo.utilizado or 0
            )

            reservado_antes = Decimal(
                consumo.reservado or 0
            )

            consumo.utilizado = max(
                utilizado_antes - quantidade,
                Decimal("0"),
            )

            consumo.versao += 1

            movimento = (
                ConsumoRecursosService.criar_movimento(
                    consumo=consumo,
                    operacao="LIBERTAR",
                    quantidade=quantidade,
                    utilizado_antes=utilizado_antes,
                    reservado_antes=reservado_antes,
                    utilizador_id=utilizador_id,
                    referencia_tipo=referencia_tipo,
                    referencia_id=referencia_id,
                    chave_idempotencia=chave_idempotencia,
                    descricao=descricao,
                )
            )

            if commit:
                db.session.commit()
            else:
                db.session.flush()

            return {
                "sucesso": True,
                "mensagem": "Recurso libertado com sucesso.",
                "consumo": consumo,
                "movimento": movimento,
                "idempotente": False,
            }

        except (
            ValueError,
            SQLAlchemyError,
        ) as erro:
            db.session.rollback()

            return {
                "sucesso": False,
                "mensagem": str(erro),
            }

    @staticmethod
    def reservar(
        *,
        escola_id,
        codigo_recurso,
        quantidade=1,
        utilizador_id=None,
        referencia_tipo=None,
        referencia_id=None,
        chave_idempotencia=None,
        descricao=None,
        commit=True,
    ):
        """
        Reserva capacidade antes da conclusão de uma operação.

        Exemplo: reservar uma vaga enquanto uma matrícula
        está a ser finalizada.
        """

        try:
            quantidade = (
                ConsumoRecursosService.converter_decimal(
                    quantidade
                )
            )

            movimento_existente = (
                ConsumoRecursosService.verificar_idempotencia(
                    chave_idempotencia
                )
            )

            if movimento_existente is not None:
                return {
                    "sucesso": True,
                    "mensagem": (
                        "A operação já tinha sido processada."
                    ),
                    "movimento": movimento_existente,
                    "consumo": movimento_existente.consumo,
                    "idempotente": True,
                }

            resultado_licenca = (
                ConsumoRecursosService.obter_licenca_valida(
                    escola_id
                )
            )

            if not resultado_licenca["sucesso"]:
                return resultado_licenca

            resultado_consumo = (
                ConsumoRecursosService.obter_ou_criar_consumo(
                    licenca=resultado_licenca["licenca"],
                    codigo_recurso=codigo_recurso,
                    bloquear=True,
                )
            )

            if not resultado_consumo["sucesso"]:
                return resultado_consumo

            consumo = resultado_consumo["consumo"]

            utilizado_antes = Decimal(
                consumo.utilizado or 0
            )

            reservado_antes = Decimal(
                consumo.reservado or 0
            )

            total_futuro = (
                utilizado_antes
                + reservado_antes
                + quantidade
            )

            if (
                not consumo.permite_excedente
                and total_futuro
                > Decimal(consumo.limite or 0)
            ):
                return {
                    "sucesso": False,
                    "mensagem": (
                        f"Não existe capacidade disponível para "
                        f"{consumo.nome_recurso or codigo_recurso}."
                    ),
                    "consumo": consumo,
                }

            consumo.reservado = (
                reservado_antes + quantidade
            )

            consumo.versao += 1

            movimento = (
                ConsumoRecursosService.criar_movimento(
                    consumo=consumo,
                    operacao="RESERVAR",
                    quantidade=quantidade,
                    utilizado_antes=utilizado_antes,
                    reservado_antes=reservado_antes,
                    utilizador_id=utilizador_id,
                    referencia_tipo=referencia_tipo,
                    referencia_id=referencia_id,
                    chave_idempotencia=chave_idempotencia,
                    descricao=descricao,
                )
            )

            if commit:
                db.session.commit()
            else:
                db.session.flush()

            return {
                "sucesso": True,
                "mensagem": "Capacidade reservada com sucesso.",
                "consumo": consumo,
                "movimento": movimento,
                "idempotente": False,
            }

        except (
            ValueError,
            SQLAlchemyError,
        ) as erro:
            db.session.rollback()

            return {
                "sucesso": False,
                "mensagem": str(erro),
            }

    @staticmethod
    def confirmar_reserva(
        *,
        consumo_id,
        quantidade,
        utilizador_id=None,
        referencia_tipo=None,
        referencia_id=None,
        chave_idempotencia=None,
        descricao=None,
        commit=True,
    ):
        """
        Transforma uma reserva em consumo efetivo.
        """

        try:
            quantidade = (
                ConsumoRecursosService.converter_decimal(
                    quantidade
                )
            )

            movimento_existente = (
                ConsumoRecursosService.verificar_idempotencia(
                    chave_idempotencia
                )
            )

            if movimento_existente is not None:
                return {
                    "sucesso": True,
                    "mensagem": (
                        "A operação já tinha sido processada."
                    ),
                    "movimento": movimento_existente,
                    "consumo": movimento_existente.consumo,
                    "idempotente": True,
                }

            consumo = db.session.execute(
                db.select(ConsumoRecurso)
                .where(
                    ConsumoRecurso.id == consumo_id
                )
                .with_for_update()
            ).scalar_one_or_none()

            if consumo is None:
                return {
                    "sucesso": False,
                    "mensagem": "Registo de consumo não encontrado.",
                }

            utilizado_antes = Decimal(
                consumo.utilizado or 0
            )

            reservado_antes = Decimal(
                consumo.reservado or 0
            )

            if quantidade > reservado_antes:
                return {
                    "sucesso": False,
                    "mensagem": (
                        "A quantidade a confirmar é superior "
                        "à quantidade reservada."
                    ),
                }

            consumo.reservado = (
                reservado_antes - quantidade
            )

            consumo.utilizado = (
                utilizado_antes + quantidade
            )

            consumo.versao += 1

            movimento = (
                ConsumoRecursosService.criar_movimento(
                    consumo=consumo,
                    operacao="CONFIRMAR_RESERVA",
                    quantidade=quantidade,
                    utilizado_antes=utilizado_antes,
                    reservado_antes=reservado_antes,
                    utilizador_id=utilizador_id,
                    referencia_tipo=referencia_tipo,
                    referencia_id=referencia_id,
                    chave_idempotencia=chave_idempotencia,
                    descricao=descricao,
                )
            )

            if commit:
                db.session.commit()
            else:
                db.session.flush()

            return {
                "sucesso": True,
                "mensagem": "Reserva confirmada com sucesso.",
                "consumo": consumo,
                "movimento": movimento,
                "idempotente": False,
            }

        except (
            ValueError,
            SQLAlchemyError,
        ) as erro:
            db.session.rollback()

            return {
                "sucesso": False,
                "mensagem": str(erro),
            }

    @staticmethod
    def cancelar_reserva(
        *,
        consumo_id,
        quantidade,
        utilizador_id=None,
        referencia_tipo=None,
        referencia_id=None,
        chave_idempotencia=None,
        descricao=None,
        commit=True,
    ):
        """
        Cancela uma reserva sem gerar consumo efetivo.
        """

        try:
            quantidade = (
                ConsumoRecursosService.converter_decimal(
                    quantidade
                )
            )

            movimento_existente = (
                ConsumoRecursosService.verificar_idempotencia(
                    chave_idempotencia
                )
            )

            if movimento_existente is not None:
                return {
                    "sucesso": True,
                    "mensagem": (
                        "A operação já tinha sido processada."
                    ),
                    "movimento": movimento_existente,
                    "consumo": movimento_existente.consumo,
                    "idempotente": True,
                }

            consumo = db.session.execute(
                db.select(ConsumoRecurso)
                .where(
                    ConsumoRecurso.id == consumo_id
                )
                .with_for_update()
            ).scalar_one_or_none()

            if consumo is None:
                return {
                    "sucesso": False,
                    "mensagem": "Registo de consumo não encontrado.",
                }

            utilizado_antes = Decimal(
                consumo.utilizado or 0
            )

            reservado_antes = Decimal(
                consumo.reservado or 0
            )

            if quantidade > reservado_antes:
                return {
                    "sucesso": False,
                    "mensagem": (
                        "A quantidade a cancelar é superior "
                        "à quantidade reservada."
                    ),
                }

            consumo.reservado = (
                reservado_antes - quantidade
            )

            consumo.versao += 1

            movimento = (
                ConsumoRecursosService.criar_movimento(
                    consumo=consumo,
                    operacao="CANCELAR_RESERVA",
                    quantidade=quantidade,
                    utilizado_antes=utilizado_antes,
                    reservado_antes=reservado_antes,
                    utilizador_id=utilizador_id,
                    referencia_tipo=referencia_tipo,
                    referencia_id=referencia_id,
                    chave_idempotencia=chave_idempotencia,
                    descricao=descricao,
                )
            )

            if commit:
                db.session.commit()
            else:
                db.session.flush()

            return {
                "sucesso": True,
                "mensagem": "Reserva cancelada com sucesso.",
                "consumo": consumo,
                "movimento": movimento,
                "idempotente": False,
            }

        except (
            ValueError,
            SQLAlchemyError,
        ) as erro:
            db.session.rollback()

            return {
                "sucesso": False,
                "mensagem": str(erro),
            }

    @staticmethod
    def obter_resumo_escola(escola_id):
        """
        Obtém o resumo de utilização de todos os recursos da escola.
        """

        resultado_licenca = (
            ConsumoRecursosService.obter_licenca_valida(
                escola_id
            )
        )

        if not resultado_licenca["sucesso"]:
            return resultado_licenca

        licenca = resultado_licenca["licenca"]

        consumos = db.session.execute(
            db.select(ConsumoRecurso)
            .where(
                ConsumoRecurso.licenca_id == licenca.id,
                ConsumoRecurso.estado == "ativo",
            )
            .order_by(
                ConsumoRecurso.codigo_recurso.asc()
            )
        ).scalars().all()

        return {
            "sucesso": True,
            "licenca": licenca,
            "consumos": consumos,
        }