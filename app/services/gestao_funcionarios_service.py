from datetime import (
    date,
    datetime,
    timezone,
)

from decimal import (
    Decimal,
    InvalidOperation,
)

from flask import current_app

from sqlalchemy import (
    func,
    or_,
)
from sqlalchemy.exc import (
    IntegrityError,
    SQLAlchemyError,
)
from sqlalchemy.orm import joinedload

from app.extensions import db

from app.models import (
    Cargo,
    Departamento,
    Funcao,
    Funcionario,
    Municipio,
    Provincia,
    Utilizador,
    VinculoFuncionario,
)


class GestaoFuncionariosService:
    """
    Motor operacional de gestão de funcionários.

    Responsabilidades:
    - listagem;
    - pesquisa e filtros;
    - consulta individual;
    - edição de dados pessoais;
    - alteração profissional preservando histórico;
    - ativação;
    - desativação;
    - arquivamento lógico;
    - sincronização segura com a conta Utilizador;
    - proteção de escopo por escola.

    IMPORTANTE:
    Eliminar um funcionário significa arquivá-lo.
    Nunca fazemos DELETE físico do funcionário.
    """

    ESTADO_ATIVO = "ativo"
    ESTADO_INATIVO = "inativo"
    ESTADO_ARQUIVADO = "arquivado"

    VINCULO_ATIVO = "ativo"
    VINCULO_SUSPENSO = "suspenso"
    VINCULO_TERMINADO = "terminado"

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

    # =========================================================
    # AUXILIARES
    # =========================================================

    @staticmethod
    def limpar_texto(valor):

        if valor is None:
            return ""

        return str(
            valor
        ).strip()

    @staticmethod
    def texto_ou_none(valor):

        valor = (
            GestaoFuncionariosService
            .limpar_texto(
                valor
            )
        )

        return valor or None

    @staticmethod
    def converter_inteiro(valor):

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
    def converter_data(valor):

        if valor in {
            None,
            "",
        }:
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

        try:

            return datetime.strptime(
                str(valor),
                "%Y-%m-%d",
            ).date()

        except (
            TypeError,
            ValueError,
        ):
            return None

    @staticmethod
    def converter_decimal(valor):

        if valor in {
            None,
            "",
        }:
            return None

        if isinstance(
            valor,
            Decimal,
        ):
            return valor

        valor = str(
            valor
        ).strip()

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
    def agora():

        return datetime.now(
            timezone.utc
        )

    # =========================================================
    # CONSULTA BASE
    # =========================================================

    @staticmethod
    def _consulta_funcionario():

        return (
            db.select(
                Funcionario
            )
            .options(
                joinedload(
                    Funcionario.vinculos
                )
                .joinedload(
                    VinculoFuncionario
                    .departamento
                ),
                joinedload(
                    Funcionario.vinculos
                )
                .joinedload(
                    VinculoFuncionario
                    .cargo
                ),
                joinedload(
                    Funcionario.vinculos
                )
                .joinedload(
                    VinculoFuncionario
                    .funcao
                ),
                joinedload(
                    Funcionario.utilizador
                ),
                joinedload(
                    Funcionario.provincia
                ),
                joinedload(
                    Funcionario.municipio
                ),
            )
        )

    # =========================================================
    # OBTER
    # =========================================================

    @staticmethod
    def obter(
        *,
        escola_id,
        funcionario_id,
    ):

        funcionario_id = (
            GestaoFuncionariosService
            .converter_inteiro(
                funcionario_id
            )
        )

        if funcionario_id is None:
            return None

        return (
            db.session.execute(
                GestaoFuncionariosService
                ._consulta_funcionario()
                .where(
                    Funcionario.id
                    == funcionario_id,
                    Funcionario.escola_id
                    == escola_id,
                )
            )
            .unique()
            .scalar_one_or_none()
        )

    # =========================================================
    # RESUMO
    # =========================================================

    @staticmethod
    def obter_resumo(
        escola_id,
    ):

        total = (
            db.session.execute(
                db.select(
                    func.count(
                        Funcionario.id
                    )
                )
                .where(
                    Funcionario.escola_id
                    == escola_id
                )
            )
            .scalar_one()
        )

        ativos = (
            db.session.execute(
                db.select(
                    func.count(
                        Funcionario.id
                    )
                )
                .where(
                    Funcionario.escola_id
                    == escola_id,
                    Funcionario.estado
                    == GestaoFuncionariosService
                    .ESTADO_ATIVO,
                )
            )
            .scalar_one()
        )

        com_acesso = (
            db.session.execute(
                db.select(
                    func.count(
                        Funcionario.id
                    )
                )
                .where(
                    Funcionario.escola_id
                    == escola_id,
                    Funcionario
                    .possui_acesso_sistema
                    .is_(
                        True
                    ),
                )
            )
            .scalar_one()
        )

        sem_acesso = (
            db.session.execute(
                db.select(
                    func.count(
                        Funcionario.id
                    )
                )
                .where(
                    Funcionario.escola_id
                    == escola_id,
                    Funcionario
                    .possui_acesso_sistema
                    .is_(
                        False
                    ),
                )
            )
            .scalar_one()
        )

        return {
            "total": total,
            "ativos": ativos,
            "com_acesso": com_acesso,
            "sem_acesso": sem_acesso,
        }

    # =========================================================
    # DEPARTAMENTOS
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

    # =========================================================
    # LISTAGEM
    # =========================================================

    @staticmethod
    def listar(
        *,
        escola_id,
        pesquisa=None,
        departamento_id=None,
        estado=None,
        acesso=None,
    ):

        pesquisa = (
            GestaoFuncionariosService
            .limpar_texto(
                pesquisa
            )
        )

        departamento_id = (
            GestaoFuncionariosService
            .converter_inteiro(
                departamento_id
            )
        )

        estado = (
            GestaoFuncionariosService
            .limpar_texto(
                estado
            )
        )

        acesso = (
            GestaoFuncionariosService
            .limpar_texto(
                acesso
            )
        )

        consulta = (
            GestaoFuncionariosService
            ._consulta_funcionario()
            .where(
                Funcionario.escola_id
                == escola_id
            )
        )

        if pesquisa:

            termo = (
                f"%{pesquisa}%"
            )

            consulta = consulta.where(
                or_(
                    Funcionario.nome_completo
                    .ilike(
                        termo
                    ),
                    Funcionario.nome
                    .ilike(
                        termo
                    ),
                    Funcionario.sobrenome
                    .ilike(
                        termo
                    ),
                    Funcionario.codigo
                    .ilike(
                        termo
                    ),
                    Funcionario.email
                    .ilike(
                        termo
                    ),
                    Funcionario.telefone
                    .ilike(
                        termo
                    ),
                    Funcionario.numero_documento
                    .ilike(
                        termo
                    ),
                )
            )

        if estado:

            consulta = consulta.where(
                Funcionario.estado
                == estado
            )

        if acesso == "com":

            consulta = consulta.where(
                Funcionario
                .possui_acesso_sistema
                .is_(
                    True
                )
            )

        elif acesso == "sem":

            consulta = consulta.where(
                Funcionario
                .possui_acesso_sistema
                .is_(
                    False
                )
            )

        if departamento_id:

            consulta = (
                consulta.join(
                    VinculoFuncionario,
                    VinculoFuncionario
                    .funcionario_id
                    == Funcionario.id,
                )
                .where(
                    VinculoFuncionario
                    .departamento_id
                    == departamento_id,
                    VinculoFuncionario.estado
                    == GestaoFuncionariosService
                    .VINCULO_ATIVO,
                )
            )

        consulta = consulta.order_by(
            Funcionario.nome_completo.asc()
        )

        return (
            db.session.execute(
                consulta
            )
            .unique()
            .scalars()
            .all()
        )

    # =========================================================
    # ESTRUTURA ORGANIZACIONAL
    # =========================================================

    @staticmethod
    def validar_estrutura(
        *,
        escola_id,
        departamento_id,
        cargo_id,
        funcao_id=None,
    ):

        departamento_id = (
            GestaoFuncionariosService
            .converter_inteiro(
                departamento_id
            )
        )

        cargo_id = (
            GestaoFuncionariosService
            .converter_inteiro(
                cargo_id
            )
        )

        funcao_id = (
            GestaoFuncionariosService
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
            or departamento.estado
            != "ativo"
        ):

            return {
                "sucesso": False,
                "mensagem": (
                    "Departamento inválido."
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
            or cargo.estado
            != "ativo"
        ):

            return {
                "sucesso": False,
                "mensagem": (
                    "Cargo inválido."
                ),
            }

        if (
            cargo.departamento_id
            != departamento.id
        ):

            return {
                "sucesso": False,
                "mensagem": (
                    "O cargo selecionado não "
                    "pertence ao departamento."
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
                or funcao.estado
                != "ativo"
            ):

                return {
                    "sucesso": False,
                    "mensagem": (
                        "Função inválida."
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
                        "A função selecionada não "
                        "pertence ao departamento."
                    ),
                }

        return {
            "sucesso": True,
            "departamento": departamento,
            "cargo": cargo,
            "funcao": funcao,
        }

    # =========================================================
    # LOCALIZAÇÃO
    # =========================================================

    @staticmethod
    def validar_localizacao(
        *,
        provincia_id=None,
        municipio_id=None,
    ):

        provincia_id = (
            GestaoFuncionariosService
            .converter_inteiro(
                provincia_id
            )
        )

        municipio_id = (
            GestaoFuncionariosService
            .converter_inteiro(
                municipio_id
            )
        )

        provincia = None
        municipio = None

        if provincia_id is not None:

            provincia = db.session.get(
                Provincia,
                provincia_id,
            )

            if provincia is None:

                return {
                    "sucesso": False,
                    "mensagem": (
                        "Província inválida."
                    ),
                }

        if municipio_id is not None:

            municipio = db.session.get(
                Municipio,
                municipio_id,
            )

            if municipio is None:

                return {
                    "sucesso": False,
                    "mensagem": (
                        "Município inválido."
                    ),
                }

            if (
                provincia is not None
                and municipio.provincia_id
                != provincia.id
            ):

                return {
                    "sucesso": False,
                    "mensagem": (
                        "O município selecionado "
                        "não pertence à província."
                    ),
                }

        return {
            "sucesso": True,
            "provincia": provincia,
            "municipio": municipio,
        }

    # =========================================================
    # DUPLICAÇÃO
    # =========================================================

    @staticmethod
    def documento_em_uso(
        *,
        escola_id,
        numero_documento,
        ignorar_funcionario_id=None,
    ):

        numero_documento = (
            GestaoFuncionariosService
            .texto_ou_none(
                numero_documento
            )
        )

        if not numero_documento:
            return False

        consulta = (
            db.select(
                Funcionario.id
            )
            .where(
                Funcionario.escola_id
                == escola_id,
                Funcionario.numero_documento
                == numero_documento,
            )
        )

        if ignorar_funcionario_id:

            consulta = consulta.where(
                Funcionario.id
                != ignorar_funcionario_id
            )

        return (
            db.session.execute(
                consulta
            )
            .scalar_one_or_none()
            is not None
        )

    # =========================================================
    # EDIÇÃO
    # =========================================================

    @staticmethod
    def atualizar(
        *,
        escola_id,
        funcionario_id,
        utilizador_atual,
        dados_funcionario,
        dados_vinculo=None,
        commit=True,
    ):
        """
        Atualiza dados do funcionário.

        Se Departamento/Cargo/Função forem alterados,
        encerra o vínculo atual e cria um novo.

        Isso preserva o histórico profissional.
        """

        funcionario = (
            GestaoFuncionariosService
            .obter(
                escola_id=escola_id,
                funcionario_id=funcionario_id,
            )
        )

        if funcionario is None:

            return {
                "sucesso": False,
                "mensagem": (
                    "Funcionário não encontrado."
                ),
            }

        if (
            funcionario.estado
            == GestaoFuncionariosService
            .ESTADO_ARQUIVADO
        ):

            return {
                "sucesso": False,
                "mensagem": (
                    "Um funcionário arquivado "
                    "não pode ser editado."
                ),
            }

        nome = (
            GestaoFuncionariosService
            .texto_ou_none(
                dados_funcionario.get(
                    "nome"
                )
            )
        )

        sobrenome = (
            GestaoFuncionariosService
            .texto_ou_none(
                dados_funcionario.get(
                    "sobrenome"
                )
            )
        )

        if not nome:

            return {
                "sucesso": False,
                "mensagem": (
                    "Informe o nome."
                ),
            }

        if not sobrenome:

            return {
                "sucesso": False,
                "mensagem": (
                    "Informe o sobrenome."
                ),
            }

        numero_documento = (
            GestaoFuncionariosService
            .texto_ou_none(
                dados_funcionario.get(
                    "numero_documento"
                )
            )
        )

        if (
            GestaoFuncionariosService
            .documento_em_uso(
                escola_id=escola_id,
                numero_documento=(
                    numero_documento
                ),
                ignorar_funcionario_id=(
                    funcionario.id
                ),
            )
        ):

            return {
                "sucesso": False,
                "mensagem": (
                    "Já existe outro funcionário "
                    "com este documento."
                ),
            }

        localizacao = (
            GestaoFuncionariosService
            .validar_localizacao(
                provincia_id=(
                    dados_funcionario.get(
                        "provincia_id"
                    )
                ),
                municipio_id=(
                    dados_funcionario.get(
                        "municipio_id"
                    )
                ),
            )
        )

        if not localizacao[
            "sucesso"
        ]:
            return localizacao

        try:

            # =================================================
            # DADOS PESSOAIS
            # =================================================

            funcionario.nome = nome

            funcionario.sobrenome = (
                sobrenome
            )

            funcionario.nome_completo = (
                f"{nome} {sobrenome}"
                .strip()
            )

            funcionario.tipo_documento = (
                GestaoFuncionariosService
                .texto_ou_none(
                    dados_funcionario.get(
                        "tipo_documento"
                    )
                )
            )

            funcionario.numero_documento = (
                numero_documento
            )

            funcionario.nif = (
                GestaoFuncionariosService
                .texto_ou_none(
                    dados_funcionario.get(
                        "nif"
                    )
                )
            )

            funcionario.numero_seguranca_social = (
                GestaoFuncionariosService
                .texto_ou_none(
                    dados_funcionario.get(
                        "numero_seguranca_social"
                    )
                )
            )

            funcionario.data_nascimento = (
                GestaoFuncionariosService
                .converter_data(
                    dados_funcionario.get(
                        "data_nascimento"
                    )
                )
            )

            funcionario.sexo = (
                GestaoFuncionariosService
                .texto_ou_none(
                    dados_funcionario.get(
                        "sexo"
                    )
                )
            )

            funcionario.estado_civil = (
                GestaoFuncionariosService
                .texto_ou_none(
                    dados_funcionario.get(
                        "estado_civil"
                    )
                )
            )

            funcionario.nacionalidade = (
                GestaoFuncionariosService
                .texto_ou_none(
                    dados_funcionario.get(
                        "nacionalidade"
                    )
                )
                or "Angolana"
            )

            funcionario.naturalidade = (
                GestaoFuncionariosService
                .texto_ou_none(
                    dados_funcionario.get(
                        "naturalidade"
                    )
                )
            )

            funcionario.email = (
                GestaoFuncionariosService
                .texto_ou_none(
                    dados_funcionario.get(
                        "email"
                    )
                )
            )

            funcionario.telefone = (
                GestaoFuncionariosService
                .texto_ou_none(
                    dados_funcionario.get(
                        "telefone"
                    )
                )
            )

            funcionario.telefone_alternativo = (
                GestaoFuncionariosService
                .texto_ou_none(
                    dados_funcionario.get(
                        "telefone_alternativo"
                    )
                )
            )

            funcionario.contacto_emergencia_nome = (
                GestaoFuncionariosService
                .texto_ou_none(
                    dados_funcionario.get(
                        "contacto_emergencia_nome"
                    )
                )
            )

            funcionario.contacto_emergencia_parentesco = (
                GestaoFuncionariosService
                .texto_ou_none(
                    dados_funcionario.get(
                        "contacto_emergencia_parentesco"
                    )
                )
            )

            funcionario.contacto_emergencia_telefone = (
                GestaoFuncionariosService
                .texto_ou_none(
                    dados_funcionario.get(
                        "contacto_emergencia_telefone"
                    )
                )
            )

            funcionario.pais = (
                GestaoFuncionariosService
                .texto_ou_none(
                    dados_funcionario.get(
                        "pais"
                    )
                )
                or "Angola"
            )

            funcionario.provincia_id = (
                localizacao[
                    "provincia"
                ].id
                if localizacao[
                    "provincia"
                ]
                else None
            )

            funcionario.municipio_id = (
                localizacao[
                    "municipio"
                ].id
                if localizacao[
                    "municipio"
                ]
                else None
            )

            funcionario.endereco = (
                GestaoFuncionariosService
                .texto_ou_none(
                    dados_funcionario.get(
                        "endereco"
                    )
                )
            )

            funcionario.categoria_profissional = (
                GestaoFuncionariosService
                .texto_ou_none(
                    dados_funcionario.get(
                        "categoria_profissional"
                    )
                )
            )

            funcionario.especialidade = (
                GestaoFuncionariosService
                .texto_ou_none(
                    dados_funcionario.get(
                        "especialidade"
                    )
                )
            )

            funcionario.habilitacao_academica = (
                GestaoFuncionariosService
                .texto_ou_none(
                    dados_funcionario.get(
                        "habilitacao_academica"
                    )
                )
            )

            funcionario.instituicao_formacao = (
                GestaoFuncionariosService
                .texto_ou_none(
                    dados_funcionario.get(
                        "instituicao_formacao"
                    )
                )
            )

            funcionario.ano_conclusao_formacao = (
                GestaoFuncionariosService
                .converter_inteiro(
                    dados_funcionario.get(
                        "ano_conclusao_formacao"
                    )
                )
            )

            funcionario.observacoes = (
                GestaoFuncionariosService
                .texto_ou_none(
                    dados_funcionario.get(
                        "observacoes"
                    )
                )
            )

            # =================================================
            # SINCRONIZAR UTILIZADOR
            # =================================================

            if funcionario.utilizador:

                funcionario.utilizador.nome = (
                    funcionario.nome
                )

                funcionario.utilizador.apelido = (
                    funcionario.sobrenome
                )

                funcionario.utilizador.email = (
                    funcionario.email
                )

                funcionario.utilizador.telefone = (
                    funcionario.telefone
                )

            # =================================================
            # VÍNCULO PROFISSIONAL
            # =================================================

            if dados_vinculo is not None:

                resultado_vinculo = (
                    GestaoFuncionariosService
                    ._atualizar_vinculo(
                        funcionario=(
                            funcionario
                        ),
                        escola_id=(
                            escola_id
                        ),
                        utilizador_atual=(
                            utilizador_atual
                        ),
                        dados=(
                            dados_vinculo
                        ),
                    )
                )

                if not resultado_vinculo[
                    "sucesso"
                ]:

                    db.session.rollback()

                    return resultado_vinculo

            db.session.flush()

            if commit:
                db.session.commit()

            return {
                "sucesso": True,
                "mensagem": (
                    "Funcionário atualizado "
                    "com sucesso."
                ),
                "funcionario": funcionario,
            }

        except IntegrityError as erro:

            db.session.rollback()

            current_app.logger.exception(
                (
                    "Erro de integridade ao "
                    "editar funcionário: %s"
                ),
                erro,
            )

            return {
                "sucesso": False,
                "mensagem": (
                    "Existem dados duplicados "
                    "no cadastro."
                ),
            }

        except SQLAlchemyError as erro:

            db.session.rollback()

            current_app.logger.exception(
                (
                    "Erro de base de dados ao "
                    "editar funcionário: %s"
                ),
                erro,
            )

            return {
                "sucesso": False,
                "mensagem": (
                    "Não foi possível atualizar "
                    "o funcionário."
                ),
            }

        except Exception as erro:

            db.session.rollback()

            current_app.logger.exception(
                (
                    "Erro inesperado ao editar "
                    "funcionário: %s"
                ),
                erro,
            )

            return {
                "sucesso": False,
                "mensagem": (
                    "Ocorreu um erro inesperado "
                    "ao atualizar o funcionário."
                ),
            }

    # =========================================================
    # ATUALIZAR VÍNCULO
    # =========================================================

    @staticmethod
    def _atualizar_vinculo(
        *,
        funcionario,
        escola_id,
        utilizador_atual,
        dados,
    ):

        estrutura = (
            GestaoFuncionariosService
            .validar_estrutura(
                escola_id=escola_id,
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
            GestaoFuncionariosService
            .texto_ou_none(
                dados.get(
                    "tipo_vinculo"
                )
            )
            or "contrato"
        )

        if (
            tipo_vinculo
            not in GestaoFuncionariosService
            .TIPOS_VINCULO
        ):

            return {
                "sucesso": False,
                "mensagem": (
                    "Tipo de vínculo inválido."
                ),
            }

        regime = (
            GestaoFuncionariosService
            .texto_ou_none(
                dados.get(
                    "regime_trabalho"
                )
            )
        )

        if (
            regime
            and regime
            not in GestaoFuncionariosService
            .REGIMES_TRABALHO
        ):

            return {
                "sucesso": False,
                "mensagem": (
                    "Regime de trabalho inválido."
                ),
            }

        data_admissao = (
            GestaoFuncionariosService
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
                    "Informe a data de admissão."
                ),
            }

        data_inicio = (
            GestaoFuncionariosService
            .converter_data(
                dados.get(
                    "data_inicio"
                )
            )
            or data_admissao
        )

        data_fim = (
            GestaoFuncionariosService
            .converter_data(
                dados.get(
                    "data_fim"
                )
            )
        )

        salario = (
            GestaoFuncionariosService
            .converter_decimal(
                dados.get(
                    "salario_base"
                )
            )
        )

        carga_horaria = (
            GestaoFuncionariosService
            .converter_decimal(
                dados.get(
                    "carga_horaria_semanal"
                )
            )
        )

        atual = (
            funcionario.vinculo_atual
        )

        # -----------------------------------------------------
        # DETETAR MUDANÇA ESTRUTURAL
        # -----------------------------------------------------

        mudou_estrutura = (
            atual is None
            or atual.departamento_id
            != estrutura[
                "departamento"
            ].id
            or atual.cargo_id
            != estrutura[
                "cargo"
            ].id
            or atual.funcao_id
            != (
                estrutura[
                    "funcao"
                ].id
                if estrutura[
                    "funcao"
                ]
                else None
            )
        )

        if (
            atual is not None
            and not mudou_estrutura
        ):

            # Mesma função profissional:
            # atualizamos o vínculo existente.

            atual.tipo_vinculo = (
                tipo_vinculo
            )

            atual.numero_contrato = (
                GestaoFuncionariosService
                .texto_ou_none(
                    dados.get(
                        "numero_contrato"
                    )
                )
            )

            atual.data_admissao = (
                data_admissao
            )

            atual.data_inicio = (
                data_inicio
            )

            atual.data_fim = (
                data_fim
            )

            atual.periodo_experimental_ate = (
                GestaoFuncionariosService
                .converter_data(
                    dados.get(
                        "periodo_experimental_ate"
                    )
                )
            )

            atual.regime_trabalho = (
                regime
            )

            atual.carga_horaria_semanal = (
                carga_horaria
            )

            atual.salario_base = (
                salario
            )

            atual.moeda = (
                GestaoFuncionariosService
                .texto_ou_none(
                    dados.get(
                        "moeda"
                    )
                )
                or "AOA"
            ).upper()

            atual.observacoes = (
                GestaoFuncionariosService
                .texto_ou_none(
                    dados.get(
                        "observacoes_vinculo"
                    )
                )
            )

            return {
                "sucesso": True,
                "vinculo": atual,
                "novo_vinculo": False,
            }

        # -----------------------------------------------------
        # NOVA MOVIMENTAÇÃO PROFISSIONAL
        # -----------------------------------------------------

        if atual is not None:

            atual.estado = (
                GestaoFuncionariosService
                .VINCULO_TERMINADO
            )

            atual.data_fim = (
                data_inicio
            )

            atual.motivo_termino = (
                "Movimentação profissional."
            )

        novo = VinculoFuncionario(
            funcionario_id=(
                funcionario.id
            ),
            escola_id=(
                escola_id
            ),
            departamento_id=(
                estrutura[
                    "departamento"
                ].id
            ),
            cargo_id=(
                estrutura[
                    "cargo"
                ].id
            ),
            funcao_id=(
                estrutura[
                    "funcao"
                ].id
                if estrutura[
                    "funcao"
                ]
                else None
            ),
            tipo_vinculo=(
                tipo_vinculo
            ),
            numero_contrato=(
                GestaoFuncionariosService
                .texto_ou_none(
                    dados.get(
                        "numero_contrato"
                    )
                )
            ),
            data_admissao=(
                data_admissao
            ),
            data_inicio=(
                data_inicio
            ),
            data_fim=(
                data_fim
            ),
            periodo_experimental_ate=(
                GestaoFuncionariosService
                .converter_data(
                    dados.get(
                        "periodo_experimental_ate"
                    )
                )
            ),
            regime_trabalho=(
                regime
            ),
            carga_horaria_semanal=(
                carga_horaria
            ),
            salario_base=(
                salario
            ),
            moeda=(
                GestaoFuncionariosService
                .texto_ou_none(
                    dados.get(
                        "moeda"
                    )
                )
                or "AOA"
            ).upper(),
            estado=(
                GestaoFuncionariosService
                .VINCULO_ATIVO
            ),
            observacoes=(
                GestaoFuncionariosService
                .texto_ou_none(
                    dados.get(
                        "observacoes_vinculo"
                    )
                )
            ),
            criado_por_id=(
                utilizador_atual.id
                if utilizador_atual
                else None
            ),
        )

        db.session.add(
            novo
        )

        return {
            "sucesso": True,
            "vinculo": novo,
            "novo_vinculo": True,
        }

    # =========================================================
    # DESATIVAR
    # =========================================================

    @staticmethod
    def desativar(
        *,
        escola_id,
        funcionario_id,
        utilizador_atual,
        motivo=None,
        commit=True,
    ):

        funcionario = (
            GestaoFuncionariosService
            .obter(
                escola_id=escola_id,
                funcionario_id=funcionario_id,
            )
        )

        if funcionario is None:

            return {
                "sucesso": False,
                "mensagem": (
                    "Funcionário não encontrado."
                ),
            }

        # Impedir que o próprio utilizador
        # se desative por acidente.

        if (
            funcionario.utilizador_id
            and utilizador_atual
            and funcionario.utilizador_id
            == utilizador_atual.id
        ):

            return {
                "sucesso": False,
                "mensagem": (
                    "Não pode desativar o seu "
                    "próprio registo."
                ),
            }

        if (
            funcionario.estado
            == GestaoFuncionariosService
            .ESTADO_ARQUIVADO
        ):

            return {
                "sucesso": False,
                "mensagem": (
                    "O funcionário encontra-se "
                    "arquivado."
                ),
            }

        if (
            funcionario.estado
            == GestaoFuncionariosService
            .ESTADO_INATIVO
        ):

            return {
                "sucesso": True,
                "mensagem": (
                    "O funcionário já se "
                    "encontra inativo."
                ),
                "funcionario": funcionario,
            }

        try:

            funcionario.estado = (
                GestaoFuncionariosService
                .ESTADO_INATIVO
            )

            funcionario.motivo_inativacao = (
                GestaoFuncionariosService
                .texto_ou_none(
                    motivo
                )
                or (
                    "Desativação administrativa."
                )
            )

            vinculo = (
                funcionario.vinculo_atual
            )

            if vinculo:

                vinculo.estado = (
                    GestaoFuncionariosService
                    .VINCULO_SUSPENSO
                )

            if funcionario.utilizador:

                funcionario.utilizador.estado = (
                    "inativo"
                )

            db.session.flush()

            if commit:
                db.session.commit()

            return {
                "sucesso": True,
                "mensagem": (
                    "Funcionário desativado "
                    "com sucesso."
                ),
                "funcionario": funcionario,
            }

        except Exception as erro:

            db.session.rollback()

            current_app.logger.exception(
                (
                    "Erro ao desativar "
                    "funcionário: %s"
                ),
                erro,
            )

            return {
                "sucesso": False,
                "mensagem": (
                    "Não foi possível desativar "
                    "o funcionário."
                ),
            }

    # =========================================================
    # ATIVAR
    # =========================================================

    @staticmethod
    def ativar(
        *,
        escola_id,
        funcionario_id,
        utilizador_atual,
        commit=True,
    ):

        funcionario = (
            GestaoFuncionariosService
            .obter(
                escola_id=escola_id,
                funcionario_id=funcionario_id,
            )
        )

        if funcionario is None:

            return {
                "sucesso": False,
                "mensagem": (
                    "Funcionário não encontrado."
                ),
            }

        if (
            funcionario.estado
            == GestaoFuncionariosService
            .ESTADO_ARQUIVADO
        ):

            return {
                "sucesso": False,
                "mensagem": (
                    "Um funcionário arquivado "
                    "não pode ser ativado. "
                    "É necessário restaurá-lo."
                ),
            }

        if (
            funcionario.estado
            == GestaoFuncionariosService
            .ESTADO_ATIVO
        ):

            return {
                "sucesso": True,
                "mensagem": (
                    "O funcionário já se "
                    "encontra ativo."
                ),
                "funcionario": funcionario,
            }

        vinculo_ativo = funcionario.vinculo_atual

        vinculo_suspenso = next(
            (
                vinculo
                for vinculo
                in funcionario.vinculos
                if vinculo.estado
                == GestaoFuncionariosService
                .VINCULO_SUSPENSO
            ),
            None,
        )

        if (
            vinculo_ativo is None
            and vinculo_suspenso is None
        ):

            return {
                "sucesso": False,
                "mensagem": (
                    "O funcionário não possui "
                    "vínculo profissional ativo "
                    "ou suspenso. Reative o último "
                    "vínculo ou crie um novo vínculo "
                    "antes de ativar o funcionário."
                ),
            }

        try:

            if vinculo_suspenso:
                vinculo_suspenso.estado = (
                    GestaoFuncionariosService
                    .VINCULO_ATIVO
                )

            funcionario.estado = (
                GestaoFuncionariosService
                .ESTADO_ATIVO
            )

            funcionario.motivo_inativacao = None

            if (
                funcionario.possui_acesso_sistema
                and funcionario.utilizador
                and funcionario.utilizador.estado
                == "inativo"
            ):
                funcionario.utilizador.estado = "ativo"

            db.session.flush()

            if commit:
                db.session.commit()

            return {
                "sucesso": True,
                "mensagem": (
                    "Funcionário ativado "
                    "com sucesso."
                ),
                "funcionario": funcionario,
            }

        except Exception as erro:

            db.session.rollback()

            current_app.logger.exception(
                (
                    "Erro ao ativar "
                    "funcionário: %s"
                ),
                erro,
            )

            return {
                "sucesso": False,
                "mensagem": (
                    "Não foi possível ativar "
                    "o funcionário."
                ),
            }

    # =========================================================
    # ARQUIVAR / ELIMINAR
    # =========================================================

    @staticmethod
    def arquivar(
        *,
        escola_id,
        funcionario_id,
        utilizador_atual,
        motivo=None,
        commit=True,
    ):
        """
        Eliminação lógica.

        O funcionário permanece na base,
        preservando todo o histórico.
        """

        funcionario = (
            GestaoFuncionariosService
            .obter(
                escola_id=escola_id,
                funcionario_id=funcionario_id,
            )
        )

        if funcionario is None:

            return {
                "sucesso": False,
                "mensagem": (
                    "Funcionário não encontrado."
                ),
            }

        if (
            funcionario.utilizador_id
            and utilizador_atual
            and funcionario.utilizador_id
            == utilizador_atual.id
        ):

            return {
                "sucesso": False,
                "mensagem": (
                    "Não pode eliminar o seu "
                    "próprio registo."
                ),
            }

        if (
            funcionario.estado
            == GestaoFuncionariosService
            .ESTADO_ARQUIVADO
        ):

            return {
                "sucesso": True,
                "mensagem": (
                    "O funcionário já se "
                    "encontra arquivado."
                ),
                "funcionario": funcionario,
            }

        try:

            funcionario.estado = (
                GestaoFuncionariosService
                .ESTADO_ARQUIVADO
            )

            funcionario.arquivado_em = (
                GestaoFuncionariosService
                .agora()
            )

            funcionario.motivo_inativacao = (
                GestaoFuncionariosService
                .texto_ou_none(
                    motivo
                )
                or (
                    "Funcionário arquivado."
                )
            )

            # Encerra somente o vínculo
            # profissional que ainda estiver ativo.

            vinculo = (
                funcionario.vinculo_atual
            )

            if vinculo:

                vinculo.estado = (
                    GestaoFuncionariosService
                    .VINCULO_TERMINADO
                )

                if not vinculo.data_fim:

                    vinculo.data_fim = (
                        date.today()
                    )

                vinculo.motivo_termino = (
                    GestaoFuncionariosService
                    .texto_ou_none(
                        motivo
                    )
                    or (
                        "Arquivamento do funcionário."
                    )
                )

            # A conta não é apagada.
            # Apenas deixa de poder autenticar.

            if funcionario.utilizador:

                funcionario.utilizador.estado = (
                    "inativo"
                )

            db.session.flush()

            if commit:
                db.session.commit()

            return {
                "sucesso": True,
                "mensagem": (
                    "Funcionário eliminado "
                    "do cadastro ativo e "
                    "arquivado com sucesso."
                ),
                "funcionario": funcionario,
            }

        except Exception as erro:

            db.session.rollback()

            current_app.logger.exception(
                (
                    "Erro ao arquivar "
                    "funcionário: %s"
                ),
                erro,
            )

            return {
                "sucesso": False,
                "mensagem": (
                    "Não foi possível eliminar "
                    "o funcionário."
                ),
            }

    # =========================================================
    # RESTAURAR FUNCIONÁRIO
    # =========================================================

    @staticmethod
    def restaurar(
        *,
        escola_id,
        funcionario_id,
        utilizador_atual,
        commit=True,
    ):

        funcionario = (
            GestaoFuncionariosService
            .obter(
                escola_id=escola_id,
                funcionario_id=funcionario_id,
            )
        )

        if funcionario is None:
            return {
                "sucesso": False,
                "mensagem": "Funcionário não encontrado.",
            }

        if funcionario.estado != GestaoFuncionariosService.ESTADO_ARQUIVADO:
            return {
                "sucesso": False,
                "mensagem": (
                    "Apenas funcionários arquivados "
                    "podem ser restaurados."
                ),
            }

        try:
            funcionario.estado = GestaoFuncionariosService.ESTADO_INATIVO
            funcionario.arquivado_em = None
            funcionario.motivo_inativacao = (
                "Funcionário restaurado do arquivo. "
                "Aguardando vínculo profissional e ativação administrativa."
            )

            if funcionario.utilizador:
                funcionario.utilizador.estado = "inativo"

            db.session.flush()
            if commit:
                db.session.commit()

            return {
                "sucesso": True,
                "mensagem": "Funcionário restaurado com sucesso.",
                "funcionario": funcionario,
            }

        except Exception as erro:
            db.session.rollback()
            current_app.logger.exception(
                "Erro ao restaurar funcionário: %s",
                erro,
            )
            return {
                "sucesso": False,
                "mensagem": "Não foi possível restaurar o funcionário.",
            }

    # =========================================================
    # ÚLTIMO VÍNCULO ENCERRADO
    # =========================================================

    @staticmethod
    def obter_ultimo_vinculo_encerrado(
        *,
        escola_id,
        funcionario_id,
    ):

        funcionario = (
            GestaoFuncionariosService
            .obter(
                escola_id=escola_id,
                funcionario_id=funcionario_id,
            )
        )

        if funcionario is None:
            return None

        vinculos_terminados = [
            vinculo
            for vinculo in funcionario.vinculos
            if vinculo.estado == GestaoFuncionariosService.VINCULO_TERMINADO
        ]

        if not vinculos_terminados:
            return None

        return max(
            vinculos_terminados,
            key=lambda vinculo: (
                vinculo.data_fim
                or vinculo.data_inicio
                or vinculo.data_admissao
                or date.min,
                vinculo.id or 0,
            ),
        )

    # =========================================================
    # REATIVAR ÚLTIMO VÍNCULO
    # =========================================================

    @staticmethod
    def reativar_ultimo_vinculo(
        *,
        escola_id,
        funcionario_id,
        utilizador_atual,
        data_inicio=None,
        commit=True,
    ):
        """
        Cria um novo vínculo com a mesma estrutura profissional
        do último vínculo terminado, preservando o vínculo antigo
        como histórico.
        """

        funcionario = (
            GestaoFuncionariosService
            .obter(
                escola_id=escola_id,
                funcionario_id=funcionario_id,
            )
        )

        if funcionario is None:
            return {
                "sucesso": False,
                "mensagem": "Funcionário não encontrado.",
            }

        if funcionario.estado == GestaoFuncionariosService.ESTADO_ARQUIVADO:
            return {
                "sucesso": False,
                "mensagem": (
                    "Restaure primeiro o funcionário "
                    "antes de reativar o vínculo."
                ),
            }

        if funcionario.vinculo_atual is not None:
            return {
                "sucesso": False,
                "mensagem": (
                    "O funcionário já possui "
                    "um vínculo profissional ativo."
                ),
            }

        vinculo_suspenso = next(
            (
                vinculo
                for vinculo in funcionario.vinculos
                if vinculo.estado == GestaoFuncionariosService.VINCULO_SUSPENSO
            ),
            None,
        )

        if vinculo_suspenso is not None:
            return {
                "sucesso": False,
                "mensagem": (
                    "Existe um vínculo suspenso. "
                    "Use a ativação normal do funcionário."
                ),
            }

        anterior = GestaoFuncionariosService.obter_ultimo_vinculo_encerrado(
            escola_id=escola_id,
            funcionario_id=funcionario_id,
        )

        if anterior is None:
            return {
                "sucesso": False,
                "mensagem": (
                    "Não existe vínculo profissional anterior "
                    "para reativar."
                ),
            }

        nova_data_inicio = (
            GestaoFuncionariosService.converter_data(data_inicio)
            or date.today()
        )

        try:
            observacao = (
                "Reativação do vínculo anterior "
                f"#{anterior.id} em "
                f"{nova_data_inicio.strftime('%d/%m/%Y')}."
            )

            if anterior.observacoes:
                observacao = (
                    f"{observacao}\n"
                    f"Observação anterior: {anterior.observacoes}"
                )

            novo = VinculoFuncionario(
                funcionario=funcionario,
                escola_id=escola_id,
                departamento_id=anterior.departamento_id,
                cargo_id=anterior.cargo_id,
                funcao_id=anterior.funcao_id,
                tipo_vinculo=anterior.tipo_vinculo,
                numero_contrato=anterior.numero_contrato,
                data_admissao=(
                    anterior.data_admissao
                    or nova_data_inicio
                ),
                data_inicio=nova_data_inicio,
                data_fim=None,
                periodo_experimental_ate=None,
                regime_trabalho=anterior.regime_trabalho,
                carga_horaria_semanal=anterior.carga_horaria_semanal,
                salario_base=anterior.salario_base,
                moeda=anterior.moeda or "AOA",
                estado=GestaoFuncionariosService.VINCULO_ATIVO,
                motivo_termino=None,
                observacoes=observacao,
                criado_por_id=(
                    utilizador_atual.id
                    if utilizador_atual
                    else None
                ),
            )

            db.session.add(novo)
            db.session.flush()

            if commit:
                db.session.commit()

            return {
                "sucesso": True,
                "mensagem": (
                    "Vínculo profissional anterior "
                    "reativado com sucesso."
                ),
                "funcionario": funcionario,
                "vinculo": novo,
                "vinculo_anterior": anterior,
            }

        except Exception as erro:
            db.session.rollback()
            current_app.logger.exception(
                "Erro ao reativar vínculo profissional: %s",
                erro,
            )
            return {
                "sucesso": False,
                "mensagem": (
                    "Não foi possível reativar "
                    "o vínculo profissional."
                ),
            }

    # =========================================================
    # CRIAR NOVO VÍNCULO PROFISSIONAL
    # =========================================================

    @staticmethod
    def criar_novo_vinculo(
        *,
        escola_id,
        funcionario_id,
        utilizador_atual,
        dados,
        commit=True,
    ):
        """
        Cria um novo vínculo profissional para um funcionário
        que atualmente não possui vínculo ativo ou suspenso.

        O histórico profissional anterior é preservado.
        """

        funcionario = (
            GestaoFuncionariosService
            .obter(
                escola_id=escola_id,
                funcionario_id=funcionario_id,
            )
        )

        if funcionario is None:
            return {
                "sucesso": False,
                "mensagem": (
                    "Funcionário não encontrado."
                ),
            }

        if (
            funcionario.estado
            == GestaoFuncionariosService
            .ESTADO_ARQUIVADO
        ):
            return {
                "sucesso": False,
                "mensagem": (
                    "Restaure primeiro o funcionário "
                    "antes de criar um novo vínculo."
                ),
            }

        if funcionario.vinculo_atual is not None:
            return {
                "sucesso": False,
                "mensagem": (
                    "O funcionário já possui "
                    "um vínculo profissional ativo."
                ),
            }

        vinculo_suspenso = next(
            (
                vinculo
                for vinculo in funcionario.vinculos
                if vinculo.estado
                == GestaoFuncionariosService
                .VINCULO_SUSPENSO
            ),
            None,
        )

        if vinculo_suspenso is not None:
            return {
                "sucesso": False,
                "mensagem": (
                    "O funcionário possui um vínculo "
                    "profissional suspenso. "
                    "Use a ativação normal do funcionário."
                ),
            }

        estrutura = (
            GestaoFuncionariosService
            .validar_estrutura(
                escola_id=escola_id,
                departamento_id=dados.get(
                    "departamento_id"
                ),
                cargo_id=dados.get(
                    "cargo_id"
                ),
                funcao_id=dados.get(
                    "funcao_id"
                ),
            )
        )

        if not estrutura["sucesso"]:
            return estrutura

        tipo_vinculo = (
            GestaoFuncionariosService
            .texto_ou_none(
                dados.get(
                    "tipo_vinculo"
                )
            )
            or "contrato"
        )

        if (
            tipo_vinculo
            not in GestaoFuncionariosService
            .TIPOS_VINCULO
        ):
            return {
                "sucesso": False,
                "mensagem": (
                    "Tipo de vínculo inválido."
                ),
            }

        regime = (
            GestaoFuncionariosService
            .texto_ou_none(
                dados.get(
                    "regime_trabalho"
                )
            )
        )

        if (
            regime
            and regime
            not in GestaoFuncionariosService
            .REGIMES_TRABALHO
        ):
            return {
                "sucesso": False,
                "mensagem": (
                    "Regime de trabalho inválido."
                ),
            }

        data_admissao = (
            GestaoFuncionariosService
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
                    "Informe a data de admissão."
                ),
            }

        data_inicio = (
            GestaoFuncionariosService
            .converter_data(
                dados.get(
                    "data_inicio"
                )
            )
            or data_admissao
        )

        data_fim = (
            GestaoFuncionariosService
            .converter_data(
                dados.get(
                    "data_fim"
                )
            )
        )

        if (
            data_fim is not None
            and data_fim < data_inicio
        ):
            return {
                "sucesso": False,
                "mensagem": (
                    "A data de fim não pode ser "
                    "anterior à data de início."
                ),
            }

        periodo_experimental_ate = (
            GestaoFuncionariosService
            .converter_data(
                dados.get(
                    "periodo_experimental_ate"
                )
            )
        )

        salario = (
            GestaoFuncionariosService
            .converter_decimal(
                dados.get(
                    "salario_base"
                )
            )
        )

        carga_horaria = (
            GestaoFuncionariosService
            .converter_decimal(
                dados.get(
                    "carga_horaria_semanal"
                )
            )
        )

        try:
            novo = VinculoFuncionario(
                funcionario_id=funcionario.id,
                escola_id=escola_id,

                departamento_id=(
                    estrutura[
                        "departamento"
                    ].id
                ),

                cargo_id=(
                    estrutura[
                        "cargo"
                    ].id
                ),

                funcao_id=(
                    estrutura[
                        "funcao"
                    ].id
                    if estrutura[
                        "funcao"
                    ]
                    else None
                ),

                tipo_vinculo=tipo_vinculo,

                numero_contrato=(
                    GestaoFuncionariosService
                    .texto_ou_none(
                        dados.get(
                            "numero_contrato"
                        )
                    )
                ),

                data_admissao=data_admissao,
                data_inicio=data_inicio,
                data_fim=data_fim,

                periodo_experimental_ate=(
                    periodo_experimental_ate
                ),

                regime_trabalho=regime,

                carga_horaria_semanal=(
                    carga_horaria
                ),

                salario_base=salario,

                moeda=(
                    GestaoFuncionariosService
                    .texto_ou_none(
                        dados.get(
                            "moeda"
                        )
                    )
                    or "AOA"
                ).upper(),

                estado=(
                    GestaoFuncionariosService
                    .VINCULO_ATIVO
                ),

                motivo_termino=None,

                observacoes=(
                    GestaoFuncionariosService
                    .texto_ou_none(
                        dados.get(
                            "observacoes_vinculo"
                        )
                    )
                ),

                criado_por_id=(
                    utilizador_atual.id
                    if utilizador_atual
                    else None
                ),
            )

            db.session.add(
                novo
            )

            db.session.flush()

            if commit:
                db.session.commit()

            return {
                "sucesso": True,
                "mensagem": (
                    "Novo vínculo profissional "
                    "criado com sucesso."
                ),
                "funcionario": funcionario,
                "vinculo": novo,
            }

        except IntegrityError as erro:
            db.session.rollback()

            current_app.logger.exception(
                (
                    "Erro de integridade ao criar "
                    "novo vínculo profissional: %s"
                ),
                erro,
            )

            return {
                "sucesso": False,
                "mensagem": (
                    "Não foi possível criar o vínculo "
                    "porque existem dados incompatíveis "
                    "ou duplicados."
                ),
            }

        except SQLAlchemyError as erro:
            db.session.rollback()

            current_app.logger.exception(
                (
                    "Erro de base de dados ao criar "
                    "novo vínculo profissional: %s"
                ),
                erro,
            )

            return {
                "sucesso": False,
                "mensagem": (
                    "Não foi possível criar "
                    "o novo vínculo profissional."
                ),
            }

        except Exception as erro:
            db.session.rollback()

            current_app.logger.exception(
                (
                    "Erro inesperado ao criar "
                    "novo vínculo profissional: %s"
                ),
                erro,
            )

            return {
                "sucesso": False,
                "mensagem": (
                    "Ocorreu um erro inesperado "
                    "ao criar o novo vínculo."
                ),
            }
