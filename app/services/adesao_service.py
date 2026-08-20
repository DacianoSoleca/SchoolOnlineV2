import re

from sqlalchemy import func
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from werkzeug.security import generate_password_hash

from app.extensions import db
from app.models import (
    AdesaoPlataforma,
    Escola,
    Plano,
    Utilizador,
)
from app.services.auditoria_service import AuditoriaService


class AdesaoService:
    """
    Serviço central de gestão das adesões da plataforma.

    Uma adesão representa uma futura escola antes da ativação.
    """

    ESTADOS_EDITAVEIS = {
        "rascunho",
        "aguardando_pagamento",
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
                    "Apenas um SuperAdmin pode gerir adesões."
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
    def normalizar_email(valor):
        valor = AdesaoService.normalizar_texto(valor)

        if valor is None:
            return None

        return valor.lower()

    @staticmethod
    def normalizar_username(valor):
        valor = AdesaoService.normalizar_texto(valor)

        if valor is None:
            return None

        return valor.lower()

    @staticmethod
    def normalizar_codigo(valor):
        valor = AdesaoService.normalizar_texto(valor)

        if not valor:
            return None

        valor = valor.upper()

        valor = re.sub(
            r"[^A-Z0-9_-]",
            "",
            valor,
        )

        return valor or None

    @staticmethod
    def validar_email(email):
        if email is None:
            return True

        return bool(
            re.match(
                r"^[^@\s]+@[^@\s]+\.[^@\s]+$",
                email,
            )
        )

    @staticmethod
    def validar_username(username):
        if not username:
            return False

        if len(username) < 4:
            return False

        return bool(
            re.match(
                r"^[a-z0-9._-]+$",
                username,
            )
        )

    @staticmethod
    def validar_dados(
        *,
        dados,
        exigir_password=True,
    ):
        nome_escola = AdesaoService.normalizar_texto(
            dados.get("nome_escola")
        )

        nome_curto = AdesaoService.normalizar_texto(
            dados.get("nome_curto")
        )

        codigo_proposto = AdesaoService.normalizar_codigo(
            dados.get("codigo_proposto")
        )

        nif = AdesaoService.normalizar_texto(
            dados.get("nif")
        )

        email_escola = AdesaoService.normalizar_email(
            dados.get("email_escola")
        )

        telefone_escola = AdesaoService.normalizar_texto(
            dados.get("telefone_escola")
        )

        telefone_alternativo = AdesaoService.normalizar_texto(
            dados.get("telefone_alternativo")
        )

        endereco = AdesaoService.normalizar_texto(
            dados.get("endereco")
        )

        municipio = AdesaoService.normalizar_texto(
            dados.get("municipio")
        )

        provincia = AdesaoService.normalizar_texto(
            dados.get("provincia")
        )

        pais = (
            AdesaoService.normalizar_texto(
                dados.get("pais")
            )
            or "Angola"
        )

        diretor_nome = AdesaoService.normalizar_texto(
            dados.get("diretor_nome")
        )

        diretor_apelido = AdesaoService.normalizar_texto(
            dados.get("diretor_apelido")
        )

        diretor_username = AdesaoService.normalizar_username(
            dados.get("diretor_username")
        )

        diretor_email = AdesaoService.normalizar_email(
            dados.get("diretor_email")
        )

        diretor_telefone = AdesaoService.normalizar_texto(
            dados.get("diretor_telefone")
        )

        password = dados.get("diretor_password")

        if not nome_escola:
            return {
                "sucesso": False,
                "mensagem": "Informe o nome da escola.",
            }

        if not codigo_proposto:
            return {
                "sucesso": False,
                "mensagem": (
                    "Informe um código válido para a escola."
                ),
            }

        if not diretor_nome:
            return {
                "sucesso": False,
                "mensagem": "Informe o nome do Diretor.",
            }

        if not AdesaoService.validar_username(
            diretor_username
        ):
            return {
                "sucesso": False,
                "mensagem": (
                    "O username do Diretor deve possuir pelo menos "
                    "4 caracteres e utilizar apenas letras minúsculas, "
                    "números, ponto, hífen ou sublinhado."
                ),
            }

        if not AdesaoService.validar_email(
            email_escola
        ):
            return {
                "sucesso": False,
                "mensagem": (
                    "O e-mail da escola é inválido."
                ),
            }

        if not AdesaoService.validar_email(
            diretor_email
        ):
            return {
                "sucesso": False,
                "mensagem": (
                    "O e-mail do Diretor é inválido."
                ),
            }

        if exigir_password:
            if not password or len(password) < 8:
                return {
                    "sucesso": False,
                    "mensagem": (
                        "A palavra-passe provisória do Diretor deve "
                        "possuir pelo menos 8 caracteres."
                    ),
                }

        return {
            "sucesso": True,
            "dados": {
                "nome_escola": nome_escola,
                "nome_curto": nome_curto,
                "codigo_proposto": codigo_proposto,
                "nif": nif,
                "email_escola": email_escola,
                "telefone_escola": telefone_escola,
                "telefone_alternativo": telefone_alternativo,
                "endereco": endereco,
                "municipio": municipio,
                "provincia": provincia,
                "pais": pais,
                "diretor_nome": diretor_nome,
                "diretor_apelido": diretor_apelido,
                "diretor_username": diretor_username,
                "diretor_email": diretor_email,
                "diretor_telefone": diretor_telefone,
                "diretor_password": password,
            },
        }

    @staticmethod
    def listar_adesoes(
        *,
        pesquisa=None,
        estado=None,
    ):
        try:
            consulta = db.select(
                AdesaoPlataforma
            )

            pesquisa = AdesaoService.normalizar_texto(
                pesquisa
            )

            estado = AdesaoService.normalizar_texto(
                estado
            )

            if pesquisa:
                termo = f"%{pesquisa}%"

                consulta = consulta.where(
                    db.or_(
                        AdesaoPlataforma.nome_escola.ilike(
                            termo
                        ),
                        AdesaoPlataforma.codigo_proposto.ilike(
                            termo
                        ),
                        AdesaoPlataforma.diretor_nome.ilike(
                            termo
                        ),
                        AdesaoPlataforma.diretor_username.ilike(
                            termo
                        ),
                    )
                )

            if estado:
                consulta = consulta.where(
                    AdesaoPlataforma.estado == estado
                )

            consulta = consulta.order_by(
                AdesaoPlataforma.criado_em.desc()
            )

            adesoes = db.session.execute(
                consulta
            ).scalars().all()

            return {
                "sucesso": True,
                "adesoes": adesoes,
                "total": len(adesoes),
            }

        except SQLAlchemyError:
            db.session.rollback()

            return {
                "sucesso": False,
                "mensagem": (
                    "Não foi possível carregar as adesões."
                ),
                "adesoes": [],
                "total": 0,
            }

    @staticmethod
    def obter_adesao(
        adesao_id,
    ):
        return db.session.get(
            AdesaoPlataforma,
            adesao_id,
        )

    @staticmethod
    def listar_planos_ativos():
        return db.session.execute(
            db.select(Plano)
            .where(
                Plano.estado == "ativo"
            )
            .order_by(
                Plano.ordem_exibicao.asc(),
                Plano.valor.asc(),
            )
        ).scalars().all()

    @staticmethod
    def verificar_duplicados(
        *,
        codigo_proposto,
        nif,
        diretor_username,
        diretor_email,
        ignorar_adesao_id=None,
    ):
        consulta_codigo = db.select(
            AdesaoPlataforma.id
        ).where(
            func.upper(
                AdesaoPlataforma.codigo_proposto
            )
            == codigo_proposto.upper()
        )

        if ignorar_adesao_id:
            consulta_codigo = consulta_codigo.where(
                AdesaoPlataforma.id
                != ignorar_adesao_id
            )

        codigo_adesao = db.session.execute(
            consulta_codigo
        ).scalar_one_or_none()

        if codigo_adesao is not None:
            return {
                "sucesso": False,
                "mensagem": (
                    "Já existe uma adesão com este código."
                ),
            }

        codigo_escola = db.session.execute(
            db.select(Escola.id).where(
                func.upper(Escola.codigo)
                == codigo_proposto.upper()
            )
        ).scalar_one_or_none()

        if codigo_escola is not None:
            return {
                "sucesso": False,
                "mensagem": (
                    "Já existe uma escola com este código."
                ),
            }

        if nif:
            consulta_nif = db.select(
                AdesaoPlataforma.id
            ).where(
                AdesaoPlataforma.nif == nif
            )

            if ignorar_adesao_id:
                consulta_nif = consulta_nif.where(
                    AdesaoPlataforma.id
                    != ignorar_adesao_id
                )

            nif_adesao = db.session.execute(
                consulta_nif
            ).scalar_one_or_none()

            if nif_adesao is not None:
                return {
                    "sucesso": False,
                    "mensagem": (
                        "Já existe uma adesão com este NIF."
                    ),
                }

        username_utilizador = db.session.execute(
            db.select(Utilizador.id).where(
                func.lower(Utilizador.username)
                == diretor_username.lower()
            )
        ).scalar_one_or_none()

        if username_utilizador is not None:
            return {
                "sucesso": False,
                "mensagem": (
                    "O username do Diretor já está em utilização."
                ),
            }

        consulta_username_adesao = db.select(
            AdesaoPlataforma.id
        ).where(
            func.lower(
                AdesaoPlataforma.diretor_username
            )
            == diretor_username.lower()
        )

        if ignorar_adesao_id:
            consulta_username_adesao = (
                consulta_username_adesao.where(
                    AdesaoPlataforma.id
                    != ignorar_adesao_id
                )
            )

        username_adesao = db.session.execute(
            consulta_username_adesao
        ).scalar_one_or_none()

        if username_adesao is not None:
            return {
                "sucesso": False,
                "mensagem": (
                    "O username do Diretor já está associado "
                    "a outra adesão."
                ),
            }

        if diretor_email:
            email_utilizador = db.session.execute(
                db.select(Utilizador.id).where(
                    func.lower(Utilizador.email)
                    == diretor_email.lower()
                )
            ).scalar_one_or_none()

            if email_utilizador is not None:
                return {
                    "sucesso": False,
                    "mensagem": (
                        "O e-mail do Diretor já está associado "
                        "a outro utilizador."
                    ),
                }

        return {
            "sucesso": True,
        }

    @staticmethod
    def criar_adesao(
        *,
        superadmin,
        plano_id,
        dados,
        estado_inicial="aguardando_pagamento",
    ):
        validacao = AdesaoService.validar_superadmin(
            superadmin
        )

        if not validacao["sucesso"]:
            return validacao

        validacao_dados = AdesaoService.validar_dados(
            dados=dados,
            exigir_password=True,
        )

        if not validacao_dados["sucesso"]:
            return validacao_dados

        dados_normalizados = validacao_dados[
            "dados"
        ]

        try:
            plano = db.session.get(
                Plano,
                plano_id,
            )

            if plano is None:
                return {
                    "sucesso": False,
                    "mensagem": "Plano não encontrado.",
                }

            if plano.estado != "ativo":
                return {
                    "sucesso": False,
                    "mensagem": (
                        "O plano selecionado não está ativo."
                    ),
                }

            duplicados = (
                AdesaoService.verificar_duplicados(
                    codigo_proposto=(
                        dados_normalizados[
                            "codigo_proposto"
                        ]
                    ),
                    nif=dados_normalizados["nif"],
                    diretor_username=(
                        dados_normalizados[
                            "diretor_username"
                        ]
                    ),
                    diretor_email=(
                        dados_normalizados[
                            "diretor_email"
                        ]
                    ),
                )
            )

            if not duplicados["sucesso"]:
                return duplicados

            adesao = AdesaoPlataforma(
                plano_id=plano.id,
                criado_por_id=superadmin.id,
                nome_escola=(
                    dados_normalizados[
                        "nome_escola"
                    ]
                ),
                nome_curto=(
                    dados_normalizados[
                        "nome_curto"
                    ]
                ),
                codigo_proposto=(
                    dados_normalizados[
                        "codigo_proposto"
                    ]
                ),
                nif=dados_normalizados["nif"],
                email_escola=(
                    dados_normalizados[
                        "email_escola"
                    ]
                ),
                telefone_escola=(
                    dados_normalizados[
                        "telefone_escola"
                    ]
                ),
                telefone_alternativo=(
                    dados_normalizados[
                        "telefone_alternativo"
                    ]
                ),
                endereco=(
                    dados_normalizados[
                        "endereco"
                    ]
                ),
                municipio=(
                    dados_normalizados[
                        "municipio"
                    ]
                ),
                provincia=(
                    dados_normalizados[
                        "provincia"
                    ]
                ),
                pais=dados_normalizados["pais"],
                diretor_nome=(
                    dados_normalizados[
                        "diretor_nome"
                    ]
                ),
                diretor_apelido=(
                    dados_normalizados[
                        "diretor_apelido"
                    ]
                ),
                diretor_username=(
                    dados_normalizados[
                        "diretor_username"
                    ]
                ),
                diretor_email=(
                    dados_normalizados[
                        "diretor_email"
                    ]
                ),
                diretor_telefone=(
                    dados_normalizados[
                        "diretor_telefone"
                    ]
                ),
                diretor_password_hash=(
                    generate_password_hash(
                        dados_normalizados[
                            "diretor_password"
                        ]
                    )
                ),
                valor_contratado=plano.valor,
                moeda=plano.moeda,
                limite_alunos_contratado=(
                    plano.limite_alunos
                ),
                duracao_dias_contratada=(
                    plano.duracao_dias
                ),
                estado=estado_inicial,
            )

            db.session.add(adesao)
            db.session.flush()

            AuditoriaService.registar(
                utilizador=superadmin,
                escola_id=None,
                acao="CRIAR_ADESAO",
                modulo="COMERCIAL_PLATAFORMA",
                entidade="AdesaoPlataforma",
                entidade_id=adesao.id,
                descricao=(
                    f"Adesão criada para a futura escola "
                    f"'{adesao.nome_escola}'."
                ),
                dados_novos={
                    "adesao_id": adesao.id,
                    "plano_id": plano.id,
                    "plano": plano.nome,
                    "codigo_proposto": (
                        adesao.codigo_proposto
                    ),
                    "valor_contratado": str(
                        adesao.valor_contratado
                    ),
                    "moeda": adesao.moeda,
                    "limite_alunos": (
                        adesao.limite_alunos_contratado
                    ),
                    "duracao_dias": (
                        adesao.duracao_dias_contratada
                    ),
                    "estado": adesao.estado,
                },
                sucesso=True,
            )

            db.session.commit()

            return {
                "sucesso": True,
                "mensagem": (
                    "Adesão criada com sucesso."
                ),
                "adesao": adesao,
                "adesao_id": adesao.id,
            }

        except IntegrityError:
            db.session.rollback()

            return {
                "sucesso": False,
                "mensagem": (
                    "Não foi possível criar a adesão devido "
                    "a dados duplicados."
                ),
            }

        except SQLAlchemyError:
            db.session.rollback()

            return {
                "sucesso": False,
                "mensagem": (
                    "Não foi possível criar a adesão."
                ),
            }

    @staticmethod
    def cancelar_adesao(
        *,
        superadmin,
        adesao_id,
        motivo,
    ):
        validacao = AdesaoService.validar_superadmin(
            superadmin
        )

        if not validacao["sucesso"]:
            return validacao

        motivo = AdesaoService.normalizar_texto(
            motivo
        )

        if not motivo:
            return {
                "sucesso": False,
                "mensagem": (
                    "Informe o motivo do cancelamento."
                ),
            }

        try:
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
                    "mensagem": "Adesão não encontrada.",
                }

            if adesao.estado == "cancelado":
                return {
                    "sucesso": True,
                    "mensagem": (
                        "A adesão já estava cancelada."
                    ),
                    "adesao": adesao,
                }

            if adesao.estado == "ativado":
                return {
                    "sucesso": False,
                    "mensagem": (
                        "Uma adesão já ativada não pode "
                        "ser cancelada por este processo."
                    ),
                }

            estado_anterior = adesao.estado

            adesao.estado = "cancelado"
            adesao.observacoes = motivo

            from datetime import datetime

            adesao.cancelado_em = datetime.utcnow()

            AuditoriaService.registar(
                utilizador=superadmin,
                escola_id=None,
                acao="CANCELAR_ADESAO",
                modulo="COMERCIAL_PLATAFORMA",
                entidade="AdesaoPlataforma",
                entidade_id=adesao.id,
                descricao=(
                    f"Adesão da futura escola "
                    f"'{adesao.nome_escola}' cancelada."
                ),
                dados_anteriores={
                    "estado": estado_anterior,
                },
                dados_novos={
                    "estado": "cancelado",
                    "motivo": motivo,
                },
                sucesso=True,
            )

            db.session.commit()

            return {
                "sucesso": True,
                "mensagem": (
                    "Adesão cancelada com sucesso."
                ),
                "adesao": adesao,
            }

        except SQLAlchemyError:
            db.session.rollback()

            return {
                "sucesso": False,
                "mensagem": (
                    "Não foi possível cancelar a adesão."
                ),
            }