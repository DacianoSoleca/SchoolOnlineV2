from datetime import datetime, timedelta

from flask import current_app
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from app.extensions import db
from app.models import (
    AdesaoPlataforma,
    AssinaturaEscola,
    Escola,
    HistoricoAssinatura,
    PagamentoPlataforma,
    Perfil,
    Utilizador,
)

from app.services.auditoria_service import AuditoriaService
from app.services.licenca_service import LicencaService
from app.services.onboarding_service import OnboardingService


class AssinaturaService:
    """
    Motor responsável pela criação, renovação e ativação
    das assinaturas escolares.

    A ativação inicial é transacional:

    Escola
    + Perfil Diretor
    + Diretor
    + Assinatura
    + Licença
    + Onboarding
    + Auditoria
    = um único commit.
    """

    CODIGO_PERFIL_DIRETOR = "DIRETOR"

    # =========================================================
    # VALIDAÇÕES
    # =========================================================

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
                    "O utilizador responsável não está "
                    "autenticado."
                ),
            }

        if not superadmin.e_superadmin:
            return {
                "sucesso": False,
                "mensagem": (
                    "Apenas um SuperAdmin pode gerir "
                    "assinaturas."
                ),
            }

        if not superadmin.is_active:
            return {
                "sucesso": False,
                "mensagem": (
                    "O SuperAdmin encontra-se inativo "
                    "ou bloqueado."
                ),
            }

        return {
            "sucesso": True,
        }

    # =========================================================
    # PAGAMENTOS
    # =========================================================

    @staticmethod
    def obter_pagamento_confirmado_adesao(
        adesao_id,
        *,
        bloquear=False,
    ):

        consulta = (
            db.select(PagamentoPlataforma)
            .where(
                PagamentoPlataforma.adesao_id
                == adesao_id,
                PagamentoPlataforma.estado
                == "confirmado",
            )
            .order_by(
                PagamentoPlataforma.confirmado_em.desc(),
                PagamentoPlataforma.id.desc(),
            )
            .limit(1)
        )

        if bloquear:
            consulta = consulta.with_for_update()

        return db.session.execute(
            consulta
        ).scalar_one_or_none()

    # =========================================================
    # ASSINATURA INICIAL
    # =========================================================

    @staticmethod
    def criar_assinatura_inicial(
        *,
        adesao,
        escola,
        pagamento,
        superadmin,
        commit=False,
    ):
        """
        Cria a assinatura inicial e respetiva licença.

        Normalmente participa na transação principal
        de ativação da escola.
        """

        if not isinstance(
            adesao,
            AdesaoPlataforma,
        ):
            return {
                "sucesso": False,
                "mensagem": "Adesão inválida.",
            }

        if not isinstance(
            escola,
            Escola,
        ):
            return {
                "sucesso": False,
                "mensagem": "Escola inválida.",
            }

        if not isinstance(
            pagamento,
            PagamentoPlataforma,
        ):
            return {
                "sucesso": False,
                "mensagem": "Pagamento inválido.",
            }

        if pagamento.estado != "confirmado":
            return {
                "sucesso": False,
                "mensagem": (
                    "O pagamento ainda não foi confirmado."
                ),
            }

        assinatura_existente = db.session.execute(
            db.select(
                AssinaturaEscola.id
            ).where(
                AssinaturaEscola.pagamento_id
                == pagamento.id
            )
        ).scalar_one_or_none()

        if assinatura_existente is not None:
            return {
                "sucesso": False,
                "mensagem": (
                    "O pagamento já gerou uma assinatura."
                ),
            }

        data_inicio = datetime.utcnow()

        data_fim = (
            data_inicio
            + timedelta(
                days=adesao.duracao_dias_contratada
            )
        )

        assinatura = AssinaturaEscola(
            escola_id=escola.id,
            plano_id=adesao.plano_id,
            pagamento_id=pagamento.id,
            adesao_id=adesao.id,
            data_inicio=data_inicio,
            data_fim=data_fim,
            limite_alunos=(
                adesao.limite_alunos_contratado
            ),
            valor_contratado=(
                adesao.valor_contratado
            ),
            moeda=adesao.moeda,
            estado="ativa",
            renovacao_automatica=False,
        )

        db.session.add(
            assinatura
        )

        db.session.flush()

        historico = HistoricoAssinatura(
            assinatura_id=assinatura.id,
            escola_id=escola.id,
            plano_id=adesao.plano_id,
            pagamento_id=pagamento.id,
            utilizador_id=superadmin.id,
            acao="ATIVAR_ASSINATURA_INICIAL",
            estado_anterior=None,
            estado_novo="ativa",
            data_inicio_nova=data_inicio,
            data_fim_nova=data_fim,
            limite_alunos_novo=(
                assinatura.limite_alunos
            ),
            observacoes=(
                "Assinatura inicial criada após "
                "confirmação do pagamento."
            ),
            dados_adicionais={
                "adesao_id": adesao.id,
                "pagamento_id": pagamento.id,
                "valor": str(
                    assinatura.valor_contratado
                ),
                "moeda": assinatura.moeda,
            },
        )

        db.session.add(
            historico
        )

        resultado_licenca = (
            LicencaService
            .criar_licenca_da_assinatura(
                assinatura=assinatura,
                utilizador_id=superadmin.id,
            )
        )

        if not resultado_licenca["sucesso"]:
            return resultado_licenca

        if commit:
            db.session.commit()
        else:
            db.session.flush()

        return {
            "sucesso": True,
            "mensagem": (
                "Assinatura e licença criadas "
                "com sucesso."
            ),
            "assinatura": assinatura,
            "licenca": (
                resultado_licenca["licenca"]
            ),
        }

    # =========================================================
    # ATIVAÇÃO DA ADESÃO
    # =========================================================

    @staticmethod
    def ativar_adesao_paga(
        *,
        superadmin,
        adesao_id,
    ):
        """
        Ativa uma adesão paga.

        Tudo é criado numa única transação:

        - Escola
        - Perfil Diretor
        - Primeiro Diretor
        - Assinatura
        - Licença
        - Onboarding
        - Etapas do onboarding
        - Auditoria
        """

        validacao = (
            AssinaturaService.validar_superadmin(
                superadmin
            )
        )

        if not validacao["sucesso"]:
            return validacao

        try:

            # ---------------------------------------------
            # ADESÃO
            # ---------------------------------------------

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
                        "Adesão não encontrada."
                    ),
                }

            if adesao.estado == "ativado":
                return {
                    "sucesso": True,
                    "mensagem": (
                        "A adesão já estava ativada."
                    ),
                    "escola_id": adesao.escola_id,
                    "idempotente": True,
                }

            if adesao.estado != "pago":
                return {
                    "sucesso": False,
                    "mensagem": (
                        "A adesão precisa possuir "
                        "um pagamento confirmado "
                        "antes da ativação."
                    ),
                }

            if adesao.escola_id is not None:
                return {
                    "sucesso": False,
                    "mensagem": (
                        "A adesão já está associada "
                        "a uma escola."
                    ),
                }

            if not adesao.plano.esta_ativo:
                return {
                    "sucesso": False,
                    "mensagem": (
                        "O plano contratado encontra-se "
                        "inativo."
                    ),
                }

            # ---------------------------------------------
            # PAGAMENTO
            # ---------------------------------------------

            pagamento = (
                AssinaturaService
                .obter_pagamento_confirmado_adesao(
                    adesao.id,
                    bloquear=True,
                )
            )

            if pagamento is None:
                return {
                    "sucesso": False,
                    "mensagem": (
                        "Não foi encontrado um pagamento "
                        "confirmado para esta adesão."
                    ),
                }

            # ---------------------------------------------
            # DUPLICADOS
            # ---------------------------------------------

            codigo_existente = db.session.execute(
                db.select(Escola.id).where(
                    Escola.codigo
                    == adesao.codigo_proposto
                )
            ).scalar_one_or_none()

            if codigo_existente is not None:
                return {
                    "sucesso": False,
                    "mensagem": (
                        "Já existe uma escola com o código "
                        "proposto na adesão."
                    ),
                }

            username_existente = db.session.execute(
                db.select(Utilizador.id).where(
                    Utilizador.username
                    == adesao.diretor_username
                )
            ).scalar_one_or_none()

            if username_existente is not None:
                return {
                    "sucesso": False,
                    "mensagem": (
                        "O username do Diretor já está "
                        "em utilização."
                    ),
                }

            if adesao.diretor_email:

                email_existente = (
                    db.session.execute(
                        db.select(
                            Utilizador.id
                        ).where(
                            Utilizador.email
                            == adesao.diretor_email
                        )
                    )
                    .scalar_one_or_none()
                )

                if email_existente is not None:
                    return {
                        "sucesso": False,
                        "mensagem": (
                            "O e-mail do Diretor já está "
                            "associado a outro utilizador."
                        ),
                    }

            # ---------------------------------------------
            # ESCOLA
            # ---------------------------------------------

            escola = Escola(
                nome=adesao.nome_escola,
                nome_curto=adesao.nome_curto,
                codigo=adesao.codigo_proposto,
                nif=adesao.nif,
                email=adesao.email_escola,
                telefone=adesao.telefone_escola,
                telefone_alternativo=(
                    adesao.telefone_alternativo
                ),
                endereco=adesao.endereco,
                municipio=adesao.municipio,
                provincia=adesao.provincia,
                pais=adesao.pais,
                estado="ativo",
            )

            db.session.add(
                escola
            )

            db.session.flush()

            # ---------------------------------------------
            # PERFIL DIRETOR
            # ---------------------------------------------

            perfil_diretor = Perfil(
                escola_id=escola.id,
                codigo=(
                    AssinaturaService
                    .CODIGO_PERFIL_DIRETOR
                ),
                nome="Diretor",
                descricao=(
                    "Perfil institucional do primeiro "
                    "Diretor da escola."
                ),
                cor="#0d6efd",
                icone="fa-user-tie",
                e_global=False,
                e_sistema=True,
                e_admin=True,
                estado="ativo",
            )

            db.session.add(
                perfil_diretor
            )

            db.session.flush()

            # ---------------------------------------------
            # DIRETOR
            # ---------------------------------------------

            diretor = Utilizador(
                escola_id=escola.id,
                perfil_id=perfil_diretor.id,
                nome=adesao.diretor_nome,
                apelido=adesao.diretor_apelido,
                username=adesao.diretor_username,
                email=adesao.diretor_email,
                telefone=adesao.diretor_telefone,
                password_hash=(
                    adesao.diretor_password_hash
                ),
                estado="ativo",
                deve_alterar_password=True,
            )

            db.session.add(
                diretor
            )

            db.session.flush()

            diretor.validar_escopo()

            # ---------------------------------------------
            # ASSINATURA + LICENÇA
            # ---------------------------------------------

            resultado_assinatura = (
                AssinaturaService
                .criar_assinatura_inicial(
                    adesao=adesao,
                    escola=escola,
                    pagamento=pagamento,
                    superadmin=superadmin,
                    commit=False,
                )
            )

            if not resultado_assinatura["sucesso"]:

                db.session.rollback()

                return resultado_assinatura

            assinatura = (
                resultado_assinatura[
                    "assinatura"
                ]
            )

            licenca = (
                resultado_assinatura[
                    "licenca"
                ]
            )

            # ---------------------------------------------
            # ONBOARDING
            # ---------------------------------------------

            resultado_onboarding = (
                OnboardingService
                .criar_onboarding_inicial(
                    escola=escola,
                    diretor=diretor,
                    assinatura=assinatura,
                    licenca=licenca,
                    commit=False,
                )
            )

            if not resultado_onboarding["sucesso"]:

                db.session.rollback()

                return resultado_onboarding

            onboarding = (
                resultado_onboarding[
                    "onboarding"
                ]
            )

            # ---------------------------------------------
            # ADESÃO
            # ---------------------------------------------

            adesao.escola_id = escola.id
            adesao.estado = "ativado"
            adesao.ativado_em = (
                datetime.utcnow()
            )

            # ---------------------------------------------
            # AUDITORIA
            # ---------------------------------------------

            AuditoriaService.registar(
                utilizador=superadmin,
                escola=escola,
                acao="ATIVAR_ADESAO_ESCOLA",
                modulo=(
                    "FINANCEIRO_PLATAFORMA"
                ),
                entidade="AdesaoPlataforma",
                entidade_id=adesao.id,
                descricao=(
                    f"Adesão {adesao.id} ativada. "
                    f"Escola '{escola.nome}', "
                    f"Diretor '{diretor.nome_completo}', "
                    "assinatura, licença e onboarding "
                    "criados."
                ),
                dados_novos={
                    "adesao_id": adesao.id,
                    "escola_id": escola.id,
                    "diretor_id": diretor.id,
                    "perfil_diretor_id": (
                        perfil_diretor.id
                    ),
                    "pagamento_id": pagamento.id,
                    "assinatura_id": assinatura.id,
                    "licenca_id": licenca.id,
                    "onboarding_id": onboarding.id,
                    "onboarding_estado": (
                        onboarding.estado
                    ),
                    "onboarding_etapa_atual": (
                        onboarding.etapa_atual
                    ),
                },
                sucesso=True,
            )

            # ---------------------------------------------
            # COMMIT ÚNICO
            # ---------------------------------------------

            db.session.commit()

            return {
                "sucesso": True,
                "mensagem": (
                    "Escola, Diretor, assinatura, "
                    "licença e onboarding ativados "
                    "com sucesso."
                ),
                "escola": escola,
                "diretor": diretor,
                "perfil_diretor": perfil_diretor,
                "assinatura": assinatura,
                "licenca": licenca,
                "onboarding": onboarding,
                "idempotente": False,
            }

        except IntegrityError as erro:

            db.session.rollback()

            current_app.logger.exception(
                (
                    "Erro de integridade ao ativar "
                    "adesão %s: %s"
                ),
                adesao_id,
                erro,
            )

            return {
                "sucesso": False,
                "mensagem": (
                    "Não foi possível ativar a adesão "
                    "porque existem dados duplicados "
                    "ou inconsistentes."
                ),
            }

        except ValueError as erro:

            db.session.rollback()

            current_app.logger.exception(
                (
                    "Erro de validação ao ativar "
                    "adesão %s: %s"
                ),
                adesao_id,
                erro,
            )

            return {
                "sucesso": False,
                "mensagem": str(erro),
            }

        except SQLAlchemyError as erro:

            db.session.rollback()

            current_app.logger.exception(
                (
                    "Erro de base de dados ao ativar "
                    "adesão %s: %s"
                ),
                adesao_id,
                erro,
            )

            return {
                "sucesso": False,
                "mensagem": (
                    "Ocorreu um erro de base de dados "
                    "ao ativar a adesão."
                ),
            }

        except Exception as erro:

            db.session.rollback()

            current_app.logger.exception(
                (
                    "Erro inesperado ao ativar "
                    "adesão %s: %s"
                ),
                adesao_id,
                erro,
            )

            return {
                "sucesso": False,
                "mensagem": (
                    "Ocorreu um erro inesperado "
                    "ao ativar a adesão."
                ),
            }

    # =========================================================
    # RENOVAÇÃO
    # =========================================================

    @staticmethod
    def renovar_assinatura(
        *,
        superadmin,
        escola_id,
        pagamento_id,
        renovacao_automatica=False,
    ):
        """
        Cria uma nova assinatura e licença
        para uma escola existente.

        O onboarding NÃO é recriado numa renovação.
        """

        validacao = (
            AssinaturaService.validar_superadmin(
                superadmin
            )
        )

        if not validacao["sucesso"]:
            return validacao

        try:

            escola = db.session.execute(
                db.select(Escola)
                .where(
                    Escola.id == escola_id
                )
                .with_for_update()
            ).scalar_one_or_none()

            if escola is None:
                return {
                    "sucesso": False,
                    "mensagem": (
                        "Escola não encontrada."
                    ),
                }

            pagamento = db.session.execute(
                db.select(PagamentoPlataforma)
                .where(
                    PagamentoPlataforma.id
                    == pagamento_id
                )
                .with_for_update()
            ).scalar_one_or_none()

            if pagamento is None:
                return {
                    "sucesso": False,
                    "mensagem": (
                        "Pagamento não encontrado."
                    ),
                }

            if pagamento.estado != "confirmado":
                return {
                    "sucesso": False,
                    "mensagem": (
                        "O pagamento precisa estar "
                        "confirmado."
                    ),
                }

            assinatura_pagamento_existente = (
                db.session.execute(
                    db.select(
                        AssinaturaEscola.id
                    ).where(
                        AssinaturaEscola.pagamento_id
                        == pagamento.id
                    )
                ).scalar_one_or_none()
            )

            if (
                assinatura_pagamento_existente
                is not None
            ):
                return {
                    "sucesso": False,
                    "mensagem": (
                        "O pagamento já foi utilizado "
                        "noutra assinatura."
                    ),
                }

            plano = pagamento.plano

            if not plano.esta_ativo:
                return {
                    "sucesso": False,
                    "mensagem": (
                        "O plano do pagamento "
                        "encontra-se inativo."
                    ),
                }

            assinatura_anterior = (
                db.session.execute(
                    db.select(
                        AssinaturaEscola
                    )
                    .where(
                        AssinaturaEscola.escola_id
                        == escola.id
                    )
                    .order_by(
                        AssinaturaEscola
                        .data_fim.desc(),
                        AssinaturaEscola
                        .id.desc(),
                    )
                    .limit(1)
                )
                .scalar_one_or_none()
            )

            agora = datetime.utcnow()

            if (
                assinatura_anterior
                and assinatura_anterior.data_fim
                > agora
            ):
                data_inicio = (
                    assinatura_anterior.data_fim
                )
            else:
                data_inicio = agora

            data_fim = (
                data_inicio
                + timedelta(
                    days=plano.duracao_dias
                )
            )

            assinatura = AssinaturaEscola(
                escola_id=escola.id,
                plano_id=plano.id,
                pagamento_id=pagamento.id,
                adesao_id=None,
                data_inicio=data_inicio,
                data_fim=data_fim,
                limite_alunos=(
                    plano.limite_alunos
                ),
                valor_contratado=(
                    pagamento.valor
                ),
                moeda=pagamento.moeda,
                estado=(
                    "ativa"
                    if data_inicio <= agora
                    else "pendente"
                ),
                renovacao_automatica=bool(
                    renovacao_automatica
                ),
                renovada_de_id=(
                    assinatura_anterior.id
                    if assinatura_anterior
                    else None
                ),
            )

            db.session.add(
                assinatura
            )

            db.session.flush()

            historico = HistoricoAssinatura(
                assinatura_id=assinatura.id,
                escola_id=escola.id,
                plano_id=plano.id,
                pagamento_id=pagamento.id,
                utilizador_id=superadmin.id,
                acao="RENOVAR_ASSINATURA",
                estado_anterior=(
                    assinatura_anterior.estado
                    if assinatura_anterior
                    else None
                ),
                estado_novo=assinatura.estado,
                data_inicio_anterior=(
                    assinatura_anterior.data_inicio
                    if assinatura_anterior
                    else None
                ),
                data_fim_anterior=(
                    assinatura_anterior.data_fim
                    if assinatura_anterior
                    else None
                ),
                data_inicio_nova=data_inicio,
                data_fim_nova=data_fim,
                limite_alunos_anterior=(
                    assinatura_anterior
                    .limite_alunos
                    if assinatura_anterior
                    else None
                ),
                limite_alunos_novo=(
                    assinatura.limite_alunos
                ),
                observacoes=(
                    "Renovação de assinatura "
                    "confirmada."
                ),
                dados_adicionais={
                    "pagamento_id": pagamento.id,
                    "valor": str(
                        pagamento.valor
                    ),
                    "moeda": pagamento.moeda,
                },
            )

            db.session.add(
                historico
            )

            resultado_licenca = (
                LicencaService
                .criar_licenca_da_assinatura(
                    assinatura=assinatura,
                    utilizador_id=superadmin.id,
                )
            )

            if not resultado_licenca["sucesso"]:

                db.session.rollback()

                return resultado_licenca

            AuditoriaService.registar(
                utilizador=superadmin,
                escola=escola,
                acao="RENOVAR_ASSINATURA_ESCOLA",
                modulo=(
                    "FINANCEIRO_PLATAFORMA"
                ),
                entidade="AssinaturaEscola",
                entidade_id=assinatura.id,
                descricao=(
                    f"Assinatura da escola "
                    f"'{escola.nome}' renovada até "
                    f"{data_fim.strftime('%d/%m/%Y')}."
                ),
                dados_novos={
                    "assinatura_id": assinatura.id,
                    "licenca_id": (
                        resultado_licenca[
                            "licenca"
                        ].id
                    ),
                    "plano_id": plano.id,
                    "pagamento_id": pagamento.id,
                    "data_inicio": (
                        data_inicio.isoformat()
                    ),
                    "data_fim": (
                        data_fim.isoformat()
                    ),
                    "limite_alunos": (
                        assinatura.limite_alunos
                    ),
                },
                sucesso=True,
            )

            db.session.commit()

            return {
                "sucesso": True,
                "mensagem": (
                    "Assinatura renovada "
                    "com sucesso."
                ),
                "assinatura": assinatura,
                "licenca": (
                    resultado_licenca[
                        "licenca"
                    ]
                ),
            }

        except IntegrityError as erro:

            db.session.rollback()

            current_app.logger.exception(
                (
                    "Erro de integridade ao renovar "
                    "assinatura da escola %s: %s"
                ),
                escola_id,
                erro,
            )

            return {
                "sucesso": False,
                "mensagem": (
                    "O pagamento ou a assinatura "
                    "já foram utilizados."
                ),
            }

        except SQLAlchemyError as erro:

            db.session.rollback()

            current_app.logger.exception(
                (
                    "Erro ao renovar assinatura "
                    "da escola %s: %s"
                ),
                escola_id,
                erro,
            )

            return {
                "sucesso": False,
                "mensagem": (
                    "Não foi possível renovar "
                    "a assinatura."
                ),
            }

        except Exception as erro:

            db.session.rollback()

            current_app.logger.exception(
                (
                    "Erro inesperado na renovação "
                    "da escola %s: %s"
                ),
                escola_id,
                erro,
            )

            return {
                "sucesso": False,
                "mensagem": (
                    "Ocorreu um erro inesperado "
                    "durante a renovação."
                ),
            }