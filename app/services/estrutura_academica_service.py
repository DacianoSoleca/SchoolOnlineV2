from datetime import datetime, timezone

from flask import current_app
from sqlalchemy.exc import (
    IntegrityError,
    SQLAlchemyError,
)

from app.extensions import db
from app.models import (
    AnoLetivo,
    Classe,
    Funcionario,
    Turma,
)


class EstruturaAcademicaService:
    """
    Motor de configuração académica da escola.

    Responsabilidades:
    - criar catálogo inicial de classes;
    - listar classes ativas;
    - criar e gerir turmas por ano letivo;
    - validar escopo por escola;
    - validar classe, ano letivo e diretor de turma;
    - preservar histórico através de estados,
      evitando DELETE físico.
    """

    ESTADO_ATIVO = "ativo"
    ESTADO_INATIVO = "inativo"
    ESTADO_ARQUIVADO = "arquivado"

    TURNOS = {
        "manha",
        "tarde",
        "noite",
        "integral",
        "outro",
    }

    CATALOGO_CLASSES = (
        {"codigo": "INICIACAO", "nome": "Iniciação", "nivel": 0, "ciclo": "Iniciação", "ordem": 0},
        {"codigo": "1_CLASSE", "nome": "1.ª Classe", "nivel": 1, "ciclo": "Ensino Primário", "ordem": 10},
        {"codigo": "2_CLASSE", "nome": "2.ª Classe", "nivel": 2, "ciclo": "Ensino Primário", "ordem": 20},
        {"codigo": "3_CLASSE", "nome": "3.ª Classe", "nivel": 3, "ciclo": "Ensino Primário", "ordem": 30},
        {"codigo": "4_CLASSE", "nome": "4.ª Classe", "nivel": 4, "ciclo": "Ensino Primário", "ordem": 40},
        {"codigo": "5_CLASSE", "nome": "5.ª Classe", "nivel": 5, "ciclo": "Ensino Primário", "ordem": 50},
        {"codigo": "6_CLASSE", "nome": "6.ª Classe", "nivel": 6, "ciclo": "Ensino Primário", "ordem": 60},
        {"codigo": "7_CLASSE", "nome": "7.ª Classe", "nivel": 7, "ciclo": "I Ciclo do Ensino Secundário", "ordem": 70},
        {"codigo": "8_CLASSE", "nome": "8.ª Classe", "nivel": 8, "ciclo": "I Ciclo do Ensino Secundário", "ordem": 80},
        {"codigo": "9_CLASSE", "nome": "9.ª Classe", "nivel": 9, "ciclo": "I Ciclo do Ensino Secundário", "ordem": 90},
        {"codigo": "10_CLASSE", "nome": "10.ª Classe", "nivel": 10, "ciclo": "II Ciclo do Ensino Secundário", "ordem": 100},
        {"codigo": "11_CLASSE", "nome": "11.ª Classe", "nivel": 11, "ciclo": "II Ciclo do Ensino Secundário", "ordem": 110},
        {"codigo": "12_CLASSE", "nome": "12.ª Classe", "nivel": 12, "ciclo": "II Ciclo do Ensino Secundário", "ordem": 120},
    )

    @staticmethod
    def _texto(valor):
        if valor is None:
            return ""
        return str(valor).strip()

    @staticmethod
    def _inteiro(valor):
        if valor in {None, ""}:
            return None
        try:
            return int(valor)
        except (TypeError, ValueError):
            return None

    @staticmethod
    def _agora():
        return datetime.now(timezone.utc)

    @staticmethod
    def listar_classes(*, escola_id, apenas_ativas=True):
        consulta = db.select(Classe).where(
            Classe.escola_id == escola_id
        )

        if apenas_ativas:
            consulta = consulta.where(
                Classe.estado == EstruturaAcademicaService.ESTADO_ATIVO
            )

        consulta = consulta.order_by(
            Classe.ordem.asc(),
            Classe.nivel.asc(),
            Classe.nome.asc(),
        )

        return db.session.execute(consulta).scalars().all()

    @staticmethod
    def criar_catalogo_classes(*, escola, utilizador=None, commit=True):
        if escola is None:
            return {
                "sucesso": False,
                "mensagem": "Escola inválida.",
            }

        try:
            criadas = 0
            atualizadas = 0

            existentes = {
                classe.codigo: classe
                for classe in (
                    db.session.execute(
                        db.select(Classe).where(
                            Classe.escola_id == escola.id
                        )
                    )
                    .scalars()
                    .all()
                )
            }

            for dados in EstruturaAcademicaService.CATALOGO_CLASSES:
                classe = existentes.get(dados["codigo"])

                if classe is None:
                    classe = Classe(
                        escola_id=escola.id,
                        codigo=dados["codigo"],
                        nome=dados["nome"],
                        nivel=dados["nivel"],
                        ciclo=dados["ciclo"],
                        ordem=dados["ordem"],
                        estado=EstruturaAcademicaService.ESTADO_ATIVO,
                        e_sistema=True,
                        criado_por_id=utilizador.id if utilizador else None,
                    )
                    db.session.add(classe)
                    criadas += 1
                    continue

                classe.nome = dados["nome"]
                classe.nivel = dados["nivel"]
                classe.ciclo = dados["ciclo"]
                classe.ordem = dados["ordem"]
                classe.e_sistema = True

                if classe.estado == EstruturaAcademicaService.ESTADO_ARQUIVADO:
                    classe.estado = EstruturaAcademicaService.ESTADO_ATIVO
                    classe.arquivado_em = None

                atualizadas += 1

            db.session.flush()

            if commit:
                db.session.commit()

            return {
                "sucesso": True,
                "mensagem": "Catálogo de classes preparado com sucesso.",
                "criadas": criadas,
                "atualizadas": atualizadas,
            }

        except Exception as erro:
            db.session.rollback()
            current_app.logger.exception(
                "Erro ao criar catálogo de classes: %s",
                erro,
            )
            return {
                "sucesso": False,
                "mensagem": "Não foi possível preparar o catálogo de classes.",
            }

    @staticmethod
    def _obter_ano_letivo(*, escola_id, ano_letivo_id):
        ano_letivo_id = EstruturaAcademicaService._inteiro(ano_letivo_id)
        if ano_letivo_id is None:
            return None

        return (
            db.session.execute(
                db.select(AnoLetivo).where(
                    AnoLetivo.id == ano_letivo_id,
                    AnoLetivo.escola_id == escola_id,
                )
            )
            .scalar_one_or_none()
        )

    @staticmethod
    def _obter_classe(*, escola_id, classe_id):
        classe_id = EstruturaAcademicaService._inteiro(classe_id)
        if classe_id is None:
            return None

        return (
            db.session.execute(
                db.select(Classe).where(
                    Classe.id == classe_id,
                    Classe.escola_id == escola_id,
                )
            )
            .scalar_one_or_none()
        )

    @staticmethod
    def _obter_diretor_turma(*, escola_id, funcionario_id):
        funcionario_id = EstruturaAcademicaService._inteiro(funcionario_id)
        if funcionario_id is None:
            return None

        return (
            db.session.execute(
                db.select(Funcionario).where(
                    Funcionario.id == funcionario_id,
                    Funcionario.escola_id == escola_id,
                    Funcionario.estado == "ativo",
                )
            )
            .scalar_one_or_none()
        )

    @staticmethod
    def validar_dados_turma(*, escola_id, dados):
        ano_letivo = EstruturaAcademicaService._obter_ano_letivo(
            escola_id=escola_id,
            ano_letivo_id=dados.get("ano_letivo_id"),
        )

        if ano_letivo is None:
            return {
                "sucesso": False,
                "mensagem": "Selecione um ano letivo válido.",
            }

        classe = EstruturaAcademicaService._obter_classe(
            escola_id=escola_id,
            classe_id=dados.get("classe_id"),
        )

        if (
            classe is None
            or classe.estado != EstruturaAcademicaService.ESTADO_ATIVO
        ):
            return {
                "sucesso": False,
                "mensagem": "Selecione uma classe ativa.",
            }

        codigo = EstruturaAcademicaService._texto(
            dados.get("codigo")
        ).upper()

        nome = EstruturaAcademicaService._texto(
            dados.get("nome")
        )

        if not codigo:
            return {
                "sucesso": False,
                "mensagem": "Informe o código da turma.",
            }

        if not nome:
            return {
                "sucesso": False,
                "mensagem": "Informe o nome da turma.",
            }

        turno = EstruturaAcademicaService._texto(
            dados.get("turno")
        ).lower()

        if (
            turno
            and turno not in EstruturaAcademicaService.TURNOS
        ):
            return {
                "sucesso": False,
                "mensagem": "Turno inválido.",
            }

        capacidade = EstruturaAcademicaService._inteiro(
            dados.get("capacidade")
        )

        if capacidade is not None and capacidade <= 0:
            return {
                "sucesso": False,
                "mensagem": "A capacidade deve ser maior que zero.",
            }

        diretor_turma = None
        diretor_turma_id = EstruturaAcademicaService._inteiro(
            dados.get("diretor_turma_id")
        )

        if diretor_turma_id is not None:
            diretor_turma = EstruturaAcademicaService._obter_diretor_turma(
                escola_id=escola_id,
                funcionario_id=diretor_turma_id,
            )
            if diretor_turma is None:
                return {
                    "sucesso": False,
                    "mensagem": "Diretor de turma inválido.",
                }

        return {
            "sucesso": True,
            "ano_letivo": ano_letivo,
            "classe": classe,
            "diretor_turma": diretor_turma,
            "codigo": codigo,
            "nome": nome,
            "turno": turno or None,
            "capacidade": capacidade,
        }

    @staticmethod
    def listar_turmas(
        *,
        escola_id,
        ano_letivo_id=None,
        classe_id=None,
        estado=None,
    ):
        consulta = db.select(Turma).where(
            Turma.escola_id == escola_id
        )

        ano_letivo_id = EstruturaAcademicaService._inteiro(ano_letivo_id)
        classe_id = EstruturaAcademicaService._inteiro(classe_id)
        estado = EstruturaAcademicaService._texto(estado)

        if ano_letivo_id:
            consulta = consulta.where(
                Turma.ano_letivo_id == ano_letivo_id
            )

        if classe_id:
            consulta = consulta.where(
                Turma.classe_id == classe_id
            )

        if estado:
            consulta = consulta.where(
                Turma.estado == estado
            )

        consulta = consulta.order_by(
            Turma.ordem.asc(),
            Turma.nome.asc(),
        )

        return db.session.execute(consulta).scalars().all()

    @staticmethod
    def obter_turma(*, escola_id, turma_id):
        turma_id = EstruturaAcademicaService._inteiro(turma_id)
        if turma_id is None:
            return None

        return (
            db.session.execute(
                db.select(Turma).where(
                    Turma.id == turma_id,
                    Turma.escola_id == escola_id,
                )
            )
            .scalar_one_or_none()
        )

    @staticmethod
    def criar_turma(*, escola_id, utilizador, dados, commit=True):
        validacao = EstruturaAcademicaService.validar_dados_turma(
            escola_id=escola_id,
            dados=dados,
        )

        if not validacao["sucesso"]:
            return validacao

        try:
            duplicada = (
                db.session.execute(
                    db.select(Turma.id).where(
                        Turma.escola_id == escola_id,
                        Turma.ano_letivo_id == validacao["ano_letivo"].id,
                        db.or_(
                            Turma.codigo == validacao["codigo"],
                            Turma.nome == validacao["nome"],
                        ),
                    )
                )
                .scalar_one_or_none()
            )

            if duplicada is not None:
                return {
                    "sucesso": False,
                    "mensagem": (
                        "Já existe uma turma com este código ou nome "
                        "neste ano letivo."
                    ),
                }

            turma = Turma(
                escola_id=escola_id,
                ano_letivo_id=validacao["ano_letivo"].id,
                classe_id=validacao["classe"].id,
                codigo=validacao["codigo"],
                nome=validacao["nome"],
                descricao=EstruturaAcademicaService._texto(
                    dados.get("descricao")
                ) or None,
                turno=validacao["turno"],
                sala=EstruturaAcademicaService._texto(
                    dados.get("sala")
                ) or None,
                capacidade=validacao["capacidade"],
                diretor_turma_id=(
                    validacao["diretor_turma"].id
                    if validacao["diretor_turma"]
                    else None
                ),
                ordem=EstruturaAcademicaService._inteiro(
                    dados.get("ordem")
                ) or 0,
                estado=EstruturaAcademicaService.ESTADO_ATIVO,
                criado_por_id=utilizador.id if utilizador else None,
            )

            db.session.add(turma)
            db.session.flush()

            if commit:
                db.session.commit()

            return {
                "sucesso": True,
                "mensagem": "Turma criada com sucesso.",
                "turma": turma,
            }

        except IntegrityError as erro:
            db.session.rollback()
            current_app.logger.exception(
                "Erro de integridade ao criar turma: %s",
                erro,
            )
            return {
                "sucesso": False,
                "mensagem": "Já existe uma turma com dados equivalentes.",
            }

        except SQLAlchemyError as erro:
            db.session.rollback()
            current_app.logger.exception(
                "Erro de base de dados ao criar turma: %s",
                erro,
            )
            return {
                "sucesso": False,
                "mensagem": "Não foi possível criar a turma.",
            }

    @staticmethod
    def atualizar_turma(
        *,
        escola_id,
        turma_id,
        utilizador,
        dados,
        commit=True,
    ):
        turma = EstruturaAcademicaService.obter_turma(
            escola_id=escola_id,
            turma_id=turma_id,
        )

        if turma is None:
            return {
                "sucesso": False,
                "mensagem": "Turma não encontrada.",
            }

        if turma.estado == EstruturaAcademicaService.ESTADO_ARQUIVADO:
            return {
                "sucesso": False,
                "mensagem": "Uma turma arquivada não pode ser editada.",
            }

        validacao = EstruturaAcademicaService.validar_dados_turma(
            escola_id=escola_id,
            dados=dados,
        )

        if not validacao["sucesso"]:
            return validacao

        try:
            duplicada = (
                db.session.execute(
                    db.select(Turma.id).where(
                        Turma.escola_id == escola_id,
                        Turma.ano_letivo_id == validacao["ano_letivo"].id,
                        Turma.id != turma.id,
                        db.or_(
                            Turma.codigo == validacao["codigo"],
                            Turma.nome == validacao["nome"],
                        ),
                    )
                )
                .scalar_one_or_none()
            )

            if duplicada is not None:
                return {
                    "sucesso": False,
                    "mensagem": (
                        "Já existe outra turma com este código ou nome "
                        "neste ano letivo."
                    ),
                }

            turma.ano_letivo_id = validacao["ano_letivo"].id
            turma.classe_id = validacao["classe"].id
            turma.codigo = validacao["codigo"]
            turma.nome = validacao["nome"]
            turma.descricao = EstruturaAcademicaService._texto(
                dados.get("descricao")
            ) or None
            turma.turno = validacao["turno"]
            turma.sala = EstruturaAcademicaService._texto(
                dados.get("sala")
            ) or None
            turma.capacidade = validacao["capacidade"]
            turma.diretor_turma_id = (
                validacao["diretor_turma"].id
                if validacao["diretor_turma"]
                else None
            )
            turma.ordem = EstruturaAcademicaService._inteiro(
                dados.get("ordem")
            ) or 0

            db.session.flush()

            if commit:
                db.session.commit()

            return {
                "sucesso": True,
                "mensagem": "Turma atualizada com sucesso.",
                "turma": turma,
            }

        except Exception as erro:
            db.session.rollback()
            current_app.logger.exception(
                "Erro ao atualizar turma: %s",
                erro,
            )
            return {
                "sucesso": False,
                "mensagem": "Não foi possível atualizar a turma.",
            }

    @staticmethod
    def alterar_estado_turma(
        *,
        escola_id,
        turma_id,
        estado,
        commit=True,
    ):
        turma = EstruturaAcademicaService.obter_turma(
            escola_id=escola_id,
            turma_id=turma_id,
        )

        if turma is None:
            return {
                "sucesso": False,
                "mensagem": "Turma não encontrada.",
            }

        if estado not in {
            EstruturaAcademicaService.ESTADO_ATIVO,
            EstruturaAcademicaService.ESTADO_INATIVO,
            EstruturaAcademicaService.ESTADO_ARQUIVADO,
        }:
            return {
                "sucesso": False,
                "mensagem": "Estado de turma inválido.",
            }

        try:
            turma.estado = estado

            if estado == EstruturaAcademicaService.ESTADO_ARQUIVADO:
                turma.arquivado_em = EstruturaAcademicaService._agora()
            else:
                turma.arquivado_em = None

            db.session.flush()

            if commit:
                db.session.commit()

            return {
                "sucesso": True,
                "mensagem": "Estado da turma atualizado com sucesso.",
                "turma": turma,
            }

        except Exception as erro:
            db.session.rollback()
            current_app.logger.exception(
                "Erro ao alterar estado da turma: %s",
                erro,
            )
            return {
                "sucesso": False,
                "mensagem": "Não foi possível alterar o estado da turma.",
            }