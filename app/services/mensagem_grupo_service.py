from datetime import datetime, timezone

from sqlalchemy import or_
from sqlalchemy.exc import SQLAlchemyError

from app.extensions import db
from app.models import (
    Aluno,
    Matricula,
    MensagemGrupo,
    MensagemGrupoAnexo,
    MensagemGrupoItem,
    MensagemGrupoLeitura,
    MensagemGrupoMembro,
    MensagemGrupoReacao,
    Turma,
    Utilizador,
)


class MensagemGrupoService:
    EMOJIS = {"👍", "❤️", "😂", "😮", "😢", "👏"}

    @staticmethod
    def _nome_utilizador(utilizador):
        if utilizador is None:
            return "Utilizador"

        nome = (
            getattr(utilizador, "nome", None)
            or getattr(utilizador, "username", None)
            or "Utilizador"
        )
        apelido = getattr(utilizador, "apelido", None)
        return f"{nome} {apelido}".strip() if apelido else str(nome).strip()

    @staticmethod
    def _grupo_membro(*, escola_id, grupo_id, utilizador_id):
        return (
            db.session.execute(
                db.select(MensagemGrupoMembro)
                .join(
                    MensagemGrupo,
                    MensagemGrupo.id == MensagemGrupoMembro.grupo_id,
                )
                .where(
                    MensagemGrupo.id == grupo_id,
                    MensagemGrupo.escola_id == escola_id,
                    MensagemGrupo.estado == "ativo",
                    MensagemGrupoMembro.utilizador_id == utilizador_id,
                    MensagemGrupoMembro.estado == "ativo",
                )
            )
            .scalar_one_or_none()
        )

    @staticmethod
    def obter_grupo(*, escola_id, grupo_id, utilizador_id=None):
        grupo = (
            db.session.execute(
                db.select(MensagemGrupo).where(
                    MensagemGrupo.id == grupo_id,
                    MensagemGrupo.escola_id == escola_id,
                    MensagemGrupo.estado == "ativo",
                )
            )
            .scalar_one_or_none()
        )

        if grupo is None:
            return None

        if utilizador_id is not None:
            membro = MensagemGrupoService._grupo_membro(
                escola_id=escola_id,
                grupo_id=grupo_id,
                utilizador_id=utilizador_id,
            )
            if membro is None:
                return None

        return grupo

    @staticmethod
    def listar_grupos(*, escola_id, utilizador_id):
        grupos = (
            db.session.execute(
                db.select(MensagemGrupo)
                .join(
                    MensagemGrupoMembro,
                    MensagemGrupoMembro.grupo_id == MensagemGrupo.id,
                )
                .where(
                    MensagemGrupo.escola_id == escola_id,
                    MensagemGrupo.estado == "ativo",
                    MensagemGrupoMembro.utilizador_id == utilizador_id,
                    MensagemGrupoMembro.estado == "ativo",
                )
                .order_by(
                    MensagemGrupo.tipo.asc(),
                    MensagemGrupo.nome.asc(),
                )
            )
            .scalars()
            .all()
        )

        resultado = []
        for grupo in grupos:
            ultima = (
                db.session.execute(
                    db.select(MensagemGrupoItem)
                    .where(
                        MensagemGrupoItem.grupo_id == grupo.id,
                        MensagemGrupoItem.removida_em.is_(None),
                    )
                    .order_by(
                        MensagemGrupoItem.id.desc()
                    )
                )
                .scalars()
                .first()
            )

            leitura = (
                db.session.execute(
                    db.select(MensagemGrupoLeitura).where(
                        MensagemGrupoLeitura.grupo_id == grupo.id,
                        MensagemGrupoLeitura.utilizador_id == utilizador_id,
                    )
                )
                .scalar_one_or_none()
            )

            ultimo_lido = leitura.ultima_mensagem_id if leitura else 0

            nao_lidas = (
                db.session.execute(
                    db.select(db.func.count(MensagemGrupoItem.id)).where(
                        MensagemGrupoItem.grupo_id == grupo.id,
                        MensagemGrupoItem.id > (ultimo_lido or 0),
                        MensagemGrupoItem.remetente_id != utilizador_id,
                        MensagemGrupoItem.removida_em.is_(None),
                    )
                )
                .scalar_one()
                or 0
            )

            membros = (
                db.session.execute(
                    db.select(db.func.count(MensagemGrupoMembro.id)).where(
                        MensagemGrupoMembro.grupo_id == grupo.id,
                        MensagemGrupoMembro.estado == "ativo",
                    )
                )
                .scalar_one()
                or 0
            )

            resultado.append({
                "grupo": grupo,
                "ultima": ultima,
                "nao_lidas": int(nao_lidas),
                "total_membros": int(membros),
            })

        resultado.sort(
            key=lambda item: (
                (
                    item["ultima"].criada_em
                    if item["ultima"] is not None
                    else item["grupo"].criado_em
                ),
                item["grupo"].id,
            ),
            reverse=True,
        )

        return resultado

    @staticmethod
    def contar_nao_lidas(*, escola_id, utilizador_id):
        total = 0
        for item in MensagemGrupoService.listar_grupos(
            escola_id=escola_id,
            utilizador_id=utilizador_id,
        ):
            total += item["nao_lidas"]
        return total

    @staticmethod
    def _perfil_codigo(utilizador):
        perfil = getattr(utilizador, "perfil", None)
        codigo = getattr(perfil, "codigo", None) if perfil else None
        return str(codigo or "").strip().upper()

    @staticmethod
    def _utilizadores_publico(
        *,
        escola_id,
        publico,
        turma_id=None,
        excluir_utilizador_id=None,
    ):
        """
        Resolve automaticamente os membros de uma comunidade.

        Públicos suportados:
        - direcao: direção/secretaria/coordenação;
        - docentes: professores da escola;
        - turma: alunos com matrícula ativa na turma selecionada.

        O utilizador autenticado é sempre excluído desta seleção.
        Ele será adicionado separadamente como administrador do grupo.
        """
        publico = str(publico or "").strip().lower()

        if publico == "turma":
            if turma_id is None:
                return []

            turma = (
                db.session.execute(
                    db.select(Turma).where(
                        Turma.id == turma_id,
                        Turma.escola_id == escola_id,
                        Turma.estado == "ativo",
                    )
                )
                .scalar_one_or_none()
            )

            if turma is None:
                return []

            matriculas = (
                db.session.execute(
                    db.select(Matricula).where(
                        Matricula.escola_id == escola_id,
                        Matricula.turma_id == turma_id,
                    )
                )
                .scalars()
                .all()
            )

            ids = set()

            for matricula in matriculas:
                estado = str(
                    getattr(matricula, "estado", "") or ""
                ).strip().lower()

                if estado and estado not in {
                    "ativa",
                    "ativo",
                    "matriculado",
                }:
                    continue

                aluno = db.session.get(
                    Aluno,
                    matricula.aluno_id,
                )

                utilizador_id = getattr(
                    aluno,
                    "utilizador_id",
                    None,
                ) if aluno else None

                if not utilizador_id:
                    continue

                if (
                    excluir_utilizador_id is not None
                    and utilizador_id == excluir_utilizador_id
                ):
                    continue

                utilizador = db.session.get(
                    Utilizador,
                    utilizador_id,
                )

                if (
                    utilizador is not None
                    and utilizador.escola_id == escola_id
                    and getattr(utilizador, "estado", None) == "ativo"
                ):
                    ids.add(utilizador.id)

            return sorted(ids)

        utilizadores = (
            db.session.execute(
                db.select(Utilizador).where(
                    Utilizador.escola_id == escola_id,
                    Utilizador.estado == "ativo",
                )
            )
            .scalars()
            .all()
        )

        direcao_codigos = {
            "DIRETOR",
            "DIRECAO",
            "SECRETARIA",
            "SECRETARIO",
            "COORDENADOR",
            "COORDENACAO",
            "SUPERVISOR",
            "ADMIN_ESCOLA",
        }

        resultado = []

        for utilizador in utilizadores:
            if (
                excluir_utilizador_id is not None
                and utilizador.id == excluir_utilizador_id
            ):
                continue

            codigo = MensagemGrupoService._perfil_codigo(
                utilizador
            )

            if publico == "direcao":
                incluir = codigo in direcao_codigos
            elif publico == "docentes":
                incluir = codigo in {
                    "PROFESSOR",
                    "DOCENTE",
                }
            else:
                incluir = False

            if incluir:
                resultado.append(utilizador.id)

        return sorted(set(resultado))

    @staticmethod
    def turmas_disponiveis(
        *,
        escola_id,
    ):
        return (
            db.session.execute(
                db.select(Turma).where(
                    Turma.escola_id == escola_id,
                    Turma.estado == "ativo",
                ).order_by(
                    Turma.nome.asc(),
                    Turma.id.asc(),
                )
            )
            .scalars()
            .all()
        )

    @staticmethod
    def criar_por_publico(
        *,
        escola_id,
        criador_id,
        nome,
        descricao,
        publico,
        turma_id=None,
        commit=True,
    ):
        nome = (nome or "").strip()
        descricao = (descricao or "").strip()
        publico = str(publico or "").strip().lower()

        if not nome:
            return {
                "sucesso": False,
                "mensagem": "Informe o nome da comunidade.",
            }

        if publico not in {
            "direcao",
            "docentes",
            "turma",
        }:
            return {
                "sucesso": False,
                "mensagem": "Selecione o público da comunidade.",
            }

        criador = db.session.get(
            Utilizador,
            criador_id,
        )

        if (
            criador is None
            or criador.escola_id != escola_id
        ):
            return {
                "sucesso": False,
                "mensagem": "Criador inválido.",
            }

        if MensagemGrupoService._perfil_codigo(criador) == "ALUNO":
            return {
                "sucesso": False,
                "mensagem": "Alunos não podem criar comunidades institucionais.",
            }

        turma = None
        if publico == "turma":
            if turma_id is None:
                return {
                    "sucesso": False,
                    "mensagem": "Selecione a turma.",
                }

            turma = (
                db.session.execute(
                    db.select(Turma).where(
                        Turma.id == turma_id,
                        Turma.escola_id == escola_id,
                        Turma.estado == "ativo",
                    )
                )
                .scalar_one_or_none()
            )

            if turma is None:
                return {
                    "sucesso": False,
                    "mensagem": "Turma inválida.",
                }

        membros_ids = MensagemGrupoService._utilizadores_publico(
            escola_id=escola_id,
            publico=publico,
            turma_id=turma_id,
            excluir_utilizador_id=criador_id,
        )

        if not membros_ids:
            return {
                "sucesso": False,
                "mensagem": "Não existem utilizadores ativos para o público selecionado.",
            }

        tipo = {
            "direcao": "direcao",
            "docentes": "docentes",
            "turma": "comunidade_turma",
        }[publico]

        try:
            grupo = MensagemGrupo(
                escola_id=escola_id,
                nome=nome[:180],
                descricao=descricao[:500] or None,
                tipo=tipo,
                turma_id=(turma.id if turma else None),
                ano_letivo_id=(
                    getattr(turma, "ano_letivo_id", None)
                    if turma else None
                ),
                criado_por_id=criador_id,
                estado="ativo",
            )

            db.session.add(grupo)
            db.session.flush()

            db.session.add(
                MensagemGrupoMembro(
                    grupo_id=grupo.id,
                    utilizador_id=criador_id,
                    papel="administrador",
                    pode_publicar=True,
                    estado="ativo",
                )
            )

            papel_membro = (
                "aluno"
                if publico == "turma"
                else "membro"
            )

            for utilizador_id in membros_ids:
                db.session.add(
                    MensagemGrupoMembro(
                        grupo_id=grupo.id,
                        utilizador_id=utilizador_id,
                        papel=papel_membro,
                        pode_publicar=True,
                        estado="ativo",
                    )
                )

            if commit:
                db.session.commit()

            return {
                "sucesso": True,
                "mensagem": (
                    f"Comunidade criada com {len(membros_ids)} membro(s)."
                ),
                "grupo": grupo,
                "total_membros": len(membros_ids) + 1,
            }

        except SQLAlchemyError:
            db.session.rollback()
            return {
                "sucesso": False,
                "mensagem": "Não foi possível criar a comunidade.",
            }

    @staticmethod
    def criar_manual(
        *,
        escola_id,
        criador_id,
        nome,
        descricao=None,
        membros_ids=None,
        commit=True,
    ):
        nome = (nome or "").strip()
        if not nome:
            return {"sucesso": False, "mensagem": "Informe o nome do grupo."}

        criador = db.session.get(Utilizador, criador_id)
        if criador is None or criador.escola_id != escola_id:
            return {"sucesso": False, "mensagem": "Criador inválido."}

        perfil_codigo = getattr(getattr(criador, "perfil", None), "codigo", None)
        if perfil_codigo == "ALUNO":
            return {
                "sucesso": False,
                "mensagem": "Alunos não podem criar grupos institucionais.",
            }

        try:
            grupo = MensagemGrupo(
                escola_id=escola_id,
                nome=nome[:180],
                descricao=(descricao or "").strip()[:500] or None,
                tipo="manual",
                criado_por_id=criador_id,
                estado="ativo",
            )
            db.session.add(grupo)
            db.session.flush()

            ids = set(membros_ids or [])
            ids.add(criador_id)

            utilizadores = (
                db.session.execute(
                    db.select(Utilizador).where(
                        Utilizador.escola_id == escola_id,
                        Utilizador.id.in_(ids),
                        Utilizador.estado == "ativo",
                    )
                )
                .scalars()
                .all()
            )

            for utilizador in utilizadores:
                db.session.add(
                    MensagemGrupoMembro(
                        grupo_id=grupo.id,
                        utilizador_id=utilizador.id,
                        papel=(
                            "administrador"
                            if utilizador.id == criador_id
                            else "membro"
                        ),
                        pode_publicar=True,
                        estado="ativo",
                    )
                )

            if commit:
                db.session.commit()

            return {
                "sucesso": True,
                "mensagem": "Grupo criado com sucesso.",
                "grupo": grupo,
            }

        except SQLAlchemyError:
            db.session.rollback()
            return {"sucesso": False, "mensagem": "Não foi possível criar o grupo."}

    @staticmethod
    def sincronizar_grupos_turmas(*, escola_id, commit=True):
        """
        Garante um grupo automático por turma/ano letivo e sincroniza
        os alunos matriculados que possuem utilizador do Portal.
        """
        turmas = (
            db.session.execute(
                db.select(Turma).where(
                    Turma.escola_id == escola_id,
                    Turma.estado == "ativo",
                )
                .order_by(Turma.id.asc())
            )
            .scalars()
            .all()
        )

        criados = 0
        membros_adicionados = 0
        membros_desativados = 0

        try:
            for turma in turmas:
                ano_letivo_id = getattr(turma, "ano_letivo_id", None)

                consulta = db.select(MensagemGrupo).where(
                    MensagemGrupo.escola_id == escola_id,
                    MensagemGrupo.tipo == "turma",
                    MensagemGrupo.turma_id == turma.id,
                    MensagemGrupo.estado == "ativo",
                )

                if ano_letivo_id is not None:
                    consulta = consulta.where(
                        MensagemGrupo.ano_letivo_id == ano_letivo_id
                    )

                grupo = db.session.execute(consulta).scalars().first()

                if grupo is None:
                    nome_turma = getattr(turma, "nome", None) or f"Turma {turma.id}"
                    grupo = MensagemGrupo(
                        escola_id=escola_id,
                        nome=nome_turma,
                        descricao="Comunidade oficial da turma.",
                        tipo="turma",
                        turma_id=turma.id,
                        ano_letivo_id=ano_letivo_id,
                        estado="ativo",
                    )
                    db.session.add(grupo)
                    db.session.flush()
                    criados += 1

                matriculas_query = db.select(Matricula).where(
                    Matricula.escola_id == escola_id,
                    Matricula.turma_id == turma.id,
                )

                if ano_letivo_id is not None:
                    matriculas_query = matriculas_query.where(
                        Matricula.ano_letivo_id == ano_letivo_id
                    )

                matriculas = db.session.execute(matriculas_query).scalars().all()
                utilizadores_esperados = set()

                for matricula in matriculas:
                    estado = str(getattr(matricula, "estado", "")).lower()
                    if estado and estado not in {"ativa", "ativo", "matriculado"}:
                        continue

                    aluno = db.session.get(Aluno, matricula.aluno_id)
                    utilizador_id = getattr(aluno, "utilizador_id", None) if aluno else None
                    if utilizador_id:
                        utilizador = db.session.get(Utilizador, utilizador_id)
                        if (
                            utilizador is not None
                            and utilizador.escola_id == escola_id
                            and getattr(utilizador, "estado", None) == "ativo"
                        ):
                            utilizadores_esperados.add(utilizador_id)

                existentes = {
                    membro.utilizador_id: membro
                    for membro in db.session.execute(
                        db.select(MensagemGrupoMembro).where(
                            MensagemGrupoMembro.grupo_id == grupo.id
                        )
                    ).scalars().all()
                }

                for utilizador_id in utilizadores_esperados:
                    membro = existentes.get(utilizador_id)
                    if membro is None:
                        db.session.add(
                            MensagemGrupoMembro(
                                grupo_id=grupo.id,
                                utilizador_id=utilizador_id,
                                papel="aluno",
                                pode_publicar=True,
                                estado="ativo",
                            )
                        )
                        membros_adicionados += 1
                    elif membro.estado != "ativo":
                        membro.estado = "ativo"
                        membro.saiu_em = None
                        membros_adicionados += 1

                for utilizador_id, membro in existentes.items():
                    if membro.papel == "aluno" and utilizador_id not in utilizadores_esperados:
                        if membro.estado == "ativo":
                            membro.estado = "inativo"
                            membro.saiu_em = datetime.now(timezone.utc)
                            membros_desativados += 1

            if commit:
                db.session.commit()

            return {
                "sucesso": True,
                "grupos_criados": criados,
                "membros_adicionados": membros_adicionados,
                "membros_desativados": membros_desativados,
            }

        except SQLAlchemyError:
            db.session.rollback()
            return {
                "sucesso": False,
                "mensagem": "Falha ao sincronizar grupos de turma.",
            }

    @staticmethod
    def mensagens_do_grupo(*, escola_id, grupo_id, utilizador_id, marcar_lida=True, commit=True):
        grupo = MensagemGrupoService.obter_grupo(
            escola_id=escola_id,
            grupo_id=grupo_id,
            utilizador_id=utilizador_id,
        )
        if grupo is None:
            return None

        mensagens = (
            db.session.execute(
                db.select(MensagemGrupoItem).where(
                    MensagemGrupoItem.grupo_id == grupo_id,
                    MensagemGrupoItem.removida_em.is_(None),
                )
                .order_by(MensagemGrupoItem.id.asc())
            )
            .scalars()
            .all()
        )

        if marcar_lida and mensagens:
            ultima_id = mensagens[-1].id
            leitura = (
                db.session.execute(
                    db.select(MensagemGrupoLeitura).where(
                        MensagemGrupoLeitura.grupo_id == grupo_id,
                        MensagemGrupoLeitura.utilizador_id == utilizador_id,
                    )
                )
                .scalar_one_or_none()
            )
            if leitura is None:
                leitura = MensagemGrupoLeitura(
                    grupo_id=grupo_id,
                    utilizador_id=utilizador_id,
                    ultima_mensagem_id=ultima_id,
                    lido_em=datetime.now(timezone.utc),
                )
                db.session.add(leitura)
            else:
                leitura.ultima_mensagem_id = ultima_id
                leitura.lido_em = datetime.now(timezone.utc)

            db.session.flush()
            if commit:
                db.session.commit()

        return {"grupo": grupo, "mensagens": mensagens}

    @staticmethod
    def enviar(*, escola_id, grupo_id, utilizador_id, conteudo, mensagem_pai_id=None, commit=True):
        conteudo = (conteudo or "").strip()
        if not conteudo:
            return {"sucesso": False, "mensagem": "Escreva uma mensagem."}

        membro = MensagemGrupoService._grupo_membro(
            escola_id=escola_id,
            grupo_id=grupo_id,
            utilizador_id=utilizador_id,
        )
        if membro is None or not membro.pode_publicar:
            return {"sucesso": False, "mensagem": "Sem permissão para publicar neste grupo."}

        pai = None
        if mensagem_pai_id:
            pai = (
                db.session.execute(
                    db.select(MensagemGrupoItem).where(
                        MensagemGrupoItem.id == mensagem_pai_id,
                        MensagemGrupoItem.grupo_id == grupo_id,
                    )
                )
                .scalar_one_or_none()
            )
            if pai is None:
                return {"sucesso": False, "mensagem": "Mensagem original inválida."}

        try:
            mensagem = MensagemGrupoItem(
                grupo_id=grupo_id,
                remetente_id=utilizador_id,
                mensagem_pai_id=pai.id if pai else None,
                conteudo=conteudo,
            )
            db.session.add(mensagem)
            db.session.flush()
            if commit:
                db.session.commit()
            return {"sucesso": True, "mensagem": "Mensagem enviada.", "objeto": mensagem}
        except SQLAlchemyError:
            db.session.rollback()
            return {"sucesso": False, "mensagem": "Não foi possível enviar a mensagem."}

    @staticmethod
    def reagir(*, escola_id, grupo_id, utilizador_id, mensagem_id, emoji, commit=True):
        if emoji not in MensagemGrupoService.EMOJIS:
            return {"sucesso": False, "mensagem": "Reação inválida."}

        if MensagemGrupoService._grupo_membro(
            escola_id=escola_id,
            grupo_id=grupo_id,
            utilizador_id=utilizador_id,
        ) is None:
            return {"sucesso": False, "mensagem": "Grupo não encontrado."}

        mensagem = (
            db.session.execute(
                db.select(MensagemGrupoItem).where(
                    MensagemGrupoItem.id == mensagem_id,
                    MensagemGrupoItem.grupo_id == grupo_id,
                )
            )
            .scalar_one_or_none()
        )
        if mensagem is None:
            return {"sucesso": False, "mensagem": "Mensagem não encontrada."}

        existente = (
            db.session.execute(
                db.select(MensagemGrupoReacao).where(
                    MensagemGrupoReacao.mensagem_grupo_id == mensagem_id,
                    MensagemGrupoReacao.utilizador_id == utilizador_id,
                    MensagemGrupoReacao.emoji == emoji,
                )
            )
            .scalar_one_or_none()
        )

        try:
            if existente:
                db.session.delete(existente)
            else:
                db.session.add(
                    MensagemGrupoReacao(
                        mensagem_grupo_id=mensagem_id,
                        utilizador_id=utilizador_id,
                        emoji=emoji,
                    )
                )
            if commit:
                db.session.commit()
            return {"sucesso": True, "mensagem": "Reação atualizada."}
        except SQLAlchemyError:
            db.session.rollback()
            return {"sucesso": False, "mensagem": "Não foi possível atualizar a reação."}

    @staticmethod
    def adicionar_anexo(*, mensagem, dados, commit=True):
        try:
            anexo = MensagemGrupoAnexo(
                mensagem_grupo_id=mensagem.id,
                nome_original=dados["nome_original"],
                nome_guardado=dados["nome_guardado"],
                caminho=dados["caminho"],
                mime_type=dados.get("mime_type"),
                tamanho_bytes=int(dados.get("tamanho_bytes") or 0),
                tipo=dados.get("tipo") or "arquivo",
            )
            db.session.add(anexo)
            if commit:
                db.session.commit()
            return {"sucesso": True, "objeto": anexo}
        except SQLAlchemyError:
            db.session.rollback()
            return {"sucesso": False, "mensagem": "Não foi possível registar o anexo."}

    @staticmethod
    def serializar(*, escola_id, grupo_id, utilizador_id):
        dados = MensagemGrupoService.mensagens_do_grupo(
            escola_id=escola_id,
            grupo_id=grupo_id,
            utilizador_id=utilizador_id,
            marcar_lida=True,
            commit=True,
        )
        if dados is None:
            return None

        mensagens = []
        for item in dados["mensagens"]:
            mensagens.append({
                "id": item.id,
                "conteudo": item.conteudo,
                "minha": item.remetente_id == utilizador_id,
                "remetente_id": item.remetente_id,
                "remetente_nome": MensagemGrupoService._nome_utilizador(item.remetente),
                "criada_em": item.criada_em.isoformat() if item.criada_em else None,
                "criada_em_rotulo": item.criada_em.strftime("%d/%m/%Y %H:%M") if item.criada_em else "",
                "resposta_a": (
                    {"id": item.mensagem_pai.id, "conteudo": item.mensagem_pai.conteudo}
                    if item.mensagem_pai else None
                ),
                "reacoes": [
                    {"emoji": r.emoji, "utilizador_id": r.utilizador_id}
                    for r in item.reacoes
                ],
                "anexos": [
                    {
                        "id": a.id,
                        "nome": a.nome_original,
                        "tipo": a.tipo,
                        "mime_type": a.mime_type,
                        "tamanho_bytes": a.tamanho_bytes,
                    }
                    for a in item.anexos
                ],
            })

        return {
            "grupo": {
                "id": dados["grupo"].id,
                "nome": dados["grupo"].nome,
                "tipo": dados["grupo"].tipo,
            },
            "mensagens": mensagens,
        }

    @staticmethod
    def pode_gerir(
        *,
        escola_id,
        grupo_id,
        utilizador_id,
    ):
        grupo = (
            db.session.execute(
                db.select(MensagemGrupo).where(
                    MensagemGrupo.id == grupo_id,
                    MensagemGrupo.escola_id == escola_id,
                    MensagemGrupo.estado == "ativo",
                )
            )
            .scalar_one_or_none()
        )

        if grupo is None:
            return False

        return (
            grupo.criado_por_id
            == utilizador_id
        )

    @staticmethod
    def membros_ativos(
        *,
        escola_id,
        grupo_id,
    ):
        grupo = (
            db.session.execute(
                db.select(MensagemGrupo).where(
                    MensagemGrupo.id == grupo_id,
                    MensagemGrupo.escola_id == escola_id,
                    MensagemGrupo.estado == "ativo",
                )
            )
            .scalar_one_or_none()
        )

        if grupo is None:
            return []

        return (
            db.session.execute(
                db.select(MensagemGrupoMembro)
                .where(
                    MensagemGrupoMembro.grupo_id == grupo_id,
                    MensagemGrupoMembro.estado == "ativo",
                )
                .order_by(
                    MensagemGrupoMembro.papel.asc(),
                    MensagemGrupoMembro.entrou_em.asc(),
                    MensagemGrupoMembro.id.asc(),
                )
            )
            .scalars()
            .all()
        )

    @staticmethod
    def candidatos_membros(
        *,
        escola_id,
        grupo_id,
    ):
        membros_ids = {
            item.utilizador_id
            for item
            in MensagemGrupoService.membros_ativos(
                escola_id=escola_id,
                grupo_id=grupo_id,
            )
        }

        consulta = (
            db.select(Utilizador)
            .where(
                Utilizador.escola_id == escola_id,
                Utilizador.estado == "ativo",
            )
            .order_by(
                Utilizador.nome.asc(),
                Utilizador.apelido.asc(),
                Utilizador.username.asc(),
            )
        )

        utilizadores = (
            db.session.execute(
                consulta
            )
            .scalars()
            .all()
        )

        return [
            utilizador
            for utilizador in utilizadores
            if utilizador.id not in membros_ids
        ]

    @staticmethod
    def atualizar_comunidade(
        *,
        escola_id,
        grupo_id,
        utilizador_id,
        nome,
        descricao,
        imagem_dados=None,
        commit=True,
    ):
        grupo = (
            db.session.execute(
                db.select(MensagemGrupo).where(
                    MensagemGrupo.id == grupo_id,
                    MensagemGrupo.escola_id == escola_id,
                    MensagemGrupo.estado == "ativo",
                )
            )
            .scalar_one_or_none()
        )

        if grupo is None:
            return {
                "sucesso": False,
                "mensagem": "Comunidade não encontrada.",
            }

        if grupo.criado_por_id != utilizador_id:
            return {
                "sucesso": False,
                "mensagem": "Apenas o criador pode editar esta comunidade.",
            }

        nome = (nome or "").strip()
        descricao = (descricao or "").strip()

        if not nome:
            return {
                "sucesso": False,
                "mensagem": "Informe o nome da comunidade.",
            }

        try:
            grupo.nome = nome[:180]
            grupo.descricao = descricao[:500] or None

            if imagem_dados:
                grupo.imagem_nome_original = (
                    imagem_dados.get("nome_original")
                )
                grupo.imagem_nome_guardado = (
                    imagem_dados.get("nome_guardado")
                )
                grupo.imagem_caminho = (
                    imagem_dados.get("caminho")
                )
                grupo.imagem_mime_type = (
                    imagem_dados.get("mime_type")
                )

            db.session.flush()

            if commit:
                db.session.commit()

            return {
                "sucesso": True,
                "mensagem": "Comunidade atualizada com sucesso.",
                "grupo": grupo,
            }

        except SQLAlchemyError:
            db.session.rollback()

            return {
                "sucesso": False,
                "mensagem": "Não foi possível atualizar a comunidade.",
            }

    @staticmethod
    def adicionar_membro(
        *,
        escola_id,
        grupo_id,
        administrador_id,
        utilizador_id,
        commit=True,
    ):
        grupo = (
            db.session.execute(
                db.select(MensagemGrupo).where(
                    MensagemGrupo.id == grupo_id,
                    MensagemGrupo.escola_id == escola_id,
                    MensagemGrupo.estado == "ativo",
                )
            )
            .scalar_one_or_none()
        )

        if grupo is None:
            return {
                "sucesso": False,
                "mensagem": "Comunidade não encontrada.",
            }

        if grupo.criado_por_id != administrador_id:
            return {
                "sucesso": False,
                "mensagem": "Apenas o criador pode gerir os membros.",
            }

        utilizador = (
            db.session.execute(
                db.select(Utilizador).where(
                    Utilizador.id == utilizador_id,
                    Utilizador.escola_id == escola_id,
                    Utilizador.estado == "ativo",
                )
            )
            .scalar_one_or_none()
        )

        if utilizador is None:
            return {
                "sucesso": False,
                "mensagem": "Utilizador inválido.",
            }

        membro = (
            db.session.execute(
                db.select(MensagemGrupoMembro).where(
                    MensagemGrupoMembro.grupo_id == grupo_id,
                    MensagemGrupoMembro.utilizador_id == utilizador_id,
                )
            )
            .scalar_one_or_none()
        )

        try:
            if membro is None:
                membro = MensagemGrupoMembro(
                    grupo_id=grupo_id,
                    utilizador_id=utilizador_id,
                    papel="membro",
                    pode_publicar=True,
                    estado="ativo",
                )
                db.session.add(membro)
            else:
                membro.estado = "ativo"
                membro.saiu_em = None
                if membro.papel != "administrador":
                    membro.papel = "membro"
                membro.pode_publicar = True

            db.session.flush()

            if commit:
                db.session.commit()

            return {
                "sucesso": True,
                "mensagem": "Membro adicionado à comunidade.",
            }

        except SQLAlchemyError:
            db.session.rollback()

            return {
                "sucesso": False,
                "mensagem": "Não foi possível adicionar o membro.",
            }

    @staticmethod
    def remover_membro(
        *,
        escola_id,
        grupo_id,
        administrador_id,
        membro_id,
        commit=True,
    ):
        grupo = (
            db.session.execute(
                db.select(MensagemGrupo).where(
                    MensagemGrupo.id == grupo_id,
                    MensagemGrupo.escola_id == escola_id,
                    MensagemGrupo.estado == "ativo",
                )
            )
            .scalar_one_or_none()
        )

        if grupo is None:
            return {
                "sucesso": False,
                "mensagem": "Comunidade não encontrada.",
            }

        if grupo.criado_por_id != administrador_id:
            return {
                "sucesso": False,
                "mensagem": "Apenas o criador pode gerir os membros.",
            }

        membro = (
            db.session.execute(
                db.select(MensagemGrupoMembro).where(
                    MensagemGrupoMembro.id == membro_id,
                    MensagemGrupoMembro.grupo_id == grupo_id,
                    MensagemGrupoMembro.estado == "ativo",
                )
            )
            .scalar_one_or_none()
        )

        if membro is None:
            return {
                "sucesso": False,
                "mensagem": "Membro não encontrado.",
            }

        if membro.utilizador_id == grupo.criado_por_id:
            return {
                "sucesso": False,
                "mensagem": "O criador não pode ser removido da comunidade.",
            }

        try:
            from datetime import datetime, timezone

            membro.estado = "inativo"
            membro.saiu_em = datetime.now(timezone.utc)

            db.session.flush()

            if commit:
                db.session.commit()

            return {
                "sucesso": True,
                "mensagem": "Membro removido da comunidade.",
            }

        except SQLAlchemyError:
            db.session.rollback()

            return {
                "sucesso": False,
                "mensagem": "Não foi possível remover o membro.",
            }
