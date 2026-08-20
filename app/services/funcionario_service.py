import re
import secrets
import string
import unicodedata

from datetime import (
    date,
    datetime,
)

from decimal import (
    Decimal,
    InvalidOperation,
)

from flask import current_app

from sqlalchemy.exc import (
    IntegrityError,
    SQLAlchemyError,
)

from app.extensions import db

from app.models import (
    Cargo,
    Departamento,
    Funcao,
    Funcionario,
    Perfil,
    Utilizador,
    VinculoFuncionario,
)

from app.services.consumo_recursos_service import (
    ConsumoRecursosService,
)

from app.services.onboarding_service import (
    OnboardingService,
)


class FuncionarioService:
    """
    Motor central de gestão de funcionários.

    Responsabilidades:
    - validar dados pessoais;
    - validar vínculo profissional;
    - validar estrutura organizacional;
    - validar limite contratado;
    - criar funcionário;
    - criar vínculo;
    - criar acesso ao sistema opcional;
    - gerar username;
    - gerar password provisória;
    - associar perfil;
    - consumir LIMITE_FUNCIONARIOS;
    - integrar com onboarding.
    """

    CODIGO_RECURSO_FUNCIONARIOS = (
        "LIMITE_FUNCIONARIOS"
    )

    TIPOS_VINCULO = {
        "contrato",
        "efetivo",
        "temporario",
        "prestacao_servico",
        "estagio",
        "outro",
    }

    REGIMES_TRABALHO = {
        "tempo_integral",
        "tempo_parcial",
        "por_turno",
        "horista",
        "outro",
    }

    ESTADOS_FUNCIONARIO = {
        "ativo",
        "inativo",
        "arquivado",
    }

    ESTADOS_VINCULO = {
        "ativo",
        "suspenso",
        "terminado",
    }

    # =========================================================
    # AUXILIARES
    # =========================================================

    @staticmethod
    def limpar_texto(
        valor,
    ):

        if valor is None:
            return None

        valor = str(
            valor
        ).strip()

        return valor or None

    @staticmethod
    def converter_booleano(
        valor,
        padrao=False,
    ):

        if valor is None:
            return padrao

        if isinstance(
            valor,
            bool,
        ):
            return valor

        return (
            str(
                valor
            )
            .strip()
            .lower()
            in {
                "1",
                "true",
                "sim",
                "yes",
                "on",
            }
        )

    @staticmethod
    def converter_data(
        valor,
    ):

        if valor is None:
            return None

        if isinstance(
            valor,
            datetime,
        ):
            return valor.date()

        if isinstance(
            valor,
            date,
        ):
            return valor

        valor = str(
            valor
        ).strip()

        if not valor:
            return None

        try:

            return datetime.strptime(
                valor,
                "%Y-%m-%d",
            ).date()

        except ValueError:
            return None

    @staticmethod
    def converter_decimal(
        valor,
        *,
        permite_nulo=True,
    ):

        if valor is None:

            if permite_nulo:
                return None

            return Decimal(
                "0.00"
            )

        if isinstance(
            valor,
            Decimal,
        ):
            return valor

        valor = str(
            valor
        ).strip()

        if not valor:

            if permite_nulo:
                return None

            return Decimal(
                "0.00"
            )

        valor = valor.replace(
            " ",
            "",
        )

        if (
            "," in valor
            and "." not in valor
        ):
            valor = valor.replace(
                ",",
                ".",
            )

        try:

            return Decimal(
                valor
            ).quantize(
                Decimal(
                    "0.01"
                )
            )

        except (
            InvalidOperation,
            ValueError,
        ):
            return None

    @staticmethod
    def converter_inteiro(
        valor,
    ):

        if valor in {
            None,
            "",
        }:
            return None

        try:

            return int(
                valor
            )

        except (
            TypeError,
            ValueError,
        ):
            return None

    @staticmethod
    def normalizar_slug(
        valor,
    ):

        valor = (
            FuncionarioService
            .limpar_texto(
                valor
            )
            or ""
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

        return valor.strip(
            "."
        )

    # =========================================================
    # CÓDIGO INTERNO
    # =========================================================

    @staticmethod
    def gerar_proximo_codigo(
        escola_id,
    ):

        codigos = (
            db.session.execute(
                db.select(
                    Funcionario.codigo
                )
                .where(
                    Funcionario.escola_id
                    == escola_id,
                    Funcionario.codigo.like(
                        "FUN%"
                    ),
                )
            )
            .scalars()
            .all()
        )

        maior = 0

        for codigo in codigos:

            if not codigo:
                continue

            codigo = str(
                codigo
            ).upper()

            if not codigo.startswith(
                "FUN"
            ):
                continue

            numero = codigo[
                3:
            ]

            if not numero.isdigit():
                continue

            maior = max(
                maior,
                int(
                    numero
                ),
            )

        return (
            f"FUN{maior + 1:04d}"
        )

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
                )
                .where(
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
        nome,
        sobrenome,
        codigo_escola,
    ):

        primeiro_nome = (
            FuncionarioService
            .normalizar_slug(
                nome
            )
        )

        apelidos = (
            FuncionarioService
            .normalizar_slug(
                sobrenome
            )
        )

        ultimo_apelido = (
            apelidos.split(
                "."
            )[-1]
            if apelidos
            else ""
        )

        codigo_escola = (
            FuncionarioService
            .normalizar_slug(
                codigo_escola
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
            base = "utilizador"

        base = base[
            :70
        ]

        if not (
            FuncionarioService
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
                - len(
                    sufixo
                )
            )

            candidato = (
                base[
                    :limite_base
                ]
                + sufixo
            )

            if not (
                FuncionarioService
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

        tamanho = max(
            int(
                tamanho
            ),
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

        while len(
            password
        ) < tamanho:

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
    # PERFIS
    # =========================================================

    PERFIL_SUGERIDO_POR_CARGO = {
        "DIRETOR": "DIRETOR",
        "SUBDIRETOR": "SUBDIRETOR",
        "COORDENADOR_PEDAGOGICO": "COORDENADOR_PEDAGOGICO",
        "PROFESSOR": "PROFESSOR",
        "EDUCADOR": "PROFESSOR",
        "SECRETARIO": "SECRETARIA",
        "TECNICO_SECRETARIA": "SECRETARIA",
        "ADMINISTRADOR": "FINANCEIRO",
        "CONTABILISTA": "FINANCEIRO",
        "TESOUREIRO": "FINANCEIRO",
        "RESPONSAVEL_RH": "RECURSOS_HUMANOS",
        "TECNICO_RH": "RECURSOS_HUMANOS",
        "BIBLIOTECARIO": "BIBLIOTECA",
        "TECNICO_INFORMATICA": "TECNOLOGIA",
        "MOTORISTA": "SERVICOS_GERAIS",
        "SEGURANCA": "SERVICOS_GERAIS",
        "AUXILIAR": "SERVICOS_GERAIS",
    }

    PERFIL_SUGERIDO_POR_FUNCAO = {
        "COORDENACAO_PEDAGOGICA": "COORDENADOR_PEDAGOGICO",
        "DOCENCIA": "PROFESSOR",
        "GESTAO_SECRETARIA": "SECRETARIA",
        "ATENDIMENTO_SECRETARIA": "SECRETARIA",
        "ADMINISTRACAO": "FINANCEIRO",
        "CONTABILIDADE": "FINANCEIRO",
        "TESOURARIA": "FINANCEIRO",
        "GESTAO_RH": "RECURSOS_HUMANOS",
        "GESTAO_BIBLIOTECA": "BIBLIOTECA",
        "SUPORTE_TECNOLOGICO": "TECNOLOGIA",
        "TRANSPORTE": "SERVICOS_GERAIS",
        "SEGURANCA_ESCOLAR": "SERVICOS_GERAIS",
        "SERVICOS_AUXILIARES": "SERVICOS_GERAIS",
        # Por segurança, uma função genérica de gestão escolar
        # nunca promove automaticamente alguém a Diretor.
        "GESTAO_ESCOLAR": "FUNCIONARIO",
    }

    @staticmethod
    def listar_perfis_escola(
        escola_id,
    ):

        return (
            db.session.execute(
                db.select(
                    Perfil
                )
                .where(
                    Perfil.escola_id
                    == escola_id,
                    Perfil.e_global.is_(
                        False
                    ),
                    Perfil.estado
                    == "ativo",
                )
                .order_by(
                    Perfil.nome.asc()
                )
            )
            .scalars()
            .all()
        )

    @staticmethod
    def sugerir_perfil_acesso(
        *,
        escola_id,
        cargo_id=None,
        funcao_id=None,
    ):
        """
        Sugere um perfil de acesso a partir do cargo e da função.

        Regras:
        - o cargo tem prioridade sobre a função;
        - apenas entidades ativas da própria escola são consideradas;
        - a sugestão nunca substitui a validação final do perfil;
        - o Diretor pode alterar manualmente a sugestão no formulário.
        """

        cargo_id = (
            FuncionarioService
            .converter_inteiro(
                cargo_id
            )
        )

        funcao_id = (
            FuncionarioService
            .converter_inteiro(
                funcao_id
            )
        )

        codigo_perfil = None
        origem = None
        cargo = None
        funcao = None

        if cargo_id is not None:

            cargo = db.session.get(
                Cargo,
                cargo_id,
            )

            if (
                cargo is not None
                and cargo.escola_id == escola_id
                and cargo.estado == "ativo"
            ):

                codigo_perfil = (
                    FuncionarioService
                    .PERFIL_SUGERIDO_POR_CARGO
                    .get(
                        str(
                            cargo.codigo or ""
                        ).strip().upper()
                    )
                )

                if codigo_perfil:
                    origem = "cargo"

        if (
            not codigo_perfil
            and funcao_id is not None
        ):

            funcao = db.session.get(
                Funcao,
                funcao_id,
            )

            if (
                funcao is not None
                and funcao.escola_id == escola_id
                and funcao.estado == "ativo"
            ):

                codigo_perfil = (
                    FuncionarioService
                    .PERFIL_SUGERIDO_POR_FUNCAO
                    .get(
                        str(
                            funcao.codigo or ""
                        ).strip().upper()
                    )
                )

                if codigo_perfil:
                    origem = "funcao"

        if not codigo_perfil:
            codigo_perfil = "FUNCIONARIO"
            origem = "padrao"

        perfil = (
            db.session.execute(
                db.select(
                    Perfil
                )
                .where(
                    Perfil.escola_id == escola_id,
                    Perfil.codigo == codigo_perfil,
                    Perfil.e_global.is_(False),
                    Perfil.estado == "ativo",
                )
            )
            .scalar_one_or_none()
        )

        # Algumas escolas podem ainda não ter o catálogo
        # completo. Nessa situação devolvemos apenas o código
        # esperado e não forçamos qualquer perfil inexistente.
        return {
            "sucesso": True,
            "perfil": perfil,
            "perfil_id": (
                perfil.id
                if perfil is not None
                else None
            ),
            "perfil_codigo": codigo_perfil,
            "perfil_nome": (
                perfil.nome
                if perfil is not None
                else None
            ),
            "origem": origem,
            "cargo": cargo,
            "funcao": funcao,
        }

    @staticmethod
    def obter_perfil_escolar(
        *,
        escola_id,
        perfil_id,
    ):

        perfil_id = (
            FuncionarioService
            .converter_inteiro(
                perfil_id
            )
        )

        if perfil_id is None:

            return {
                "sucesso": False,
                "mensagem": (
                    "Selecione um perfil "
                    "válido."
                ),
                "perfil": None,
            }

        perfil = db.session.get(
            Perfil,
            perfil_id,
        )

        if perfil is None:

            return {
                "sucesso": False,
                "mensagem": (
                    "Perfil não encontrado."
                ),
                "perfil": None,
            }

        if perfil.estado != "ativo":

            return {
                "sucesso": False,
                "mensagem": (
                    "O perfil selecionado "
                    "não está ativo."
                ),
                "perfil": None,
            }

        if perfil.e_global:

            return {
                "sucesso": False,
                "mensagem": (
                    "Um funcionário escolar "
                    "não pode utilizar um "
                    "perfil global."
                ),
                "perfil": None,
            }

        if (
            perfil.escola_id
            != escola_id
        ):

            return {
                "sucesso": False,
                "mensagem": (
                    "O perfil selecionado "
                    "não pertence à escola."
                ),
                "perfil": None,
            }

        return {
            "sucesso": True,
            "mensagem": None,
            "perfil": perfil,
        }

    # =========================================================
    # ESTRUTURA ORGANIZACIONAL
    # =========================================================

    @staticmethod
    def listar_departamentos(
        escola_id,
    ):

        return (
            db.session.execute(
                db.select(
                    Departamento
                )
                .where(
                    Departamento.escola_id
                    == escola_id,
                    Departamento.estado
                    == "ativo",
                )
                .order_by(
                    Departamento.ordem.asc(),
                    Departamento.nome.asc(),
                )
            )
            .scalars()
            .all()
        )

    @staticmethod
    def listar_cargos(
        escola_id,
        *,
        departamento_id=None,
    ):

        consulta = (
            db.select(
                Cargo
            )
            .where(
                Cargo.escola_id
                == escola_id,
                Cargo.estado
                == "ativo",
            )
        )

        if departamento_id:

            consulta = (
                consulta.where(
                    Cargo.departamento_id
                    == departamento_id
                )
            )

        return (
            db.session.execute(
                consulta.order_by(
                    Cargo.ordem.asc(),
                    Cargo.nome.asc(),
                )
            )
            .scalars()
            .all()
        )

    @staticmethod
    def listar_funcoes(
        escola_id,
        *,
        departamento_id=None,
    ):

        consulta = (
            db.select(
                Funcao
            )
            .where(
                Funcao.escola_id
                == escola_id,
                Funcao.estado
                == "ativo",
            )
        )

        if departamento_id:

            consulta = (
                consulta.where(
                    Funcao.departamento_id
                    == departamento_id
                )
            )

        return (
            db.session.execute(
                consulta.order_by(
                    Funcao.ordem.asc(),
                    Funcao.nome.asc(),
                )
            )
            .scalars()
            .all()
        )

    @staticmethod
    def validar_estrutura_organizacional(
        *,
        escola_id,
        departamento_id,
        cargo_id,
        funcao_id=None,
    ):
        """
        Valida:
        - departamento existe;
        - pertence à escola;
        - está ativo;
        - cargo existe;
        - pertence à escola;
        - pertence ao departamento;
        - função opcional existe;
        - função pertence ao departamento.
        """

        departamento_id = (
            FuncionarioService
            .converter_inteiro(
                departamento_id
            )
        )

        cargo_id = (
            FuncionarioService
            .converter_inteiro(
                cargo_id
            )
        )

        funcao_id = (
            FuncionarioService
            .converter_inteiro(
                funcao_id
            )
        )

        if departamento_id is None:

            return {
                "sucesso": False,
                "mensagem": (
                    "Selecione um departamento."
                ),
            }

        if cargo_id is None:

            return {
                "sucesso": False,
                "mensagem": (
                    "Selecione um cargo."
                ),
            }

        departamento = db.session.get(
            Departamento,
            departamento_id,
        )

        if (
            departamento is None
            or departamento.escola_id
            != escola_id
        ):

            return {
                "sucesso": False,
                "mensagem": (
                    "Departamento inválido."
                ),
            }

        if departamento.estado != "ativo":

            return {
                "sucesso": False,
                "mensagem": (
                    "O departamento selecionado "
                    "não está ativo."
                ),
            }

        cargo = db.session.get(
            Cargo,
            cargo_id,
        )

        if (
            cargo is None
            or cargo.escola_id
            != escola_id
        ):

            return {
                "sucesso": False,
                "mensagem": (
                    "Cargo inválido."
                ),
            }

        if cargo.estado != "ativo":

            return {
                "sucesso": False,
                "mensagem": (
                    "O cargo selecionado "
                    "não está ativo."
                ),
            }

        if (
            cargo.departamento_id
            != departamento.id
        ):

            return {
                "sucesso": False,
                "mensagem": (
                    "O cargo selecionado "
                    "não pertence ao "
                    "departamento escolhido."
                ),
            }

        funcao = None

        if funcao_id is not None:

            funcao = db.session.get(
                Funcao,
                funcao_id,
            )

            if (
                funcao is None
                or funcao.escola_id
                != escola_id
            ):

                return {
                    "sucesso": False,
                    "mensagem": (
                        "Função inválida."
                    ),
                }

            if funcao.estado != "ativo":

                return {
                    "sucesso": False,
                    "mensagem": (
                        "A função selecionada "
                        "não está ativa."
                    ),
                }

            if (
                funcao.departamento_id
                is not None
                and funcao.departamento_id
                != departamento.id
            ):

                return {
                    "sucesso": False,
                    "mensagem": (
                        "A função selecionada "
                        "não pertence ao "
                        "departamento escolhido."
                    ),
                }

        return {
            "sucesso": True,
            "departamento": (
                departamento
            ),
            "cargo": cargo,
            "funcao": funcao,
        }

    # =========================================================
    # VALIDAÇÃO FUNCIONÁRIO
    # =========================================================

    @staticmethod
    def validar_funcionario(
        dados,
    ):

        nome = (
            FuncionarioService
            .limpar_texto(
                dados.get(
                    "nome"
                )
            )
        )

        sobrenome = (
            FuncionarioService
            .limpar_texto(
                dados.get(
                    "sobrenome"
                )
            )
        )

        if not nome:

            return {
                "sucesso": False,
                "mensagem": (
                    "Informe o nome "
                    "do funcionário."
                ),
            }

        if not sobrenome:

            return {
                "sucesso": False,
                "mensagem": (
                    "Informe o sobrenome "
                    "do funcionário."
                ),
            }

        data_nascimento = (
            FuncionarioService
            .converter_data(
                dados.get(
                    "data_nascimento"
                )
            )
        )

        if (
            dados.get(
                "data_nascimento"
            )
            and data_nascimento
            is None
        ):

            return {
                "sucesso": False,
                "mensagem": (
                    "Informe uma data de "
                    "nascimento válida."
                ),
            }

        if (
            data_nascimento
            and data_nascimento
            > date.today()
        ):

            return {
                "sucesso": False,
                "mensagem": (
                    "A data de nascimento "
                    "não pode estar no futuro."
                ),
            }

        ano_conclusao = (
            FuncionarioService
            .converter_inteiro(
                dados.get(
                    "ano_conclusao_formacao"
                )
            )
        )

        provincia_id = (
            FuncionarioService
            .converter_inteiro(
                dados.get(
                    "provincia_id"
                )
            )
        )

        municipio_id = (
            FuncionarioService
            .converter_inteiro(
                dados.get(
                    "municipio_id"
                )
            )
        )

        return {
            "sucesso": True,
            "dados": {
                "nome": nome,
                "sobrenome": (
                    sobrenome
                ),
                "nome_completo": (
                    f"{nome} "
                    f"{sobrenome}"
                ).strip(),
                "tipo_documento": (
                    FuncionarioService
                    .limpar_texto(
                        dados.get(
                            "tipo_documento"
                        )
                    )
                ),
                "numero_documento": (
                    FuncionarioService
                    .limpar_texto(
                        dados.get(
                            "numero_documento"
                        )
                    )
                ),
                "nif": (
                    FuncionarioService
                    .limpar_texto(
                        dados.get(
                            "nif"
                        )
                    )
                ),
                "numero_seguranca_social": (
                    FuncionarioService
                    .limpar_texto(
                        dados.get(
                            "numero_seguranca_social"
                        )
                    )
                ),
                "data_nascimento": (
                    data_nascimento
                ),
                "sexo": (
                    FuncionarioService
                    .limpar_texto(
                        dados.get(
                            "sexo"
                        )
                    )
                ),
                "estado_civil": (
                    FuncionarioService
                    .limpar_texto(
                        dados.get(
                            "estado_civil"
                        )
                    )
                ),
                "nacionalidade": (
                    FuncionarioService
                    .limpar_texto(
                        dados.get(
                            "nacionalidade"
                        )
                    )
                    or "Angolana"
                ),
                "naturalidade": (
                    FuncionarioService
                    .limpar_texto(
                        dados.get(
                            "naturalidade"
                        )
                    )
                ),
                "email": (
                    FuncionarioService
                    .limpar_texto(
                        dados.get(
                            "email"
                        )
                    )
                ),
                "telefone": (
                    FuncionarioService
                    .limpar_texto(
                        dados.get(
                            "telefone"
                        )
                    )
                ),
                "telefone_alternativo": (
                    FuncionarioService
                    .limpar_texto(
                        dados.get(
                            "telefone_alternativo"
                        )
                    )
                ),
                "contacto_emergencia_nome": (
                    FuncionarioService
                    .limpar_texto(
                        dados.get(
                            "contacto_emergencia_nome"
                        )
                    )
                ),
                "contacto_emergencia_parentesco": (
                    FuncionarioService
                    .limpar_texto(
                        dados.get(
                            "contacto_emergencia_parentesco"
                        )
                    )
                ),
                "contacto_emergencia_telefone": (
                    FuncionarioService
                    .limpar_texto(
                        dados.get(
                            "contacto_emergencia_telefone"
                        )
                    )
                ),
                "pais": (
                    FuncionarioService
                    .limpar_texto(
                        dados.get(
                            "pais"
                        )
                    )
                    or "Angola"
                ),
                "provincia_id": (
                    provincia_id
                ),
                "municipio_id": (
                    municipio_id
                ),
                "endereco": (
                    FuncionarioService
                    .limpar_texto(
                        dados.get(
                            "endereco"
                        )
                    )
                ),
                "categoria_profissional": (
                    FuncionarioService
                    .limpar_texto(
                        dados.get(
                            "categoria_profissional"
                        )
                    )
                ),
                "especialidade": (
                    FuncionarioService
                    .limpar_texto(
                        dados.get(
                            "especialidade"
                        )
                    )
                ),
                "habilitacao_academica": (
                    FuncionarioService
                    .limpar_texto(
                        dados.get(
                            "habilitacao_academica"
                        )
                    )
                ),
                "instituicao_formacao": (
                    FuncionarioService
                    .limpar_texto(
                        dados.get(
                            "instituicao_formacao"
                        )
                    )
                ),
                "ano_conclusao_formacao": (
                    ano_conclusao
                ),
                "observacoes": (
                    FuncionarioService
                    .limpar_texto(
                        dados.get(
                            "observacoes"
                        )
                    )
                ),
            },
        }

    # =========================================================
    # VALIDAÇÃO VÍNCULO
    # =========================================================

    @staticmethod
    def validar_vinculo(
        *,
        escola_id,
        dados,
    ):

        estrutura = (
            FuncionarioService
            .validar_estrutura_organizacional(
                escola_id=(
                    escola_id
                ),
                departamento_id=(
                    dados.get(
                        "departamento_id"
                    )
                ),
                cargo_id=(
                    dados.get(
                        "cargo_id"
                    )
                ),
                funcao_id=(
                    dados.get(
                        "funcao_id"
                    )
                ),
            )
        )

        if not estrutura[
            "sucesso"
        ]:

            return estrutura

        tipo_vinculo = (
            FuncionarioService
            .limpar_texto(
                dados.get(
                    "tipo_vinculo"
                )
            )
            or "contrato"
        ).lower()

        if (
            tipo_vinculo
            not in FuncionarioService
            .TIPOS_VINCULO
        ):

            return {
                "sucesso": False,
                "mensagem": (
                    "Tipo de vínculo "
                    "inválido."
                ),
            }

        regime_trabalho = (
            FuncionarioService
            .limpar_texto(
                dados.get(
                    "regime_trabalho"
                )
            )
        )

        if (
            regime_trabalho
            and regime_trabalho
            not in FuncionarioService
            .REGIMES_TRABALHO
        ):

            return {
                "sucesso": False,
                "mensagem": (
                    "Regime de trabalho "
                    "inválido."
                ),
            }

        data_admissao = (
            FuncionarioService
            .converter_data(
                dados.get(
                    "data_admissao"
                )
            )
        )

        if data_admissao is None:

            return {
                "sucesso": False,
                "mensagem": (
                    "Informe uma data "
                    "de admissão válida."
                ),
            }

        data_inicio = (
            FuncionarioService
            .converter_data(
                dados.get(
                    "data_inicio"
                )
            )
            or data_admissao
        )

        data_fim = (
            FuncionarioService
            .converter_data(
                dados.get(
                    "data_fim"
                )
            )
        )

        if (
            data_fim
            and data_fim
            < data_inicio
        ):

            return {
                "sucesso": False,
                "mensagem": (
                    "A data de término "
                    "não pode ser anterior "
                    "à data de início."
                ),
            }

        periodo_experimental = (
            FuncionarioService
            .converter_data(
                dados.get(
                    "periodo_experimental_ate"
                )
            )
        )

        salario = (
            FuncionarioService
            .converter_decimal(
                dados.get(
                    "salario_base"
                )
            )
        )

        if (
            salario is not None
            and salario < 0
        ):

            return {
                "sucesso": False,
                "mensagem": (
                    "O salário não pode "
                    "ser negativo."
                ),
            }

        carga_horaria = (
            FuncionarioService
            .converter_decimal(
                dados.get(
                    "carga_horaria_semanal"
                )
            )
        )

        if (
            carga_horaria is not None
            and carga_horaria < 0
        ):

            return {
                "sucesso": False,
                "mensagem": (
                    "A carga horária "
                    "não pode ser negativa."
                ),
            }

        return {
            "sucesso": True,
            "dados": {
                "departamento_id": (
                    estrutura[
                        "departamento"
                    ].id
                ),
                "cargo_id": (
                    estrutura[
                        "cargo"
                    ].id
                ),
                "funcao_id": (
                    estrutura[
                        "funcao"
                    ].id
                    if estrutura[
                        "funcao"
                    ]
                    else None
                ),
                "tipo_vinculo": (
                    tipo_vinculo
                ),
                "numero_contrato": (
                    FuncionarioService
                    .limpar_texto(
                        dados.get(
                            "numero_contrato"
                        )
                    )
                ),
                "data_admissao": (
                    data_admissao
                ),
                "data_inicio": (
                    data_inicio
                ),
                "data_fim": (
                    data_fim
                ),
                "periodo_experimental_ate": (
                    periodo_experimental
                ),
                "regime_trabalho": (
                    regime_trabalho
                ),
                "carga_horaria_semanal": (
                    carga_horaria
                ),
                "salario_base": (
                    salario
                ),
                "moeda": (
                    FuncionarioService
                    .limpar_texto(
                        dados.get(
                            "moeda"
                        )
                    )
                    or "AOA"
                ).upper(),
                "observacoes": (
                    FuncionarioService
                    .limpar_texto(
                        dados.get(
                            "observacoes_vinculo"
                        )
                    )
                ),
            },
            "departamento": (
                estrutura[
                    "departamento"
                ]
            ),
            "cargo": (
                estrutura[
                    "cargo"
                ]
            ),
            "funcao": (
                estrutura[
                    "funcao"
                ]
            ),
        }

    # =========================================================
    # CONSULTAS
    # =========================================================

    @staticmethod
    def obter(
        funcionario_id,
    ):

        return db.session.get(
            Funcionario,
            funcionario_id,
        )

    @staticmethod
    def listar(
        escola_id,
        *,
        apenas_ativos=False,
    ):

        consulta = (
            db.select(
                Funcionario
            )
            .where(
                Funcionario.escola_id
                == escola_id
            )
        )

        if apenas_ativos:

            consulta = (
                consulta.where(
                    Funcionario.estado
                    == "ativo"
                )
            )

        return (
            db.session.execute(
                consulta.order_by(
                    Funcionario
                    .nome_completo
                    .asc()
                )
            )
            .scalars()
            .all()
        )

    @staticmethod
    def contar_ativos(
        escola_id,
    ):

        return (
            db.session.execute(
                db.select(
                    db.func.count(
                        Funcionario.id
                    )
                )
                .where(
                    Funcionario.escola_id
                    == escola_id,
                    Funcionario.estado
                    == "ativo",
                )
            )
            .scalar_one()
        )

    # =========================================================
    # DUPLICAÇÕES
    # =========================================================

    @staticmethod
    def verificar_documento_duplicado(
        *,
        escola_id,
        numero_documento,
    ):

        if not numero_documento:
            return None

        return (
            db.session.execute(
                db.select(
                    Funcionario
                )
                .where(
                    Funcionario.escola_id
                    == escola_id,
                    Funcionario.numero_documento
                    == numero_documento,
                )
            )
            .scalars()
            .first()
        )

    @staticmethod
    def email_utilizador_existe(
        email,
    ):

        if not email:
            return False

        return (
            db.session.execute(
                db.select(
                    Utilizador.id
                )
                .where(
                    Utilizador.email
                    == email
                )
            )
            .scalar_one_or_none()
            is not None
        )

    # =========================================================
    # CRIAÇÃO
    # =========================================================

    @staticmethod
    def criar(
        *,
        escola,
        utilizador,
        dados_funcionario,
        dados_vinculo,
        criar_acesso=False,
        perfil_id=None,
        commit=True,
    ):

        if escola is None:

            return {
                "sucesso": False,
                "mensagem": (
                    "Escola inválida."
                ),
            }

        if utilizador is None:

            return {
                "sucesso": False,
                "mensagem": (
                    "Utilizador inválido."
                ),
            }

        if (
            getattr(
                utilizador,
                "escola_id",
                None,
            )
            != escola.id
        ):

            return {
                "sucesso": False,
                "mensagem": (
                    "O utilizador não "
                    "pertence à escola."
                ),
            }

        criar_acesso = (
            FuncionarioService
            .converter_booleano(
                criar_acesso
            )
        )

        validacao_funcionario = (
            FuncionarioService
            .validar_funcionario(
                dados_funcionario
            )
        )

        if not (
            validacao_funcionario[
                "sucesso"
            ]
        ):

            return (
                validacao_funcionario
            )

        validacao_vinculo = (
            FuncionarioService
            .validar_vinculo(
                escola_id=(
                    escola.id
                ),
                dados=(
                    dados_vinculo
                ),
            )
        )

        if not (
            validacao_vinculo[
                "sucesso"
            ]
        ):

            return (
                validacao_vinculo
            )

        funcionario_dados = (
            validacao_funcionario[
                "dados"
            ]
        )

        vinculo_dados = (
            validacao_vinculo[
                "dados"
            ]
        )

        perfil = None

        if criar_acesso:

            resultado_perfil = (
                FuncionarioService
                .obter_perfil_escolar(
                    escola_id=(
                        escola.id
                    ),
                    perfil_id=(
                        perfil_id
                    ),
                )
            )

            if not (
                resultado_perfil[
                    "sucesso"
                ]
            ):

                return (
                    resultado_perfil
                )

            perfil = (
                resultado_perfil[
                    "perfil"
                ]
            )

            if not (
                funcionario_dados[
                    "email"
                ]
            ):

                return {
                    "sucesso": False,
                    "mensagem": (
                        "Informe o e-mail "
                        "do funcionário para "
                        "criar acesso ao sistema."
                    ),
                }

            if (
                FuncionarioService
                .email_utilizador_existe(
                    funcionario_dados[
                        "email"
                    ]
                )
            ):

                return {
                    "sucesso": False,
                    "mensagem": (
                        "Já existe um utilizador "
                        "com este e-mail."
                    ),
                }

        duplicado = (
            FuncionarioService
            .verificar_documento_duplicado(
                escola_id=(
                    escola.id
                ),
                numero_documento=(
                    funcionario_dados[
                        "numero_documento"
                    ]
                ),
            )
        )

        if duplicado is not None:

            return {
                "sucesso": False,
                "mensagem": (
                    "Já existe um funcionário "
                    "com este documento."
                ),
            }

        try:

            codigo = (
                FuncionarioService
                .gerar_proximo_codigo(
                    escola.id
                )
            )

            funcionario = Funcionario(
                escola_id=(
                    escola.id
                ),
                codigo=codigo,
                nome=(
                    funcionario_dados[
                        "nome"
                    ]
                ),
                sobrenome=(
                    funcionario_dados[
                        "sobrenome"
                    ]
                ),
                nome_completo=(
                    funcionario_dados[
                        "nome_completo"
                    ]
                ),
                tipo_documento=(
                    funcionario_dados[
                        "tipo_documento"
                    ]
                ),
                numero_documento=(
                    funcionario_dados[
                        "numero_documento"
                    ]
                ),
                nif=(
                    funcionario_dados[
                        "nif"
                    ]
                ),
                numero_seguranca_social=(
                    funcionario_dados[
                        "numero_seguranca_social"
                    ]
                ),
                data_nascimento=(
                    funcionario_dados[
                        "data_nascimento"
                    ]
                ),
                sexo=(
                    funcionario_dados[
                        "sexo"
                    ]
                ),
                estado_civil=(
                    funcionario_dados[
                        "estado_civil"
                    ]
                ),
                nacionalidade=(
                    funcionario_dados[
                        "nacionalidade"
                    ]
                ),
                naturalidade=(
                    funcionario_dados[
                        "naturalidade"
                    ]
                ),
                email=(
                    funcionario_dados[
                        "email"
                    ]
                ),
                telefone=(
                    funcionario_dados[
                        "telefone"
                    ]
                ),
                telefone_alternativo=(
                    funcionario_dados[
                        "telefone_alternativo"
                    ]
                ),
                contacto_emergencia_nome=(
                    funcionario_dados[
                        "contacto_emergencia_nome"
                    ]
                ),
                contacto_emergencia_parentesco=(
                    funcionario_dados[
                        "contacto_emergencia_parentesco"
                    ]
                ),
                contacto_emergencia_telefone=(
                    funcionario_dados[
                        "contacto_emergencia_telefone"
                    ]
                ),
                pais=(
                    funcionario_dados[
                        "pais"
                    ]
                ),
                provincia_id=(
                    funcionario_dados[
                        "provincia_id"
                    ]
                ),
                municipio_id=(
                    funcionario_dados[
                        "municipio_id"
                    ]
                ),
                endereco=(
                    funcionario_dados[
                        "endereco"
                    ]
                ),
                categoria_profissional=(
                    funcionario_dados[
                        "categoria_profissional"
                    ]
                ),
                especialidade=(
                    funcionario_dados[
                        "especialidade"
                    ]
                ),
                habilitacao_academica=(
                    funcionario_dados[
                        "habilitacao_academica"
                    ]
                ),
                instituicao_formacao=(
                    funcionario_dados[
                        "instituicao_formacao"
                    ]
                ),
                ano_conclusao_formacao=(
                    funcionario_dados[
                        "ano_conclusao_formacao"
                    ]
                ),
                possui_acesso_sistema=False,
                estado="ativo",
                observacoes=(
                    funcionario_dados[
                        "observacoes"
                    ]
                ),
                criado_por_id=(
                    utilizador.id
                ),
            )

            db.session.add(
                funcionario
            )

            db.session.flush()

            # =================================================
            # CONSUMO DO RECURSO
            # =================================================

            resultado_consumo = (
                ConsumoRecursosService
                .consumir(
                    escola_id=(
                        escola.id
                    ),
                    codigo_recurso=(
                        FuncionarioService
                        .CODIGO_RECURSO_FUNCIONARIOS
                    ),
                    quantidade=1,
                    utilizador_id=(
                        utilizador.id
                    ),
                    referencia_tipo=(
                        "FUNCIONARIO"
                    ),
                    referencia_id=(
                        funcionario.id
                    ),
                    chave_idempotencia=(
                        f"FUNCIONARIO:"
                        f"{funcionario.id}:"
                        f"CRIACAO"
                    ),
                    descricao=(
                        "Consumo de licença "
                        "pela criação de "
                        "funcionário."
                    ),
                    commit=False,
                )
            )

            if not (
                resultado_consumo[
                    "sucesso"
                ]
            ):

                db.session.rollback()

                return {
                    "sucesso": False,
                    "mensagem": (
                        resultado_consumo[
                            "mensagem"
                        ]
                    ),
                }

            # =================================================
            # VÍNCULO NORMALIZADO
            # =================================================

            vinculo = (
                VinculoFuncionario(
                    funcionario_id=(
                        funcionario.id
                    ),
                    escola_id=(
                        escola.id
                    ),
                    departamento_id=(
                        vinculo_dados[
                            "departamento_id"
                        ]
                    ),
                    cargo_id=(
                        vinculo_dados[
                            "cargo_id"
                        ]
                    ),
                    funcao_id=(
                        vinculo_dados[
                            "funcao_id"
                        ]
                    ),
                    tipo_vinculo=(
                        vinculo_dados[
                            "tipo_vinculo"
                        ]
                    ),
                    numero_contrato=(
                        vinculo_dados[
                            "numero_contrato"
                        ]
                    ),
                    data_admissao=(
                        vinculo_dados[
                            "data_admissao"
                        ]
                    ),
                    data_inicio=(
                        vinculo_dados[
                            "data_inicio"
                        ]
                    ),
                    data_fim=(
                        vinculo_dados[
                            "data_fim"
                        ]
                    ),
                    periodo_experimental_ate=(
                        vinculo_dados[
                            "periodo_experimental_ate"
                        ]
                    ),
                    regime_trabalho=(
                        vinculo_dados[
                            "regime_trabalho"
                        ]
                    ),
                    carga_horaria_semanal=(
                        vinculo_dados[
                            "carga_horaria_semanal"
                        ]
                    ),
                    salario_base=(
                        vinculo_dados[
                            "salario_base"
                        ]
                    ),
                    moeda=(
                        vinculo_dados[
                            "moeda"
                        ]
                    ),
                    estado="ativo",
                    observacoes=(
                        vinculo_dados[
                            "observacoes"
                        ]
                    ),
                    criado_por_id=(
                        utilizador.id
                    ),
                )
            )

            db.session.add(
                vinculo
            )

            db.session.flush()

            novo_utilizador = None
            password_provisoria = None
            username = None

            # =================================================
            # ACESSO AO SISTEMA
            # =================================================

            if criar_acesso:

                username = (
                    FuncionarioService
                    .gerar_username(
                        nome=(
                            funcionario.nome
                        ),
                        sobrenome=(
                            funcionario.sobrenome
                        ),
                        codigo_escola=(
                            escola.codigo
                        ),
                    )
                )

                password_provisoria = (
                    FuncionarioService
                    .gerar_password_provisoria()
                )

                novo_utilizador = (
                    Utilizador(
                        escola_id=(
                            escola.id
                        ),
                        perfil_id=(
                            perfil.id
                        ),
                        nome=(
                            funcionario.nome
                        ),
                        apelido=(
                            funcionario.sobrenome
                        ),
                        username=(
                            username
                        ),
                        email=(
                            funcionario.email
                        ),
                        telefone=(
                            funcionario.telefone
                        ),
                        estado="ativo",
                        deve_alterar_password=True,
                    )
                )

                novo_utilizador.definir_password(
                    password_provisoria,
                    exigir_alteracao=True,
                )

                db.session.add(
                    novo_utilizador
                )

                db.session.flush()

                novo_utilizador.validar_escopo()

                funcionario.utilizador_id = (
                    novo_utilizador.id
                )

                funcionario.possui_acesso_sistema = (
                    True
                )

                db.session.flush()

            if commit:
                db.session.commit()

            else:
                db.session.flush()

            return {
                "sucesso": True,
                "mensagem": (
                    "Funcionário cadastrado "
                    "com sucesso."
                ),
                "funcionario": (
                    funcionario
                ),
                "funcionario_id": (
                    funcionario.id
                ),
                "vinculo": (
                    vinculo
                ),
                "vinculo_id": (
                    vinculo.id
                ),
                "departamento": (
                    validacao_vinculo[
                        "departamento"
                    ]
                ),
                "cargo": (
                    validacao_vinculo[
                        "cargo"
                    ]
                ),
                "funcao": (
                    validacao_vinculo[
                        "funcao"
                    ]
                ),
                "utilizador": (
                    novo_utilizador
                ),
                "utilizador_id": (
                    novo_utilizador.id
                    if novo_utilizador
                    else None
                ),
                "username": (
                    username
                ),
                "password_provisoria": (
                    password_provisoria
                ),
                "criou_acesso": (
                    novo_utilizador
                    is not None
                ),
                "consumo": (
                    resultado_consumo.get(
                        "consumo"
                    )
                ),
            }

        except IntegrityError as erro:

            db.session.rollback()

            current_app.logger.exception(
                (
                    "Erro de integridade "
                    "ao cadastrar "
                    "funcionário: %s"
                ),
                erro,
            )

            return {
                "sucesso": False,
                "mensagem": (
                    "Existem dados duplicados "
                    "no cadastro do funcionário "
                    "ou da conta de acesso."
                ),
            }

        except (
            ValueError,
            SQLAlchemyError,
        ) as erro:

            db.session.rollback()

            current_app.logger.exception(
                (
                    "Erro ao cadastrar "
                    "funcionário: %s"
                ),
                erro,
            )

            return {
                "sucesso": False,
                "mensagem": str(
                    erro
                ),
            }

        except Exception as erro:

            db.session.rollback()

            current_app.logger.exception(
                (
                    "Erro inesperado ao "
                    "cadastrar funcionário: "
                    "%s"
                ),
                erro,
            )

            return {
                "sucesso": False,
                "mensagem": (
                    "Ocorreu um erro "
                    "inesperado ao cadastrar "
                    "o funcionário."
                ),
            }

    # =========================================================
    # CONCLUIR ONBOARDING
    # =========================================================

    @staticmethod
    def concluir_onboarding(
        *,
        escola,
        utilizador,
        commit=True,
    ):

        if escola is None:

            return {
                "sucesso": False,
                "mensagem": (
                    "Escola inválida."
                ),
            }

        total = (
            FuncionarioService
            .contar_ativos(
                escola.id
            )
        )

        if total <= 0:

            return {
                "sucesso": False,
                "mensagem": (
                    "Cadastre pelo menos "
                    "um funcionário ativo "
                    "antes de concluir."
                ),
            }

        resultado = (
            OnboardingService
            .concluir_etapa(
                escola_id=(
                    escola.id
                ),
                codigo=(
                    "FUNCIONARIOS"
                ),
                utilizador_id=(
                    utilizador.id
                ),
                dados={
                    "total_funcionarios": (
                        total
                    ),
                },
                commit=commit,
            )
        )

        if not resultado[
            "sucesso"
        ]:

            return resultado

        return {
            "sucesso": True,
            "mensagem": (
                "Configuração inicial "
                "da escola concluída "
                "com sucesso."
            ),
            "onboarding": (
                resultado.get(
                    "onboarding"
                )
            ),
            "progresso": (
                resultado.get(
                    "progresso"
                )
            ),
        }