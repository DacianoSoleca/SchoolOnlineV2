from pathlib import Path
from uuid import uuid4

from flask import current_app
from sqlalchemy import or_
from sqlalchemy.exc import (
    IntegrityError,
    SQLAlchemyError,
)
from werkzeug.utils import secure_filename

from app.extensions import db
from app.models import (
    Aluno,
    AlunoEncarregado,
    AlunoServico,
    EncarregadoEducacao,
    ServicoEscola,
)


class AlunoService:
    """
    Motor operacional do cadastro de alunos.

    Responsabilidades:
    - listar e pesquisar alunos por escola;
    - criar e atualizar cadastro;
    - gerir fotografia;
    - criar/associar encarregado principal;
    - arquivar/restaurar aluno;
    - preservar o escopo escolar.
    """

    ESTADO_ATIVO = "ativo"
    ESTADO_INATIVO = "inativo"
    ESTADO_ARQUIVADO = "arquivado"

    EXTENSOES_FOTO = {
        "jpg",
        "jpeg",
        "png",
        "webp",
    }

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
    def _data(valor):
        if valor in {None, ""}:
            return None

        from datetime import date

        if isinstance(valor, date):
            return valor

        try:
            return date.fromisoformat(str(valor))
        except (TypeError, ValueError):
            return None

    @staticmethod
    def listar(
        *,
        escola_id,
        pesquisa=None,
        estado=None,
    ):
        consulta = db.select(Aluno).where(
            Aluno.escola_id == escola_id
        )

        pesquisa = AlunoService._texto(pesquisa)
        estado = AlunoService._texto(estado)

        if pesquisa:
            termo = f"%{pesquisa}%"
            consulta = consulta.where(
                or_(
                    Aluno.nome_completo.ilike(termo),
                    Aluno.codigo.ilike(termo),
                    Aluno.numero_processo.ilike(termo),
                    Aluno.numero_documento.ilike(termo),
                    Aluno.telefone.ilike(termo),
                    Aluno.email.ilike(termo),
                )
            )

        if estado:
            consulta = consulta.where(
                Aluno.estado == estado
            )

        consulta = consulta.order_by(
            Aluno.nome_completo.asc()
        )

        return db.session.execute(consulta).scalars().all()

    @staticmethod
    def obter(
        *,
        escola_id,
        aluno_id,
    ):
        aluno_id = AlunoService._inteiro(aluno_id)
        if aluno_id is None:
            return None

        return (
            db.session.execute(
                db.select(Aluno).where(
                    Aluno.id == aluno_id,
                    Aluno.escola_id == escola_id,
                )
            )
            .scalar_one_or_none()
        )

    @staticmethod
    def _gerar_codigo(escola_id):
        quantidade = (
            db.session.execute(
                db.select(db.func.count(Aluno.id)).where(
                    Aluno.escola_id == escola_id
                )
            )
            .scalar_one()
        )
        return f"ALU-{int(quantidade) + 1:06d}"

    @staticmethod
    def _validar_extensao_foto(nome):
        if "." not in nome:
            return False
        extensao = nome.rsplit(".", 1)[1].lower()
        return extensao in AlunoService.EXTENSOES_FOTO

    @staticmethod
    def guardar_fotografia(
        *,
        escola_id,
        ficheiro,
    ):
        if (
            ficheiro is None
            or not getattr(ficheiro, "filename", "")
        ):
            return {
                "sucesso": True,
                "caminho": None,
            }

        nome_original = secure_filename(
            ficheiro.filename
        )

        if not AlunoService._validar_extensao_foto(
            nome_original
        ):
            return {
                "sucesso": False,
                "mensagem": (
                    "Formato de fotografia inválido. "
                    "Use JPG, JPEG, PNG ou WEBP."
                ),
            }

        extensao = nome_original.rsplit(
            ".",
            1,
        )[1].lower()

        nome_final = (
            f"{uuid4().hex}.{extensao}"
        )

        pasta = (
            Path(current_app.static_folder)
            / "uploads"
            / "alunos"
            / str(escola_id)
        )

        pasta.mkdir(
            parents=True,
            exist_ok=True,
        )

        destino = pasta / nome_final
        ficheiro.save(destino)

        return {
            "sucesso": True,
            "caminho": (
                f"uploads/alunos/"
                f"{escola_id}/"
                f"{nome_final}"
            ),
        }

    @staticmethod
    def _aplicar_dados(
        *,
        aluno,
        dados,
    ):
        aluno.nome = AlunoService._texto(
            dados.get("nome")
        )
        aluno.sobrenome = AlunoService._texto(
            dados.get("sobrenome")
        )
        aluno.nome_completo = (
            f"{aluno.nome} {aluno.sobrenome}"
        ).strip()

        aluno.tipo_documento = (
            AlunoService._texto(
                dados.get("tipo_documento")
            )
            or None
        )
        aluno.numero_documento = (
            AlunoService._texto(
                dados.get("numero_documento")
            )
            or None
        )
        aluno.nif = (
            AlunoService._texto(
                dados.get("nif")
            )
            or None
        )
        aluno.numero_registo_nascimento = (
            AlunoService._texto(
                dados.get("numero_registo_nascimento")
            )
            or None
        )

        aluno.data_nascimento = (
            AlunoService._data(
                dados.get("data_nascimento")
            )
        )
        aluno.sexo = (
            AlunoService._texto(
                dados.get("sexo")
            )
            or None
        )
        aluno.nacionalidade = (
            AlunoService._texto(
                dados.get("nacionalidade")
            )
            or "Angolana"
        )
        aluno.naturalidade = (
            AlunoService._texto(
                dados.get("naturalidade")
            )
            or None
        )

        aluno.email = (
            AlunoService._texto(
                dados.get("email")
            )
            or None
        )
        aluno.telefone = (
            AlunoService._texto(
                dados.get("telefone")
            )
            or None
        )
        aluno.telefone_alternativo = (
            AlunoService._texto(
                dados.get("telefone_alternativo")
            )
            or None
        )

        aluno.pais = (
            AlunoService._texto(
                dados.get("pais")
            )
            or "Angola"
        )
        aluno.provincia_id = (
            AlunoService._inteiro(
                dados.get("provincia_id")
            )
        )
        aluno.municipio_id = (
            AlunoService._inteiro(
                dados.get("municipio_id")
            )
        )
        aluno.endereco = (
            AlunoService._texto(
                dados.get("endereco")
            )
            or None
        )
        aluno.bairro = (
            AlunoService._texto(
                dados.get("bairro")
            )
            or None
        )

        aluno.numero_processo = (
            AlunoService._texto(
                dados.get("numero_processo")
            )
            or None
        )
        aluno.escola_anterior = (
            AlunoService._texto(
                dados.get("escola_anterior")
            )
            or None
        )
        aluno.classe_anterior = (
            AlunoService._texto(
                dados.get("classe_anterior")
            )
            or None
        )
        aluno.ano_letivo_anterior = (
            AlunoService._texto(
                dados.get("ano_letivo_anterior")
            )
            or None
        )

        aluno.grupo_sanguineo = (
            AlunoService._texto(
                dados.get("grupo_sanguineo")
            )
            or None
        )
        aluno.alergias = (
            AlunoService._texto(
                dados.get("alergias")
            )
            or None
        )
        aluno.necessidades_especiais = (
            AlunoService._texto(
                dados.get("necessidades_especiais")
            )
            or None
        )
        aluno.observacoes_saude = (
            AlunoService._texto(
                dados.get("observacoes_saude")
            )
            or None
        )

        aluno.observacoes = (
            AlunoService._texto(
                dados.get("observacoes")
            )
            or None
        )

    @staticmethod
    def listar_servicos_escola(*, escola_id):
        return (
            db.session.execute(
                db.select(ServicoEscola)
                .where(
                    ServicoEscola.escola_id == escola_id,
                    ServicoEscola.estado == "ativo",
                )
                .order_by(
                    ServicoEscola.ordem.asc(),
                    ServicoEscola.nome.asc(),
                )
            )
            .scalars()
            .all()
        )

    @staticmethod
    def obter_servicos_aluno(*, escola_id, aluno_id, apenas_ativos=True):
        consulta = (
            db.select(AlunoServico)
            .join(ServicoEscola, AlunoServico.servico_id == ServicoEscola.id)
            .where(
                AlunoServico.escola_id == escola_id,
                AlunoServico.aluno_id == aluno_id,
            )
            .order_by(ServicoEscola.ordem.asc(), ServicoEscola.nome.asc())
        )
        if apenas_ativos:
            consulta = consulta.where(AlunoServico.estado == "ativo")
        return db.session.execute(consulta).scalars().all()

    @staticmethod
    def sincronizar_servicos(
        *, escola_id, aluno, servicos_ids, utilizador=None, commit=True
    ):
        ids = set()
        for valor in servicos_ids or []:
            servico_id = AlunoService._inteiro(valor)
            if servico_id:
                ids.add(servico_id)

        servicos = AlunoService.listar_servicos_escola(escola_id=escola_id)
        por_id = {servico.id: servico for servico in servicos}

        # Serviços obrigatórios ativos pertencem sempre ao aluno.
        ids.update(servico.id for servico in servicos if servico.obrigatorio)

        invalidos = ids.difference(por_id)
        if invalidos:
            return {
                "sucesso": False,
                "mensagem": "Foi selecionado um serviço inválido ou inativo.",
            }

        existentes = {
            item.servico_id: item
            for item in AlunoService.obter_servicos_aluno(
                escola_id=escola_id,
                aluno_id=aluno.id,
                apenas_ativos=False,
            )
        }

        agora = db.func.now()
        for servico in servicos:
            item = existentes.get(servico.id)
            if servico.id in ids:
                if item is None:
                    item = AlunoServico(
                        escola_id=escola_id,
                        aluno_id=aluno.id,
                        servico_id=servico.id,
                        estado="ativo",
                        origem="cadastro_aluno",
                        obrigatorio_no_momento=bool(servico.obrigatorio),
                        valor_referencia=servico.valor,
                        criado_por_id=(utilizador.id if utilizador else None),
                    )
                    db.session.add(item)
                else:
                    item.estado = "ativo"
                    item.cancelado_em = None
                    item.obrigatorio_no_momento = bool(servico.obrigatorio)
                    item.valor_referencia = servico.valor
            elif item is not None and item.estado == "ativo":
                item.estado = "cancelado"
                item.cancelado_em = agora

        db.session.flush()
        if commit:
            db.session.commit()

        return {
            "sucesso": True,
            "servicos": AlunoService.obter_servicos_aluno(
                escola_id=escola_id, aluno_id=aluno.id
            ),
        }

    @staticmethod
    def criar(
        *,
        escola_id,
        utilizador,
        dados,
        fotografia=None,
        servicos_ids=None,
        commit=True,
    ):
        nome = AlunoService._texto(
            dados.get("nome")
        )
        sobrenome = AlunoService._texto(
            dados.get("sobrenome")
        )

        if not nome or not sobrenome:
            return {
                "sucesso": False,
                "mensagem": (
                    "Informe o nome e o sobrenome "
                    "do aluno."
                ),
            }

        try:
            aluno = Aluno(
                escola_id=escola_id,
                codigo=AlunoService._gerar_codigo(
                    escola_id
                ),
                nome=nome,
                sobrenome=sobrenome,
                nome_completo=(
                    f"{nome} {sobrenome}"
                ).strip(),
                estado=AlunoService.ESTADO_ATIVO,
                criado_por_id=(
                    utilizador.id
                    if utilizador
                    else None
                ),
            )

            AlunoService._aplicar_dados(
                aluno=aluno,
                dados=dados,
            )

            resultado_foto = (
                AlunoService.guardar_fotografia(
                    escola_id=escola_id,
                    ficheiro=fotografia,
                )
            )

            if not resultado_foto["sucesso"]:
                return resultado_foto

            if resultado_foto["caminho"]:
                aluno.fotografia = (
                    resultado_foto["caminho"]
                )

            db.session.add(aluno)
            db.session.flush()

            resultado_servicos = AlunoService.sincronizar_servicos(
                escola_id=escola_id,
                aluno=aluno,
                servicos_ids=servicos_ids,
                utilizador=utilizador,
                commit=False,
            )
            if not resultado_servicos["sucesso"]:
                db.session.rollback()
                return resultado_servicos

            if commit:
                db.session.commit()

            return {
                "sucesso": True,
                "mensagem": (
                    "Aluno cadastrado com sucesso."
                ),
                "aluno": aluno,
            }

        except IntegrityError as erro:
            db.session.rollback()
            current_app.logger.exception(
                "Erro de integridade ao criar aluno: %s",
                erro,
            )
            return {
                "sucesso": False,
                "mensagem": (
                    "Já existe um aluno com o mesmo "
                    "documento, processo ou código."
                ),
            }

        except SQLAlchemyError as erro:
            db.session.rollback()
            current_app.logger.exception(
                "Erro de base de dados ao criar aluno: %s",
                erro,
            )
            return {
                "sucesso": False,
                "mensagem": (
                    "Não foi possível cadastrar o aluno."
                ),
            }

    @staticmethod
    def atualizar(
        *,
        escola_id,
        aluno_id,
        utilizador,
        dados,
        fotografia=None,
        servicos_ids=None,
        commit=True,
    ):
        aluno = AlunoService.obter(
            escola_id=escola_id,
            aluno_id=aluno_id,
        )

        if aluno is None:
            return {
                "sucesso": False,
                "mensagem": "Aluno não encontrado.",
            }

        if aluno.estado == AlunoService.ESTADO_ARQUIVADO:
            return {
                "sucesso": False,
                "mensagem": (
                    "Um aluno arquivado não pode "
                    "ser editado."
                ),
            }

        nome = AlunoService._texto(
            dados.get("nome")
        )
        sobrenome = AlunoService._texto(
            dados.get("sobrenome")
        )

        if not nome or not sobrenome:
            return {
                "sucesso": False,
                "mensagem": (
                    "Informe o nome e o sobrenome "
                    "do aluno."
                ),
            }

        try:
            AlunoService._aplicar_dados(
                aluno=aluno,
                dados=dados,
            )

            resultado_foto = (
                AlunoService.guardar_fotografia(
                    escola_id=escola_id,
                    ficheiro=fotografia,
                )
            )

            if not resultado_foto["sucesso"]:
                return resultado_foto

            if resultado_foto["caminho"]:
                aluno.fotografia = (
                    resultado_foto["caminho"]
                )

            resultado_servicos = AlunoService.sincronizar_servicos(
                escola_id=escola_id,
                aluno=aluno,
                servicos_ids=servicos_ids,
                utilizador=utilizador,
                commit=False,
            )
            if not resultado_servicos["sucesso"]:
                db.session.rollback()
                return resultado_servicos

            db.session.flush()

            if commit:
                db.session.commit()

            return {
                "sucesso": True,
                "mensagem": (
                    "Dados do aluno atualizados "
                    "com sucesso."
                ),
                "aluno": aluno,
            }

        except Exception as erro:
            db.session.rollback()
            current_app.logger.exception(
                "Erro ao atualizar aluno: %s",
                erro,
            )
            return {
                "sucesso": False,
                "mensagem": (
                    "Não foi possível atualizar "
                    "o aluno."
                ),
            }

    @staticmethod
    def alterar_estado(
        *,
        escola_id,
        aluno_id,
        estado,
        motivo=None,
        commit=True,
    ):
        aluno = AlunoService.obter(
            escola_id=escola_id,
            aluno_id=aluno_id,
        )

        if aluno is None:
            return {
                "sucesso": False,
                "mensagem": "Aluno não encontrado.",
            }

        if estado not in {
            AlunoService.ESTADO_ATIVO,
            AlunoService.ESTADO_INATIVO,
            AlunoService.ESTADO_ARQUIVADO,
        }:
            return {
                "sucesso": False,
                "mensagem": "Estado inválido.",
            }

        try:
            aluno.estado = estado
            aluno.motivo_inativacao = (
                AlunoService._texto(motivo)
                or None
            )

            if estado == AlunoService.ESTADO_ARQUIVADO:
                aluno.arquivado_em = db.func.now()
            else:
                aluno.arquivado_em = None

            db.session.flush()

            if commit:
                db.session.commit()

            return {
                "sucesso": True,
                "mensagem": (
                    "Estado do aluno atualizado "
                    "com sucesso."
                ),
                "aluno": aluno,
            }

        except Exception as erro:
            db.session.rollback()
            current_app.logger.exception(
                "Erro ao alterar estado do aluno: %s",
                erro,
            )
            return {
                "sucesso": False,
                "mensagem": (
                    "Não foi possível alterar "
                    "o estado do aluno."
                ),
            }

    @staticmethod
    def associar_encarregado(
        *,
        escola_id,
        aluno_id,
        utilizador,
        dados,
        commit=True,
    ):
        aluno = AlunoService.obter(
            escola_id=escola_id,
            aluno_id=aluno_id,
        )

        if aluno is None:
            return {
                "sucesso": False,
                "mensagem": "Aluno não encontrado.",
            }

        nome = AlunoService._texto(
            dados.get("nome")
        )
        telefone = AlunoService._texto(
            dados.get("telefone")
        )

        if not nome or not telefone:
            return {
                "sucesso": False,
                "mensagem": (
                    "Informe pelo menos o nome "
                    "e telefone do encarregado."
                ),
            }

        numero_documento = (
            AlunoService._texto(
                dados.get("numero_documento")
            )
            or None
        )

        try:
            encarregado = None

            if numero_documento:
                encarregado = (
                    db.session.execute(
                        db.select(
                            EncarregadoEducacao
                        )
                        .where(
                            EncarregadoEducacao.escola_id
                            == escola_id,
                            EncarregadoEducacao.numero_documento
                            == numero_documento,
                        )
                    )
                    .scalar_one_or_none()
                )

            if encarregado is None:
                encarregado = (
                    db.session.execute(
                        db.select(
                            EncarregadoEducacao
                        )
                        .where(
                            EncarregadoEducacao.escola_id
                            == escola_id,
                            EncarregadoEducacao.telefone
                            == telefone,
                            EncarregadoEducacao.nome_completo
                            == nome,
                        )
                    )
                    .scalar_one_or_none()
                )

            if encarregado is None:
                encarregado = EncarregadoEducacao(
                    escola_id=escola_id,
                    nome=nome,
                    sobrenome=(
                        AlunoService._texto(
                            dados.get("sobrenome")
                        )
                        or None
                    ),
                    nome_completo=(
                        f"{nome} "
                        f"{AlunoService._texto(dados.get('sobrenome'))}"
                    ).strip(),
                    tipo_documento=(
                        AlunoService._texto(
                            dados.get("tipo_documento")
                        )
                        or None
                    ),
                    numero_documento=numero_documento,
                    nif=(
                        AlunoService._texto(
                            dados.get("nif")
                        )
                        or None
                    ),
                    profissao=(
                        AlunoService._texto(
                            dados.get("profissao")
                        )
                        or None
                    ),
                    local_trabalho=(
                        AlunoService._texto(
                            dados.get("local_trabalho")
                        )
                        or None
                    ),
                    email=(
                        AlunoService._texto(
                            dados.get("email")
                        )
                        or None
                    ),
                    telefone=telefone,
                    telefone_alternativo=(
                        AlunoService._texto(
                            dados.get("telefone_alternativo")
                        )
                        or None
                    ),
                    estado="ativo",
                    criado_por_id=(
                        utilizador.id
                        if utilizador
                        else None
                    ),
                )
                db.session.add(encarregado)
                db.session.flush()

            associacao = (
                db.session.execute(
                    db.select(
                        AlunoEncarregado
                    )
                    .where(
                        AlunoEncarregado.aluno_id
                        == aluno.id,
                        AlunoEncarregado.encarregado_id
                        == encarregado.id,
                    )
                )
                .scalar_one_or_none()
            )

            if associacao is None:
                associacao = AlunoEncarregado(
                    aluno_id=aluno.id,
                    encarregado_id=encarregado.id,
                    parentesco=(
                        AlunoService._texto(
                            dados.get("parentesco")
                        )
                        or "outro"
                    ),
                    e_principal=(
                        dados.get("e_principal")
                        in {True, "1", 1, "true", "on"}
                    ),
                    responsavel_financeiro=(
                        dados.get("responsavel_financeiro")
                        in {True, "1", 1, "true", "on"}
                    ),
                    autorizado_recolher=(
                        dados.get("autorizado_recolher")
                        in {True, "1", 1, "true", "on"}
                    ),
                    recebe_notificacoes=(
                        dados.get("recebe_notificacoes")
                        in {True, "1", 1, "true", "on"}
                    ),
                    estado="ativo",
                )
                db.session.add(associacao)

            if associacao.e_principal:
                outras = (
                    db.session.execute(
                        db.select(
                            AlunoEncarregado
                        )
                        .where(
                            AlunoEncarregado.aluno_id
                            == aluno.id,
                            AlunoEncarregado.id
                            != associacao.id,
                        )
                    )
                    .scalars()
                    .all()
                )

                for outra in outras:
                    outra.e_principal = False

            db.session.flush()

            if commit:
                db.session.commit()

            return {
                "sucesso": True,
                "mensagem": (
                    "Encarregado associado "
                    "com sucesso."
                ),
                "encarregado": encarregado,
                "associacao": associacao,
            }

        except Exception as erro:
            db.session.rollback()
            current_app.logger.exception(
                "Erro ao associar encarregado: %s",
                erro,
            )
            return {
                "sucesso": False,
                "mensagem": (
                    "Não foi possível associar "
                    "o encarregado."
                ),
            }
