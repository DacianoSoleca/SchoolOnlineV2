import re

from sqlalchemy import func
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from app.extensions import db
from app.models import Escola, Perfil, Utilizador
from app.services.auditoria_service import AuditoriaService


class EscolaService:
    """
    Regras de negócio relacionadas com escolas.

    Uma escola apenas pode ser criada por um SuperAdmin.
    A escola e o primeiro Diretor são criados na mesma transação.
    """

    CODIGO_PERFIL_DIRETOR = "DIRETOR"

    @staticmethod
    def normalizar_texto(valor):
        if valor is None:
            return None

        valor = str(valor).strip()

        return valor or None

    @staticmethod
    def normalizar_email(valor):
        valor = EscolaService.normalizar_texto(valor)

        if valor is None:
            return None

        return valor.lower()

    @staticmethod
    def normalizar_username(valor):
        valor = EscolaService.normalizar_texto(valor)

        if valor is None:
            return None

        return valor.lower()

    @staticmethod
    def normalizar_codigo(valor):
        valor = EscolaService.normalizar_texto(valor)

        if valor is None:
            return None

        valor = valor.upper()

        valor = re.sub(
            r"[^A-Z0-9_-]",
            "",
            valor
        )

        return valor or None

    @staticmethod
    def validar_email(email):
        if email is None:
            return True

        padrao = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"

        return bool(
            re.match(
                padrao,
                email
            )
        )

    @staticmethod
    def validar_superadmin(superadmin):
        if superadmin is None:
            return {
                "sucesso": False,
                "mensagem": (
                    "É necessário informar o SuperAdmin responsável "
                    "pela criação da escola."
                )
            }

        if not getattr(
            superadmin,
            "is_authenticated",
            False
        ):
            return {
                "sucesso": False,
                "mensagem": (
                    "O utilizador responsável não está autenticado."
                )
            }

        if not superadmin.is_active:
            return {
                "sucesso": False,
                "mensagem": (
                    "O utilizador responsável encontra-se inativo "
                    "ou bloqueado."
                )
            }

        if not superadmin.e_superadmin:
            return {
                "sucesso": False,
                "mensagem": (
                    "Apenas um SuperAdmin pode criar uma escola."
                )
            }

        return {
            "sucesso": True
        }

    @staticmethod
    def validar_dados_escola(dados):
        nome = EscolaService.normalizar_texto(
            dados.get("nome")
        )

        codigo = EscolaService.normalizar_codigo(
            dados.get("codigo")
        )

        nif = EscolaService.normalizar_texto(
            dados.get("nif")
        )

        email = EscolaService.normalizar_email(
            dados.get("email")
        )

        if not nome:
            return {
                "sucesso": False,
                "mensagem": "Informe o nome da escola."
            }

        if len(nome) < 3:
            return {
                "sucesso": False,
                "mensagem": (
                    "O nome da escola deve possuir pelo menos "
                    "3 caracteres."
                )
            }

        if not codigo:
            return {
                "sucesso": False,
                "mensagem": "Informe um código válido para a escola."
            }

        if len(codigo) < 2:
            return {
                "sucesso": False,
                "mensagem": (
                    "O código da escola deve possuir pelo menos "
                    "2 caracteres."
                )
            }

        if not EscolaService.validar_email(email):
            return {
                "sucesso": False,
                "mensagem": "O e-mail da escola é inválido."
            }

        return {
            "sucesso": True,
            "dados": {
                "nome": nome,
                "nome_curto": EscolaService.normalizar_texto(
                    dados.get("nome_curto")
                ),
                "codigo": codigo,
                "nif": nif,
                "email": email,
                "telefone": EscolaService.normalizar_texto(
                    dados.get("telefone")
                ),
                "telefone_alternativo": EscolaService.normalizar_texto(
                    dados.get("telefone_alternativo")
                ),
                "endereco": EscolaService.normalizar_texto(
                    dados.get("endereco")
                ),
                "municipio": EscolaService.normalizar_texto(
                    dados.get("municipio")
                ),
                "provincia": EscolaService.normalizar_texto(
                    dados.get("provincia")
                ),
                "pais": EscolaService.normalizar_texto(
                    dados.get("pais")
                ) or "Angola",
            }
        }

    @staticmethod
    def validar_dados_diretor(dados):
        nome = EscolaService.normalizar_texto(
            dados.get("nome")
        )

        apelido = EscolaService.normalizar_texto(
            dados.get("apelido")
        )

        username = EscolaService.normalizar_username(
            dados.get("username")
        )

        email = EscolaService.normalizar_email(
            dados.get("email")
        )

        telefone = EscolaService.normalizar_texto(
            dados.get("telefone")
        )

        password = dados.get("password")

        if not nome:
            return {
                "sucesso": False,
                "mensagem": "Informe o nome do Diretor."
            }

        if not username:
            return {
                "sucesso": False,
                "mensagem": "Informe o nome de utilizador do Diretor."
            }

        if len(username) < 4:
            return {
                "sucesso": False,
                "mensagem": (
                    "O nome de utilizador do Diretor deve possuir "
                    "pelo menos 4 caracteres."
                )
            }

        if not re.match(
            r"^[a-z0-9._-]+$",
            username
        ):
            return {
                "sucesso": False,
                "mensagem": (
                    "O nome de utilizador pode conter apenas letras "
                    "minúsculas, números, ponto, hífen e sublinhado."
                )
            }

        if not EscolaService.validar_email(email):
            return {
                "sucesso": False,
                "mensagem": "O e-mail do Diretor é inválido."
            }

        if not password or len(password) < 8:
            return {
                "sucesso": False,
                "mensagem": (
                    "A palavra-passe inicial do Diretor deve possuir "
                    "pelo menos 8 caracteres."
                )
            }

        return {
            "sucesso": True,
            "dados": {
                "nome": nome,
                "apelido": apelido,
                "username": username,
                "email": email,
                "telefone": telefone,
                "password": password,
            }
        }

    @staticmethod
    def verificar_duplicados_escola(dados):
        codigo_existente = db.session.execute(
            db.select(Escola.id).where(
                func.upper(Escola.codigo)
                == dados["codigo"].upper()
            )
        ).scalar_one_or_none()

        if codigo_existente is not None:
            return {
                "sucesso": False,
                "mensagem": (
                    "Já existe uma escola registada com este código."
                )
            }

        if dados.get("nif"):
            nif_existente = db.session.execute(
                db.select(Escola.id).where(
                    Escola.nif == dados["nif"]
                )
            ).scalar_one_or_none()

            if nif_existente is not None:
                return {
                    "sucesso": False,
                    "mensagem": (
                        "Já existe uma escola registada com este NIF."
                    )
                }

        return {
            "sucesso": True
        }

    @staticmethod
    def verificar_duplicados_diretor(dados):
        username_existente = db.session.execute(
            db.select(Utilizador.id).where(
                func.lower(Utilizador.username)
                == dados["username"].lower()
            )
        ).scalar_one_or_none()

        if username_existente is not None:
            return {
                "sucesso": False,
                "mensagem": (
                    "Este nome de utilizador já está a ser utilizado."
                )
            }

        if dados.get("email"):
            email_existente = db.session.execute(
                db.select(Utilizador.id).where(
                    func.lower(Utilizador.email)
                    == dados["email"].lower()
                )
            ).scalar_one_or_none()

            if email_existente is not None:
                return {
                    "sucesso": False,
                    "mensagem": (
                        "Este e-mail já está associado a outro utilizador."
                    )
                }

        return {
            "sucesso": True
        }

    @staticmethod
    def criar_escola_com_diretor(
        *,
        superadmin,
        dados_escola,
        dados_diretor,
    ):
        """
        Cria uma escola, o perfil Diretor e o primeiro Diretor.

        Todas as operações são executadas numa única transação.
        """

        validacao_superadmin = EscolaService.validar_superadmin(
            superadmin
        )

        if not validacao_superadmin["sucesso"]:
            return validacao_superadmin

        validacao_escola = EscolaService.validar_dados_escola(
            dados_escola
        )

        if not validacao_escola["sucesso"]:
            return validacao_escola

        validacao_diretor = EscolaService.validar_dados_diretor(
            dados_diretor
        )

        if not validacao_diretor["sucesso"]:
            return validacao_diretor

        escola_normalizada = validacao_escola["dados"]
        diretor_normalizado = validacao_diretor["dados"]

        try:
            duplicado_escola = (
                EscolaService.verificar_duplicados_escola(
                    escola_normalizada
                )
            )

            if not duplicado_escola["sucesso"]:
                return duplicado_escola

            duplicado_diretor = (
                EscolaService.verificar_duplicados_diretor(
                    diretor_normalizado
                )
            )

            if not duplicado_diretor["sucesso"]:
                return duplicado_diretor

            escola = Escola(
                nome=escola_normalizada["nome"],
                nome_curto=escola_normalizada["nome_curto"],
                codigo=escola_normalizada["codigo"],
                nif=escola_normalizada["nif"],
                email=escola_normalizada["email"],
                telefone=escola_normalizada["telefone"],
                telefone_alternativo=(
                    escola_normalizada["telefone_alternativo"]
                ),
                endereco=escola_normalizada["endereco"],
                municipio=escola_normalizada["municipio"],
                provincia=escola_normalizada["provincia"],
                pais=escola_normalizada["pais"],
                estado="ativo",
            )

            db.session.add(escola)
            db.session.flush()

            perfil_diretor = Perfil(
                escola_id=escola.id,
                codigo=EscolaService.CODIGO_PERFIL_DIRETOR,
                nome="Diretor",
                descricao=(
                    "Perfil institucional do primeiro Diretor da escola."
                ),
                cor="#0d6efd",
                icone="fa-user-tie",
                e_global=False,
                e_sistema=True,

                # O Diretor possui acesso administrativo apenas
                # dentro da respetiva escola.
                e_admin=True,

                estado="ativo",
            )

            db.session.add(perfil_diretor)
            db.session.flush()

            diretor = Utilizador(
                escola_id=escola.id,
                perfil_id=perfil_diretor.id,
                nome=diretor_normalizado["nome"],
                apelido=diretor_normalizado["apelido"],
                username=diretor_normalizado["username"],
                email=diretor_normalizado["email"],
                telefone=diretor_normalizado["telefone"],
                estado="ativo",
            )

            diretor.definir_password(
                diretor_normalizado["password"],
                exigir_alteracao=True
            )

            db.session.add(diretor)
            db.session.flush()

            diretor.validar_escopo()

            AuditoriaService.registar(
                utilizador=superadmin,
                escola=escola,
                acao="CRIAR_ESCOLA_COM_DIRETOR",
                modulo="PLATAFORMA",
                entidade="Escola",
                entidade_id=escola.id,
                descricao=(
                    f"Escola '{escola.nome}' criada com o primeiro "
                    f"Diretor '{diretor.nome_completo}'."
                ),
                dados_novos={
                    "escola": {
                        "id": escola.id,
                        "codigo": escola.codigo,
                        "nome": escola.nome,
                        "estado": escola.estado,
                    },
                    "diretor": {
                        "id": diretor.id,
                        "username": diretor.username,
                        "nome": diretor.nome_completo,
                        "perfil_id": perfil_diretor.id,
                    },
                },
                sucesso=True,
            )

            db.session.commit()

            return {
                "sucesso": True,
                "mensagem": (
                    "Escola e primeiro Diretor criados com sucesso."
                ),
                "escola": escola,
                "diretor": diretor,
                "perfil_diretor": perfil_diretor,
                "escola_id": escola.id,
                "diretor_id": diretor.id,
            }

        except IntegrityError:
            db.session.rollback()

            return {
                "sucesso": False,
                "mensagem": (
                    "Não foi possível criar a escola porque existem "
                    "dados duplicados ou inconsistentes."
                )
            }

        except ValueError as erro:
            db.session.rollback()

            return {
                "sucesso": False,
                "mensagem": str(erro)
            }

        except SQLAlchemyError:
            db.session.rollback()

            return {
                "sucesso": False,
                "mensagem": (
                    "Ocorreu um erro de base de dados ao criar "
                    "a escola e o Diretor."
                )
            }

        except Exception:
            db.session.rollback()

            return {
                "sucesso": False,
                "mensagem": (
                    "Ocorreu um erro inesperado ao criar a escola "
                    "e o Diretor."
                )
            }