import re
from urllib.parse import urlparse

from flask import current_app
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from app.extensions import db
from app.models import Escola
from app.services.auditoria_service import AuditoriaService
from app.services.localizacao_service import LocalizacaoService
from app.services.onboarding_service import OnboardingService


class ConfiguracaoEscolaService:
    """
    Motor responsável pela configuração institucional
    inicial da escola.

    Responsabilidades:
    - validar dados institucionais;
    - validar localização;
    - atualizar a escola existente;
    - registar auditoria;
    - concluir DADOS_ESCOLA no onboarding;
    - efetuar tudo numa única transação.
    """

    @staticmethod
    def limpar_texto(valor):
        if valor is None:
            return None

        valor = str(valor).strip()

        return valor or None

    @staticmethod
    def validar_email(email):

        if not email:
            return True

        padrao = (
            r"^[A-Za-z0-9._%+-]+"
            r"@[A-Za-z0-9.-]+"
            r"\.[A-Za-z]{2,}$"
        )

        return bool(
            re.match(
                padrao,
                email,
            )
        )

    @staticmethod
    def normalizar_website(website):

        website = (
            ConfiguracaoEscolaService
            .limpar_texto(
                website
            )
        )

        if not website:
            return None

        if not website.startswith(
            (
                "http://",
                "https://",
            )
        ):
            website = (
                "https://"
                + website
            )

        return website

    @staticmethod
    def validar_website(website):

        if not website:
            return True

        try:

            resultado = urlparse(
                website
            )

            return bool(
                resultado.scheme
                in {
                    "http",
                    "https",
                }
                and resultado.netloc
            )

        except Exception:
            return False

    @staticmethod
    def validar_cor(cor):

        if not cor:
            return True

        return bool(
            re.match(
                r"^#[0-9A-Fa-f]{6}$",
                cor,
            )
        )

    @staticmethod
    def atualizar_dados_institucionais(
        *,
        utilizador,
        dados,
    ):
        """
        Atualiza exclusivamente a escola do utilizador.

        O código da escola e o estado não podem
        ser modificados por este processo.
        """

        if utilizador is None:
            return {
                "sucesso": False,
                "mensagem": (
                    "Utilizador inválido."
                ),
            }

        if getattr(
            utilizador,
            "e_superadmin",
            False,
        ):
            return {
                "sucesso": False,
                "mensagem": (
                    "Esta configuração pertence "
                    "ao Diretor da escola."
                ),
            }

        escola_id = getattr(
            utilizador,
            "escola_id",
            None,
        )

        if not escola_id:
            return {
                "sucesso": False,
                "mensagem": (
                    "O utilizador não pertence "
                    "a uma escola."
                ),
            }

        perfil = getattr(
            utilizador,
            "perfil",
            None,
        )

        if (
            perfil is None
            or str(
                perfil.codigo or ""
            ).upper()
            != "DIRETOR"
        ):
            return {
                "sucesso": False,
                "mensagem": (
                    "Apenas o Diretor pode "
                    "concluir a configuração "
                    "inicial da escola."
                ),
            }

        nome = (
            ConfiguracaoEscolaService
            .limpar_texto(
                dados.get(
                    "nome"
                )
            )
        )

        nome_curto = (
            ConfiguracaoEscolaService
            .limpar_texto(
                dados.get(
                    "nome_curto"
                )
            )
        )

        nif = (
            ConfiguracaoEscolaService
            .limpar_texto(
                dados.get(
                    "nif"
                )
            )
        )

        email = (
            ConfiguracaoEscolaService
            .limpar_texto(
                dados.get(
                    "email"
                )
            )
        )

        telefone = (
            ConfiguracaoEscolaService
            .limpar_texto(
                dados.get(
                    "telefone"
                )
            )
        )

        telefone_alternativo = (
            ConfiguracaoEscolaService
            .limpar_texto(
                dados.get(
                    "telefone_alternativo"
                )
            )
        )

        endereco = (
            ConfiguracaoEscolaService
            .limpar_texto(
                dados.get(
                    "endereco"
                )
            )
        )

        pais = (
            ConfiguracaoEscolaService
            .limpar_texto(
                dados.get(
                    "pais"
                )
            )
            or "Angola"
        )

        website = (
            ConfiguracaoEscolaService
            .normalizar_website(
                dados.get(
                    "website"
                )
            )
        )

        slogan = (
            ConfiguracaoEscolaService
            .limpar_texto(
                dados.get(
                    "slogan"
                )
            )
        )

        cor_primaria = (
            ConfiguracaoEscolaService
            .limpar_texto(
                dados.get(
                    "cor_primaria"
                )
            )
        )

        cor_secundaria = (
            ConfiguracaoEscolaService
            .limpar_texto(
                dados.get(
                    "cor_secundaria"
                )
            )
        )

        if not nome:
            return {
                "sucesso": False,
                "mensagem": (
                    "Informe o nome da escola."
                ),
            }

        if len(nome) > 150:
            return {
                "sucesso": False,
                "mensagem": (
                    "O nome da escola não pode "
                    "ultrapassar 150 caracteres."
                ),
            }

        if (
            nome_curto
            and len(nome_curto) > 60
        ):
            return {
                "sucesso": False,
                "mensagem": (
                    "O nome curto não pode "
                    "ultrapassar 60 caracteres."
                ),
            }

        if (
            nif
            and len(nif) > 30
        ):
            return {
                "sucesso": False,
                "mensagem": (
                    "O NIF informado é demasiado "
                    "longo."
                ),
            }

        if not (
            ConfiguracaoEscolaService
            .validar_email(
                email
            )
        ):
            return {
                "sucesso": False,
                "mensagem": (
                    "Informe um endereço de "
                    "e-mail válido."
                ),
            }

        if not (
            ConfiguracaoEscolaService
            .validar_website(
                website
            )
        ):
            return {
                "sucesso": False,
                "mensagem": (
                    "Informe um website válido."
                ),
            }

        if not (
            ConfiguracaoEscolaService
            .validar_cor(
                cor_primaria
            )
        ):
            return {
                "sucesso": False,
                "mensagem": (
                    "A cor primária é inválida."
                ),
            }

        if not (
            ConfiguracaoEscolaService
            .validar_cor(
                cor_secundaria
            )
        ):
            return {
                "sucesso": False,
                "mensagem": (
                    "A cor secundária é inválida."
                ),
            }

        try:

            provincia_id = int(
                dados.get(
                    "provincia_id"
                )
            )

            municipio_id = int(
                dados.get(
                    "municipio_id"
                )
            )

        except (
            TypeError,
            ValueError,
        ):

            return {
                "sucesso": False,
                "mensagem": (
                    "Selecione a província "
                    "e o município."
                ),
            }

        validacao_localizacao = (
            LocalizacaoService
            .validar_localizacao(
                provincia_id=(
                    provincia_id
                ),
                municipio_id=(
                    municipio_id
                ),
            )
        )

        if not (
            validacao_localizacao[
                "sucesso"
            ]
        ):
            return (
                validacao_localizacao
            )

        provincia = (
            validacao_localizacao[
                "provincia"
            ]
        )

        municipio = (
            validacao_localizacao[
                "municipio"
            ]
        )

        try:

            escola = db.session.execute(
                db.select(Escola)
                .where(
                    Escola.id
                    == escola_id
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

            if nif:

                nif_existente = (
                    db.session.execute(
                        db.select(
                            Escola.id
                        ).where(
                            Escola.nif
                            == nif,
                            Escola.id
                            != escola.id,
                        )
                    )
                    .scalar_one_or_none()
                )

                if (
                    nif_existente
                    is not None
                ):
                    return {
                        "sucesso": False,
                        "mensagem": (
                            "Já existe outra escola "
                            "com este NIF."
                        ),
                    }

            dados_anteriores = {
                "nome": escola.nome,
                "nome_curto": (
                    escola.nome_curto
                ),
                "nif": escola.nif,
                "email": escola.email,
                "telefone": (
                    escola.telefone
                ),
                "telefone_alternativo": (
                    escola
                    .telefone_alternativo
                ),
                "website": (
                    escola.website
                ),
                "endereco": (
                    escola.endereco
                ),
                "pais": escola.pais,
                "provincia_id": (
                    escola.provincia_id
                ),
                "municipio_id": (
                    escola.municipio_id
                ),
                "slogan": escola.slogan,
                "cor_primaria": (
                    escola.cor_primaria
                ),
                "cor_secundaria": (
                    escola.cor_secundaria
                ),
            }

            escola.nome = nome
            escola.nome_curto = nome_curto
            escola.nif = nif
            escola.email = email
            escola.telefone = telefone

            escola.telefone_alternativo = (
                telefone_alternativo
            )

            escola.website = website
            escola.endereco = endereco
            escola.pais = pais

            escola.provincia_id = (
                provincia.id
            )

            escola.municipio_id = (
                municipio.id
            )

            # Mantemos também os campos antigos
            # sincronizados durante o período
            # de transição.
            escola.provincia = (
                provincia.nome
            )

            escola.municipio = (
                municipio.nome
            )

            escola.slogan = slogan

            escola.cor_primaria = (
                cor_primaria
            )

            escola.cor_secundaria = (
                cor_secundaria
            )

            db.session.flush()

            resultado_onboarding = (
                OnboardingService
                .concluir_etapa(
                    escola_id=escola.id,
                    codigo="DADOS_ESCOLA",
                    utilizador_id=(
                        utilizador.id
                    ),
                    dados={
                        "provincia_id": (
                            provincia.id
                        ),
                        "municipio_id": (
                            municipio.id
                        ),
                        "provincia": (
                            provincia.nome
                        ),
                        "municipio": (
                            municipio.nome
                        ),
                    },
                    commit=False,
                )
            )

            if not (
                resultado_onboarding[
                    "sucesso"
                ]
            ):

                db.session.rollback()

                return {
                    "sucesso": False,
                    "mensagem": (
                        resultado_onboarding[
                            "mensagem"
                        ]
                    ),
                }

            AuditoriaService.registar(
                utilizador=utilizador,
                escola=escola,
                acao=(
                    "CONFIGURAR_DADOS_ESCOLA"
                ),
                modulo="ONBOARDING",
                entidade="Escola",
                entidade_id=escola.id,
                descricao=(
                    "Dados institucionais da "
                    "escola configurados durante "
                    "o onboarding."
                ),
                dados_anteriores=(
                    dados_anteriores
                ),
                dados_novos={
                    "nome": escola.nome,
                    "nome_curto": (
                        escola.nome_curto
                    ),
                    "nif": escola.nif,
                    "email": escola.email,
                    "telefone": (
                        escola.telefone
                    ),
                    "telefone_alternativo": (
                        escola
                        .telefone_alternativo
                    ),
                    "website": (
                        escola.website
                    ),
                    "endereco": (
                        escola.endereco
                    ),
                    "pais": escola.pais,
                    "provincia_id": (
                        provincia.id
                    ),
                    "provincia": (
                        provincia.nome
                    ),
                    "municipio_id": (
                        municipio.id
                    ),
                    "municipio": (
                        municipio.nome
                    ),
                    "slogan": (
                        escola.slogan
                    ),
                    "cor_primaria": (
                        escola.cor_primaria
                    ),
                    "cor_secundaria": (
                        escola.cor_secundaria
                    ),
                },
                sucesso=True,
            )

            db.session.commit()

            return {
                "sucesso": True,
                "mensagem": (
                    "Dados da escola guardados "
                    "com sucesso."
                ),
                "escola": escola,
                "onboarding": (
                    resultado_onboarding[
                        "onboarding"
                    ]
                ),
                "progresso": (
                    resultado_onboarding[
                        "progresso"
                    ]
                ),
            }

        except IntegrityError as erro:

            db.session.rollback()

            current_app.logger.exception(
                (
                    "Erro de integridade ao "
                    "configurar escola %s: %s"
                ),
                escola_id,
                erro,
            )

            return {
                "sucesso": False,
                "mensagem": (
                    "Existem dados institucionais "
                    "duplicados."
                ),
            }

        except SQLAlchemyError as erro:

            db.session.rollback()

            current_app.logger.exception(
                (
                    "Erro de base de dados ao "
                    "configurar escola %s: %s"
                ),
                escola_id,
                erro,
            )

            return {
                "sucesso": False,
                "mensagem": (
                    "Não foi possível guardar "
                    "os dados da escola."
                ),
            }

        except Exception as erro:

            db.session.rollback()

            current_app.logger.exception(
                (
                    "Erro inesperado ao "
                    "configurar escola %s: %s"
                ),
                escola_id,
                erro,
            )

            return {
                "sucesso": False,
                "mensagem": (
                    "Ocorreu um erro inesperado "
                    "ao configurar a escola."
                ),
            }