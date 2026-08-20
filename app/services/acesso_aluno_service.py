import re
import secrets
import string
import unicodedata

from flask import current_app
from sqlalchemy.exc import (
    IntegrityError,
    SQLAlchemyError,
)

from app.extensions import db
from app.models import (
    Aluno,
    Perfil,
    Utilizador,
)


class AcessoAlunoService:
    """
    Motor responsável pelo acesso do aluno ao sistema.

    Responsabilidades:
    - garantir o perfil escolar ALUNO;
    - gerar username globalmente único;
    - gerar palavra-passe provisória segura;
    - criar a conta de Utilizador;
    - associar a conta ao cadastro permanente do aluno;
    - reutilizar a conta existente em rematrículas;
    - nunca guardar a palavra-passe provisória em texto simples.

    A conta pertence ao aluno, não à matrícula.
    """

    CODIGO_PERFIL_ALUNO = "ALUNO"

    # =========================================================
    # NORMALIZAÇÃO
    # =========================================================

    @staticmethod
    def limpar_texto(valor):
        if valor is None:
            return ""

        return str(valor).strip()

    @staticmethod
    def normalizar_slug(valor):
        valor = AcessoAlunoService.limpar_texto(
            valor
        )

        valor = unicodedata.normalize(
            "NFKD",
            valor,
        )

        valor = "".join(
            caractere
            for caractere in valor
            if not unicodedata.combining(
                caractere
            )
        )

        valor = valor.lower()

        valor = re.sub(
            r"[^a-z0-9]+",
            ".",
            valor,
        )

        valor = re.sub(
            r"\.+",
            ".",
            valor,
        )

        return valor.strip(".")

    # =========================================================
    # PERFIL ALUNO
    # =========================================================

    @staticmethod
    def obter_perfil_aluno(
        *,
        escola_id,
    ):
        return (
            db.session.execute(
                db.select(Perfil).where(
                    Perfil.escola_id == escola_id,
                    Perfil.codigo
                    == AcessoAlunoService.CODIGO_PERFIL_ALUNO,
                    Perfil.e_global.is_(False),
                )
            )
            .scalar_one_or_none()
        )

    @staticmethod
    def garantir_perfil_aluno(
        *,
        escola_id,
    ):
        """
        Garante a existência do perfil ALUNO na escola.

        É idempotente:
        se o perfil já existir, apenas o reutiliza.
        """

        perfil = (
            AcessoAlunoService
            .obter_perfil_aluno(
                escola_id=escola_id,
            )
        )

        if perfil is not None:
            if perfil.estado != "ativo":
                perfil.estado = "ativo"

            if not perfil.e_sistema:
                perfil.e_sistema = True

            if perfil.e_admin:
                perfil.e_admin = False

            db.session.flush()

            return {
                "sucesso": True,
                "perfil": perfil,
                "criado": False,
            }

        perfil = Perfil(
            escola_id=escola_id,
            codigo=(
                AcessoAlunoService
                .CODIGO_PERFIL_ALUNO
            ),
            nome="Aluno",
            descricao=(
                "Perfil de sistema destinado "
                "ao acesso dos alunos."
            ),
            cor="primary",
            icone="bi-mortarboard",
            e_global=False,
            e_sistema=True,
            e_admin=False,
            estado="ativo",
        )

        db.session.add(
            perfil
        )

        db.session.flush()

        return {
            "sucesso": True,
            "perfil": perfil,
            "criado": True,
        }

    # =========================================================
    # USERNAME
    # =========================================================

    @staticmethod
    def username_existe(
        username,
    ):
        return (
            db.session.execute(
                db.select(
                    Utilizador.id
                ).where(
                    Utilizador.username
                    == username
                )
            )
            .scalar_one_or_none()
            is not None
        )

    @staticmethod
    def gerar_username(
        *,
        aluno,
    ):
        """
        Exemplo:
        yara.soleca.esc001
        """

        primeiro_nome = (
            AcessoAlunoService
            .normalizar_slug(
                aluno.nome
            )
        )

        apelido = (
            AcessoAlunoService
            .normalizar_slug(
                aluno.sobrenome
            )
        )

        ultimo_apelido = (
            apelido.split(".")[-1]
            if apelido
            else ""
        )

        codigo_escola = ""

        if aluno.escola is not None:
            codigo_escola = (
                AcessoAlunoService
                .normalizar_slug(
                    aluno.escola.codigo
                )
            )

        partes = [
            primeiro_nome,
            ultimo_apelido,
            codigo_escola,
        ]

        base = ".".join(
            parte
            for parte in partes
            if parte
        )

        if not base:
            base = (
                f"aluno.{aluno.id}"
            )

        # username possui limite de 80 caracteres.
        base = base[:70]

        if not (
            AcessoAlunoService
            .username_existe(
                base
            )
        ):
            return base

        contador = 2

        while True:
            sufixo = (
                f".{contador}"
            )

            limite_base = (
                80
                - len(sufixo)
            )

            candidato = (
                base[:limite_base]
                + sufixo
            )

            if not (
                AcessoAlunoService
                .username_existe(
                    candidato
                )
            ):
                return candidato

            contador += 1

    # =========================================================
    # PASSWORD PROVISÓRIA
    # =========================================================

    @staticmethod
    def gerar_password_provisoria(
        tamanho=12,
    ):
        """
        Gera password utilizando secrets.

        Garante:
        - maiúscula;
        - minúscula;
        - número;
        - carácter especial.
        """

        tamanho = max(
            int(tamanho),
            10,
        )

        maiusculas = (
            string.ascii_uppercase
        )

        minusculas = (
            string.ascii_lowercase
        )

        numeros = (
            string.digits
        )

        especiais = (
            "!@#$%&*"
        )

        caracteres = (
            maiusculas
            + minusculas
            + numeros
            + especiais
        )

        password = [
            secrets.choice(
                maiusculas
            ),
            secrets.choice(
                minusculas
            ),
            secrets.choice(
                numeros
            ),
            secrets.choice(
                especiais
            ),
        ]

        while len(password) < tamanho:
            password.append(
                secrets.choice(
                    caracteres
                )
            )

        secrets.SystemRandom().shuffle(
            password
        )

        return "".join(
            password
        )

    # =========================================================
    # CONTA EXISTENTE
    # =========================================================

    @staticmethod
    def validar_conta_existente(
        *,
        aluno,
    ):
        """
        Retorna a conta já associada ao aluno.

        Não gera nova password.
        """

        if aluno.utilizador_id is None:
            return {
                "sucesso": True,
                "utilizador": None,
                "existente": False,
            }

        utilizador = db.session.get(
            Utilizador,
            aluno.utilizador_id,
        )

        if utilizador is None:
            # A referência ficou inconsistente.
            aluno.utilizador_id = None
            aluno.possui_acesso_sistema = False

            db.session.flush()

            return {
                "sucesso": True,
                "utilizador": None,
                "existente": False,
            }

        if (
            utilizador.escola_id
            != aluno.escola_id
        ):
            return {
                "sucesso": False,
                "mensagem": (
                    "A conta associada ao aluno "
                    "pertence a outra escola."
                ),
            }

        aluno.possui_acesso_sistema = True

        db.session.flush()

        return {
            "sucesso": True,
            "utilizador": utilizador,
            "existente": True,
        }

    # =========================================================
    # PROVISIONAMENTO
    # =========================================================

    @staticmethod
    def provisionar(
        *,
        aluno,
        commit=True,
    ):
        """
        Garante uma conta de acesso para o aluno.

        Idempotência:
        - aluno com conta -> reutiliza;
        - aluno sem conta -> cria;
        - rematrícula não cria novo Utilizador.

        A password_provisoria só é devolvida quando
        uma conta acaba de ser criada.
        """

        if aluno is None:
            return {
                "sucesso": False,
                "mensagem": (
                    "Aluno inválido para "
                    "provisionamento de acesso."
                ),
            }

        if aluno.id is None:
            return {
                "sucesso": False,
                "mensagem": (
                    "O aluno deve estar guardado "
                    "antes da criação do acesso."
                ),
            }

        if aluno.estado != "ativo":
            return {
                "sucesso": False,
                "mensagem": (
                    "O aluno deve estar ativo "
                    "para possuir acesso ao sistema."
                ),
            }

        try:
            conta_existente = (
                AcessoAlunoService
                .validar_conta_existente(
                    aluno=aluno,
                )
            )

            if not conta_existente[
                "sucesso"
            ]:
                return conta_existente

            if conta_existente[
                "existente"
            ]:
                utilizador = (
                    conta_existente[
                        "utilizador"
                    ]
                )

                return {
                    "sucesso": True,
                    "mensagem": (
                        "O aluno já possui "
                        "acesso ao sistema."
                    ),
                    "aluno": aluno,
                    "utilizador": utilizador,
                    "utilizador_id": (
                        utilizador.id
                    ),
                    "username": (
                        utilizador.username
                    ),
                    "password_provisoria": None,
                    "criou_acesso": False,
                }

            resultado_perfil = (
                AcessoAlunoService
                .garantir_perfil_aluno(
                    escola_id=(
                        aluno.escola_id
                    ),
                )
            )

            if not resultado_perfil[
                "sucesso"
            ]:
                return resultado_perfil

            perfil = (
                resultado_perfil[
                    "perfil"
                ]
            )

            username = (
                AcessoAlunoService
                .gerar_username(
                    aluno=aluno,
                )
            )

            password_provisoria = (
                AcessoAlunoService
                .gerar_password_provisoria()
            )

            utilizador = Utilizador(
                escola_id=(
                    aluno.escola_id
                ),
                perfil_id=(
                    perfil.id
                ),
                nome=(
                    aluno.nome
                ),
                apelido=(
                    aluno.sobrenome
                ),
                username=(
                    username
                ),
                email=(
                    aluno.email
                ),
                telefone=(
                    aluno.telefone
                ),
                estado="ativo",
                deve_alterar_password=True,
            )

            utilizador.definir_password(
                password_provisoria,
                exigir_alteracao=True,
            )

            db.session.add(
                utilizador
            )

            db.session.flush()

            utilizador.validar_escopo()

            aluno.utilizador_id = (
                utilizador.id
            )

            aluno.possui_acesso_sistema = (
                True
            )

            db.session.flush()

            if commit:
                db.session.commit()

            return {
                "sucesso": True,
                "mensagem": (
                    "Acesso do aluno criado "
                    "com sucesso."
                ),
                "aluno": aluno,
                "utilizador": utilizador,
                "utilizador_id": (
                    utilizador.id
                ),
                "username": username,
                "password_provisoria": (
                    password_provisoria
                ),
                "criou_acesso": True,
            }

        except IntegrityError as erro:
            db.session.rollback()

            current_app.logger.exception(
                (
                    "Erro de integridade ao criar "
                    "acesso do aluno: %s"
                ),
                erro,
            )

            return {
                "sucesso": False,
                "mensagem": (
                    "Não foi possível criar o acesso "
                    "do aluno porque existe um conflito "
                    "de username, e-mail ou perfil."
                ),
            }

        except SQLAlchemyError as erro:
            db.session.rollback()

            current_app.logger.exception(
                (
                    "Erro de base de dados ao criar "
                    "acesso do aluno: %s"
                ),
                erro,
            )

            return {
                "sucesso": False,
                "mensagem": (
                    "Não foi possível criar "
                    "o acesso do aluno."
                ),
            }

        except Exception as erro:
            db.session.rollback()

            current_app.logger.exception(
                (
                    "Erro inesperado ao criar "
                    "acesso do aluno: %s"
                ),
                erro,
            )

            return {
                "sucesso": False,
                "mensagem": (
                    "Não foi possível criar "
                    "o acesso do aluno."
                ),
            }