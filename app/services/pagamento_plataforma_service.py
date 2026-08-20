from datetime import datetime
from decimal import Decimal, InvalidOperation
from uuid import uuid4

from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from app.extensions import db
from app.models import (
    AdesaoPlataforma,
    LicencaEscola,
    PagamentoPlataforma,
)
from app.services.auditoria_service import AuditoriaService


class PagamentoPlataformaService:
    """
    Motor financeiro responsável pelos pagamentos da plataforma.

    Nenhuma rota deve alterar diretamente a tabela
    pagamentos_plataforma.
    """

    ESTADOS_FINAIS = {
        "confirmado",
        "rejeitado",
        "estornado",
    }

    @staticmethod
    def validar_superadmin(superadmin):
        if superadmin is None:
            return {
                "sucesso": False,
                "mensagem": "SuperAdmin não informado.",
            }

        if not getattr(
            superadmin,
            "is_authenticated",
            False,
        ):
            return {
                "sucesso": False,
                "mensagem": (
                    "O utilizador responsável não está autenticado."
                ),
            }

        if not superadmin.e_superadmin:
            return {
                "sucesso": False,
                "mensagem": (
                    "Apenas um SuperAdmin pode gerir pagamentos "
                    "da plataforma."
                ),
            }

        if not superadmin.is_active:
            return {
                "sucesso": False,
                "mensagem": (
                    "O SuperAdmin encontra-se inativo ou bloqueado."
                ),
            }

        return {
            "sucesso": True,
        }

    @staticmethod
    def normalizar_texto(valor):
        if valor is None:
            return None

        valor = str(valor).strip()

        return valor or None

    @staticmethod
    def converter_decimal(
        valor,
        *,
        campo="valor",
    ):
        try:
            convertido = Decimal(
                str(valor)
            ).quantize(
                Decimal("0.01")
            )

        except (
            TypeError,
            ValueError,
            InvalidOperation,
        ):
            raise ValueError(
                f"O campo {campo} possui um valor inválido."
            )

        if convertido <= 0:
            raise ValueError(
                f"O campo {campo} deve ser maior do que zero."
            )

        return convertido

    @staticmethod
    def gerar_referencia():
        agora = datetime.utcnow().strftime(
            "%Y%m%d%H%M%S"
        )

        token = uuid4().hex[:10].upper()

        return f"PG-{agora}-{token}"

    @staticmethod
    def obter_pagamento(
        pagamento_id,
        *,
        bloquear=False,
    ):
        consulta = db.select(
            PagamentoPlataforma
        ).where(
            PagamentoPlataforma.id
            == pagamento_id
        )

        if bloquear:
            consulta = consulta.with_for_update()

        return db.session.execute(
            consulta
        ).scalar_one_or_none()

    @staticmethod
    def registar_pagamento(
        *,
        superadmin,
        adesao_id,
        valor,
        metodo,
        moeda=None,
        referencia_externa=None,
        comprovativo=None,
        observacoes=None,
        pago_em=None,
        commit=True,
    ):
        """
        Regista um pagamento pendente para uma adesão.

        O pagamento ainda precisa ser confirmado pelo SuperAdmin.
        """

        validacao = (
            PagamentoPlataformaService.validar_superadmin(
                superadmin
            )
        )

        if not validacao["sucesso"]:
            return validacao

        try:
            valor = (
                PagamentoPlataformaService.converter_decimal(
                    valor
                )
            )

            metodo = (
                PagamentoPlataformaService.normalizar_texto(
                    metodo
                )
            )

            moeda = (
                PagamentoPlataformaService.normalizar_texto(
                    moeda
                )
            )

            referencia_externa = (
                PagamentoPlataformaService.normalizar_texto(
                    referencia_externa
                )
            )

            comprovativo = (
                PagamentoPlataformaService.normalizar_texto(
                    comprovativo
                )
            )

            observacoes = (
                PagamentoPlataformaService.normalizar_texto(
                    observacoes
                )
            )

            if not metodo:
                return {
                    "sucesso": False,
                    "mensagem": (
                        "Informe o método de pagamento."
                    ),
                }

            adesao = db.session.execute(
                db.select(AdesaoPlataforma)
                .where(
                    AdesaoPlataforma.id
                    == adesao_id
                )
                .with_for_update()
            ).scalar_one_or_none()

            if adesao is None:
                return {
                    "sucesso": False,
                    "mensagem": (
                        "A adesão informada não foi encontrada."
                    ),
                }

            if adesao.estado in {
                "ativado",
                "cancelado",
            }:
                return {
                    "sucesso": False,
                    "mensagem": (
                        "A adesão não permite o registo "
                        "de novos pagamentos."
                    ),
                }

            pagamento_confirmado = db.session.execute(
                db.select(
                    PagamentoPlataforma.id
                ).where(
                    PagamentoPlataforma.adesao_id
                    == adesao.id,
                    PagamentoPlataforma.estado
                    == "confirmado",
                )
            ).scalar_one_or_none()

            if pagamento_confirmado is not None:
                return {
                    "sucesso": False,
                    "mensagem": (
                        "A adesão já possui um pagamento confirmado."
                    ),
                }

            if referencia_externa:
                referencia_existente = db.session.execute(
                    db.select(
                        PagamentoPlataforma.id
                    ).where(
                        PagamentoPlataforma.referencia_externa
                        == referencia_externa
                    )
                ).scalar_one_or_none()

                if referencia_existente is not None:
                    return {
                        "sucesso": False,
                        "mensagem": (
                            "A referência externa já foi utilizada."
                        ),
                    }

            referencia = (
                PagamentoPlataformaService.gerar_referencia()
            )

            pagamento = PagamentoPlataforma(
                adesao_id=adesao.id,
                plano_id=adesao.plano_id,
                referencia=referencia,
                referencia_externa=referencia_externa,
                valor=valor,
                moeda=(
                    moeda
                    or adesao.moeda
                    or "AOA"
                ),
                metodo=metodo.lower(),
                comprovativo=comprovativo,
                estado="pendente",
                observacoes=observacoes,
                pago_em=(
                    pago_em
                    or datetime.utcnow()
                ),
            )

            db.session.add(pagamento)

            adesao.estado = (
                "aguardando_pagamento"
            )

            db.session.flush()

            AuditoriaService.registar(
                utilizador=superadmin,
                escola_id=None,
                acao="REGISTAR_PAGAMENTO_PLATAFORMA",
                modulo="FINANCEIRO_PLATAFORMA",
                entidade="PagamentoPlataforma",
                entidade_id=pagamento.id,
                descricao=(
                    f"Pagamento {pagamento.referencia} "
                    f"registado para a adesão {adesao.id}."
                ),
                dados_novos={
                    "pagamento_id": pagamento.id,
                    "adesao_id": adesao.id,
                    "plano_id": adesao.plano_id,
                    "referencia": pagamento.referencia,
                    "referencia_externa": (
                        pagamento.referencia_externa
                    ),
                    "valor": str(pagamento.valor),
                    "moeda": pagamento.moeda,
                    "metodo": pagamento.metodo,
                    "estado": pagamento.estado,
                },
                sucesso=True,
            )

            if commit:
                db.session.commit()
            else:
                db.session.flush()

            return {
                "sucesso": True,
                "mensagem": (
                    "Pagamento registado com sucesso."
                ),
                "pagamento": pagamento,
                "pagamento_id": pagamento.id,
                "referencia": pagamento.referencia,
            }

        except ValueError as erro:
            db.session.rollback()

            return {
                "sucesso": False,
                "mensagem": str(erro),
            }

        except IntegrityError:
            db.session.rollback()

            return {
                "sucesso": False,
                "mensagem": (
                    "Não foi possível registar o pagamento "
                    "devido a dados duplicados."
                ),
            }

        except SQLAlchemyError:
            db.session.rollback()

            return {
                "sucesso": False,
                "mensagem": (
                    "Ocorreu um erro de base de dados ao "
                    "registar o pagamento."
                ),
            }

        except Exception:
            db.session.rollback()

            return {
                "sucesso": False,
                "mensagem": (
                    "Ocorreu um erro inesperado ao "
                    "registar o pagamento."
                ),
            }

    @staticmethod
    def confirmar_pagamento(
        *,
        superadmin,
        pagamento_id,
        observacoes=None,
        commit=True,
    ):
        """
        Confirma um pagamento pendente.

        Após a confirmação, a adesão passa para o estado `pago`.
        """

        validacao = (
            PagamentoPlataformaService.validar_superadmin(
                superadmin
            )
        )

        if not validacao["sucesso"]:
            return validacao

        try:
            pagamento = (
                PagamentoPlataformaService.obter_pagamento(
                    pagamento_id,
                    bloquear=True,
                )
            )

            if pagamento is None:
                return {
                    "sucesso": False,
                    "mensagem": (
                        "Pagamento não encontrado."
                    ),
                }

            if pagamento.estado == "confirmado":
                return {
                    "sucesso": True,
                    "mensagem": (
                        "O pagamento já estava confirmado."
                    ),
                    "pagamento": pagamento,
                    "idempotente": True,
                }

            if pagamento.estado in {
                "rejeitado",
                "estornado",
            }:
                return {
                    "sucesso": False,
                    "mensagem": (
                        "O pagamento não pode ser confirmado "
                        f"porque está {pagamento.estado}."
                    ),
                }

            adesao = db.session.execute(
                db.select(AdesaoPlataforma)
                .where(
                    AdesaoPlataforma.id
                    == pagamento.adesao_id
                )
                .with_for_update()
            ).scalar_one_or_none()

            if adesao is None:
                return {
                    "sucesso": False,
                    "mensagem": (
                        "A adesão associada não foi encontrada."
                    ),
                }

            if adesao.estado in {
                "ativado",
                "cancelado",
            }:
                return {
                    "sucesso": False,
                    "mensagem": (
                        "A adesão não permite a confirmação "
                        "deste pagamento."
                    ),
                }

            if pagamento.plano_id != adesao.plano_id:
                return {
                    "sucesso": False,
                    "mensagem": (
                        "O pagamento e a adesão possuem "
                        "planos diferentes."
                    ),
                }

            valor_contratado = Decimal(
                adesao.valor_contratado
            )

            valor_pago = Decimal(
                pagamento.valor
            )

            if valor_pago < valor_contratado:
                return {
                    "sucesso": False,
                    "mensagem": (
                        "O valor pago é inferior ao valor "
                        "contratado na adesão."
                    ),
                    "valor_contratado": (
                        str(valor_contratado)
                    ),
                    "valor_pago": str(valor_pago),
                }

            observacoes = (
                PagamentoPlataformaService.normalizar_texto(
                    observacoes
                )
            )

            pagamento.estado = "confirmado"
            pagamento.confirmado_por_id = (
                superadmin.id
            )
            pagamento.confirmado_em = (
                datetime.utcnow()
            )

            if observacoes:
                pagamento.observacoes = observacoes

            adesao.estado = "pago"
            adesao.pagamento_confirmado_em = (
                pagamento.confirmado_em
            )

            AuditoriaService.registar(
                utilizador=superadmin,
                escola_id=None,
                acao="CONFIRMAR_PAGAMENTO_PLATAFORMA",
                modulo="FINANCEIRO_PLATAFORMA",
                entidade="PagamentoPlataforma",
                entidade_id=pagamento.id,
                descricao=(
                    f"Pagamento {pagamento.referencia} "
                    f"confirmado para a adesão {adesao.id}."
                ),
                dados_anteriores={
                    "estado_pagamento": "pendente",
                    "estado_adesao": (
                        "aguardando_pagamento"
                    ),
                },
                dados_novos={
                    "estado_pagamento": "confirmado",
                    "estado_adesao": "pago",
                    "confirmado_por_id": (
                        superadmin.id
                    ),
                    "confirmado_em": (
                        pagamento.confirmado_em.isoformat()
                    ),
                },
                sucesso=True,
            )

            if commit:
                db.session.commit()
            else:
                db.session.flush()

            return {
                "sucesso": True,
                "mensagem": (
                    "Pagamento confirmado com sucesso."
                ),
                "pagamento": pagamento,
                "adesao": adesao,
                "idempotente": False,
            }

        except SQLAlchemyError:
            db.session.rollback()

            return {
                "sucesso": False,
                "mensagem": (
                    "Ocorreu um erro de base de dados ao "
                    "confirmar o pagamento."
                ),
            }

        except Exception:
            db.session.rollback()

            return {
                "sucesso": False,
                "mensagem": (
                    "Ocorreu um erro inesperado ao "
                    "confirmar o pagamento."
                ),
            }

    @staticmethod
    def rejeitar_pagamento(
        *,
        superadmin,
        pagamento_id,
        motivo,
        commit=True,
    ):
        """
        Rejeita um pagamento pendente.
        """

        validacao = (
            PagamentoPlataformaService.validar_superadmin(
                superadmin
            )
        )

        if not validacao["sucesso"]:
            return validacao

        motivo = (
            PagamentoPlataformaService.normalizar_texto(
                motivo
            )
        )

        if not motivo:
            return {
                "sucesso": False,
                "mensagem": (
                    "Informe o motivo da rejeição."
                ),
            }

        try:
            pagamento = (
                PagamentoPlataformaService.obter_pagamento(
                    pagamento_id,
                    bloquear=True,
                )
            )

            if pagamento is None:
                return {
                    "sucesso": False,
                    "mensagem": (
                        "Pagamento não encontrado."
                    ),
                }

            if pagamento.estado == "rejeitado":
                return {
                    "sucesso": True,
                    "mensagem": (
                        "O pagamento já estava rejeitado."
                    ),
                    "pagamento": pagamento,
                    "idempotente": True,
                }

            if pagamento.estado != "pendente":
                return {
                    "sucesso": False,
                    "mensagem": (
                        "Apenas pagamentos pendentes podem "
                        "ser rejeitados."
                    ),
                }

            adesao = pagamento.adesao

            pagamento.estado = "rejeitado"
            pagamento.rejeitado_em = (
                datetime.utcnow()
            )
            pagamento.observacoes = motivo

            if adesao and adesao.estado != "cancelado":
                adesao.estado = (
                    "aguardando_pagamento"
                )

            AuditoriaService.registar(
                utilizador=superadmin,
                escola_id=None,
                acao="REJEITAR_PAGAMENTO_PLATAFORMA",
                modulo="FINANCEIRO_PLATAFORMA",
                entidade="PagamentoPlataforma",
                entidade_id=pagamento.id,
                descricao=(
                    f"Pagamento {pagamento.referencia} rejeitado."
                ),
                dados_anteriores={
                    "estado": "pendente",
                },
                dados_novos={
                    "estado": "rejeitado",
                    "motivo": motivo,
                    "rejeitado_em": (
                        pagamento.rejeitado_em.isoformat()
                    ),
                },
                sucesso=True,
            )

            if commit:
                db.session.commit()
            else:
                db.session.flush()

            return {
                "sucesso": True,
                "mensagem": (
                    "Pagamento rejeitado com sucesso."
                ),
                "pagamento": pagamento,
                "idempotente": False,
            }

        except SQLAlchemyError:
            db.session.rollback()

            return {
                "sucesso": False,
                "mensagem": (
                    "Não foi possível rejeitar o pagamento."
                ),
            }

    @staticmethod
    def estornar_pagamento(
        *,
        superadmin,
        pagamento_id,
        motivo,
        commit=True,
    ):
        """
        Estorna um pagamento confirmado.

        Se já existir uma licença relacionada, ela será suspensa.
        """

        validacao = (
            PagamentoPlataformaService.validar_superadmin(
                superadmin
            )
        )

        if not validacao["sucesso"]:
            return validacao

        motivo = (
            PagamentoPlataformaService.normalizar_texto(
                motivo
            )
        )

        if not motivo:
            return {
                "sucesso": False,
                "mensagem": (
                    "Informe o motivo do estorno."
                ),
            }

        try:
            pagamento = (
                PagamentoPlataformaService.obter_pagamento(
                    pagamento_id,
                    bloquear=True,
                )
            )

            if pagamento is None:
                return {
                    "sucesso": False,
                    "mensagem": (
                        "Pagamento não encontrado."
                    ),
                }

            if pagamento.estado == "estornado":
                return {
                    "sucesso": True,
                    "mensagem": (
                        "O pagamento já estava estornado."
                    ),
                    "pagamento": pagamento,
                    "idempotente": True,
                }

            if pagamento.estado != "confirmado":
                return {
                    "sucesso": False,
                    "mensagem": (
                        "Apenas pagamentos confirmados podem "
                        "ser estornados."
                    ),
                }

            licencas = db.session.execute(
                db.select(LicencaEscola)
                .where(
                    LicencaEscola.pagamento_id
                    == pagamento.id,
                    LicencaEscola.estado.notin_(
                        [
                            "cancelada",
                            "suspensa",
                        ]
                    ),
                )
                .with_for_update()
            ).scalars().all()

            agora = datetime.utcnow()

            for licenca in licencas:
                licenca.estado = "suspensa"
                licenca.suspensa_em = agora
                licenca.motivo_bloqueio = (
                    "Pagamento estornado: "
                    f"{motivo}"
                )

            pagamento.estado = "estornado"
            pagamento.estornado_em = agora
            pagamento.observacoes = motivo

            AuditoriaService.registar(
                utilizador=superadmin,
                escola_id=(
                    licencas[0].escola_id
                    if licencas
                    else None
                ),
                acao="ESTORNAR_PAGAMENTO_PLATAFORMA",
                modulo="FINANCEIRO_PLATAFORMA",
                entidade="PagamentoPlataforma",
                entidade_id=pagamento.id,
                descricao=(
                    f"Pagamento {pagamento.referencia} estornado."
                ),
                dados_anteriores={
                    "estado": "confirmado",
                },
                dados_novos={
                    "estado": "estornado",
                    "motivo": motivo,
                    "licencas_suspensas": [
                        licenca.id
                        for licenca in licencas
                    ],
                },
                sucesso=True,
            )

            if commit:
                db.session.commit()
            else:
                db.session.flush()

            return {
                "sucesso": True,
                "mensagem": (
                    "Pagamento estornado com sucesso."
                ),
                "pagamento": pagamento,
                "licencas_suspensas": licencas,
                "idempotente": False,
            }

        except SQLAlchemyError:
            db.session.rollback()

            return {
                "sucesso": False,
                "mensagem": (
                    "Não foi possível estornar o pagamento."
                ),
            }