from datetime import datetime, timezone

from sqlalchemy import and_, or_
from sqlalchemy.exc import SQLAlchemyError

from app.extensions import db
from app.models import (
    Aluno,
    Mensagem,
    MensagemAnexo,
    MensagemReacao,
    Utilizador,
)


class MensagemService:
    """
    Motor de mensagens internas.

    Regras principais:
    - isolamento obrigatório por escola_id;
    - destinatário e remetente devem pertencer à mesma escola;
    - aluno não pode enviar mensagem a outro aluno;
    - conversa só pode ser lida por um dos seus participantes;
    - arquivamento é individual;
    - respostas permanecem na mesma conversa.
    """

    @staticmethod
    def _nome_utilizador(utilizador):
        if utilizador is None:
            return "Utilizador"

        nome = (
            getattr(utilizador, "nome", None)
            or getattr(utilizador, "username", None)
            or "Utilizador"
        )

        apelido = getattr(
            utilizador,
            "apelido",
            None,
        )

        return (
            f"{nome} {apelido}".strip()
            if apelido
            else str(nome).strip()
        )

    @staticmethod
    def _perfil_codigo(utilizador):
        perfil = getattr(
            utilizador,
            "perfil",
            None,
        )

        if perfil is None:
            return None

        return getattr(
            perfil,
            "codigo",
            None,
        )

    @staticmethod
    def _e_aluno(utilizador):
        return (
            MensagemService
            ._perfil_codigo(
                utilizador
            )
            == "ALUNO"
        )

    @staticmethod
    def _validar_participantes(
        *,
        escola_id,
        remetente,
        destinatario,
    ):
        if remetente is None:
            return {
                "sucesso": False,
                "mensagem": (
                    "Remetente inválido."
                ),
            }

        if destinatario is None:
            return {
                "sucesso": False,
                "mensagem": (
                    "Destinatário inválido."
                ),
            }

        if (
            getattr(
                remetente,
                "escola_id",
                None,
            )
            != escola_id
            or getattr(
                destinatario,
                "escola_id",
                None,
            )
            != escola_id
        ):
            return {
                "sucesso": False,
                "mensagem": (
                    "Os participantes devem pertencer "
                    "à mesma escola."
                ),
            }

        if remetente.id == destinatario.id:
            return {
                "sucesso": False,
                "mensagem": (
                    "Não é possível enviar uma mensagem "
                    "para o próprio utilizador."
                ),
            }

        if (
            MensagemService
            ._e_aluno(
                remetente
            )
            and MensagemService
            ._e_aluno(
                destinatario
            )
        ):
            return {
                "sucesso": False,
                "mensagem": (
                    "O Portal do Aluno não permite "
                    "mensagens entre alunos."
                ),
            }

        return {
            "sucesso": True,
        }

    @staticmethod
    def destinatarios_institucionais(
        *,
        escola_id,
        excluir_utilizador_id=None,
    ):
        """
        Destinatários disponíveis para o Portal do Aluno.

        Retorna apenas utilizadores institucionais ativos da
        mesma escola e permite excluir explicitamente o remetente.
        """

        consulta = (
            db.select(
                Utilizador
            )
            .where(
                Utilizador.escola_id
                == escola_id,
                Utilizador.estado
                == "ativo",
            )
        )

        if excluir_utilizador_id is not None:
            consulta = consulta.where(
                Utilizador.id
                != excluir_utilizador_id
            )

        utilizadores = (
            db.session.execute(
                consulta.order_by(
                    Utilizador.nome.asc(),
                    Utilizador.apelido.asc(),
                    Utilizador.username.asc(),
                )
            )
            .scalars()
            .all()
        )

        return [
            utilizador
            for utilizador
            in utilizadores
            if not MensagemService
            ._e_aluno(
                utilizador
            )
        ]

    @staticmethod
    def destinatarios_administrativos(
        *,
        escola_id,
        excluir_utilizador_id=None,
    ):
        """
        Lista os destinatários disponíveis na área administrativa.

        Regras:
        - somente utilizadores da mesma escola;
        - somente utilizadores ativos;
        - nunca inclui o próprio remetente;
        - ordenação estável por nome/apelido/username.

        A exclusão é feita no próprio SQL para que o utilizador
        autenticado nem sequer seja carregado para o template.
        """

        consulta = (
            db.select(
                Utilizador
            )
            .where(
                Utilizador.escola_id
                == escola_id,
                Utilizador.estado
                == "ativo",
            )
        )

        if excluir_utilizador_id is not None:
            consulta = consulta.where(
                Utilizador.id
                != excluir_utilizador_id
            )

        consulta = consulta.order_by(
            Utilizador.nome.asc(),
            Utilizador.apelido.asc(),
            Utilizador.username.asc(),
        )

        return (
            db.session.execute(
                consulta
            )
            .scalars()
            .all()
        )

    @staticmethod
    def criar(
        *,
        escola_id,
        remetente_id,
        destinatario_id,
        assunto,
        conteudo,
        commit=True,
    ):
        assunto = (
            assunto or ""
        ).strip()

        conteudo = (
            conteudo or ""
        ).strip()

        if not assunto:
            return {
                "sucesso": False,
                "mensagem": (
                    "Informe o assunto da mensagem."
                ),
            }

        if len(assunto) > 180:
            return {
                "sucesso": False,
                "mensagem": (
                    "O assunto não pode ultrapassar "
                    "180 caracteres."
                ),
            }

        if not conteudo:
            return {
                "sucesso": False,
                "mensagem": (
                    "Escreva a mensagem."
                ),
            }

        remetente = db.session.get(
            Utilizador,
            remetente_id,
        )

        destinatario = db.session.get(
            Utilizador,
            destinatario_id,
        )

        validacao = (
            MensagemService
            ._validar_participantes(
                escola_id=escola_id,
                remetente=remetente,
                destinatario=destinatario,
            )
        )

        if not validacao[
            "sucesso"
        ]:
            return validacao

        try:
            mensagem = Mensagem(
                escola_id=escola_id,
                remetente_id=remetente.id,
                destinatario_id=(
                    destinatario.id
                ),
                assunto=assunto,
                conteudo=conteudo,
            )

            db.session.add(
                mensagem
            )

            db.session.flush()

            mensagem.conversa_id = (
                mensagem.id
            )

            db.session.flush()

            if commit:
                db.session.commit()

            return {
                "sucesso": True,
                "mensagem": (
                    "Mensagem enviada com sucesso."
                ),
                "objeto": mensagem,
                "conversa_id": (
                    mensagem.conversa_id
                ),
            }

        except SQLAlchemyError:
            db.session.rollback()

            return {
                "sucesso": False,
                "mensagem": (
                    "Não foi possível enviar a mensagem."
                ),
            }

    @staticmethod
    def _mensagens_da_conversa(
        *,
        escola_id,
        conversa_id,
    ):
        return (
            db.session.execute(
                db.select(
                    Mensagem
                )
                .where(
                    Mensagem.escola_id
                    == escola_id,
                    Mensagem.conversa_id
                    == conversa_id,
                )
                .order_by(
                    Mensagem.criada_em.asc(),
                    Mensagem.id.asc(),
                )
            )
            .scalars()
            .all()
        )

    @staticmethod
    def conversa(
        *,
        escola_id,
        utilizador_id,
        conversa_id,
        marcar_lida=True,
        commit=True,
    ):
        mensagens = (
            MensagemService
            ._mensagens_da_conversa(
                escola_id=escola_id,
                conversa_id=conversa_id,
            )
        )

        if not mensagens:
            return None

        participante = any(
            (
                item.remetente_id
                == utilizador_id
                or item.destinatario_id
                == utilizador_id
            )
            for item in mensagens
        )

        if not participante:
            return None

        visiveis = [
            item
            for item in mensagens
            if not (
                (
                    item.remetente_id
                    == utilizador_id
                    and item.arquivada_remetente
                )
                or (
                    item.destinatario_id
                    == utilizador_id
                    and item.arquivada_destinatario
                )
            )
        ]

        if (
            marcar_lida
            and visiveis
        ):
            alterou = False
            agora = datetime.now(
                timezone.utc
            )

            for item in visiveis:
                if (
                    item.destinatario_id
                    == utilizador_id
                    and item.lida_em is None
                ):
                    item.lida_em = agora
                    alterou = True

            if alterou:
                db.session.flush()

                if commit:
                    db.session.commit()

        primeira = mensagens[0]

        outro_id = (
            primeira.destinatario_id
            if primeira.remetente_id
            == utilizador_id
            else primeira.remetente_id
        )

        outro = db.session.get(
            Utilizador,
            outro_id,
        )

        return {
            "conversa_id": conversa_id,
            "assunto": primeira.assunto,
            "mensagens": visiveis,
            "outro": outro,
            "outro_nome": (
                MensagemService
                ._nome_utilizador(
                    outro
                )
            ),
        }

    @staticmethod
    def responder(
        *,
        escola_id,
        utilizador_id,
        conversa_id,
        conteudo,
        commit=True,
    ):
        conteudo = (
            conteudo or ""
        ).strip()

        if not conteudo:
            return {
                "sucesso": False,
                "mensagem": (
                    "Escreva uma resposta."
                ),
            }

        conversa = (
            MensagemService
            .conversa(
                escola_id=escola_id,
                utilizador_id=utilizador_id,
                conversa_id=conversa_id,
                marcar_lida=False,
                commit=False,
            )
        )

        if conversa is None:
            return {
                "sucesso": False,
                "mensagem": (
                    "Conversa não encontrada."
                ),
            }

        mensagens = conversa[
            "mensagens"
        ]

        if not mensagens:
            return {
                "sucesso": False,
                "mensagem": (
                    "Conversa arquivada ou indisponível."
                ),
            }

        ultima = mensagens[-1]

        remetente = db.session.get(
            Utilizador,
            utilizador_id,
        )

        if (
            ultima.remetente_id
            == utilizador_id
        ):
            destinatario_id = (
                ultima.destinatario_id
            )
        else:
            destinatario_id = (
                ultima.remetente_id
            )

        destinatario = db.session.get(
            Utilizador,
            destinatario_id,
        )

        validacao = (
            MensagemService
            ._validar_participantes(
                escola_id=escola_id,
                remetente=remetente,
                destinatario=destinatario,
            )
        )

        if not validacao[
            "sucesso"
        ]:
            return validacao

        try:
            resposta = Mensagem(
                escola_id=escola_id,
                conversa_id=conversa_id,
                mensagem_pai_id=ultima.id,
                remetente_id=utilizador_id,
                destinatario_id=(
                    destinatario_id
                ),
                assunto=(
                    conversa[
                        "assunto"
                    ]
                ),
                conteudo=conteudo,
            )

            db.session.add(
                resposta
            )

            db.session.flush()

            if commit:
                db.session.commit()

            return {
                "sucesso": True,
                "mensagem": (
                    "Resposta enviada com sucesso."
                ),
                "objeto": resposta,
            }

        except SQLAlchemyError:
            db.session.rollback()

            return {
                "sucesso": False,
                "mensagem": (
                    "Não foi possível enviar a resposta."
                ),
            }

    @staticmethod
    def contar_nao_lidas(
        *,
        escola_id,
        utilizador_id,
    ):
        total = (
            db.session.execute(
                db.select(
                    db.func.count(
                        Mensagem.id
                    )
                ).where(
                    Mensagem.escola_id
                    == escola_id,
                    Mensagem.destinatario_id
                    == utilizador_id,
                    Mensagem.lida_em.is_(None),
                    Mensagem.arquivada_destinatario
                    .is_(False),
                )
            )
            .scalar_one()
            or 0
        )

        return int(total)

    @staticmethod
    def _resumo_conversas(
        *,
        escola_id,
        utilizador_id,
        caixa,
    ):
        mensagens = (
            db.session.execute(
                db.select(
                    Mensagem
                )
                .where(
                    Mensagem.escola_id
                    == escola_id,
                    or_(
                        Mensagem.remetente_id
                        == utilizador_id,
                        Mensagem.destinatario_id
                        == utilizador_id,
                    ),
                )
                .order_by(
                    Mensagem.criada_em.desc(),
                    Mensagem.id.desc(),
                )
            )
            .scalars()
            .all()
        )

        conversas = {}

        for item in mensagens:
            conversa_id = (
                item.conversa_id
                or item.id
            )

            if caixa == "entrada":
                visivel = (
                    item.destinatario_id
                    == utilizador_id
                    and not item
                    .arquivada_destinatario
                )
            elif caixa == "enviadas":
                visivel = (
                    item.remetente_id
                    == utilizador_id
                    and not item
                    .arquivada_remetente
                )
            else:
                visivel = (
                    (
                        item.remetente_id
                        == utilizador_id
                        and not item
                        .arquivada_remetente
                    )
                    or (
                        item.destinatario_id
                        == utilizador_id
                        and not item
                        .arquivada_destinatario
                    )
                )

            if not visivel:
                continue

            if conversa_id not in conversas:
                outro_id = (
                    item.destinatario_id
                    if item.remetente_id
                    == utilizador_id
                    else item.remetente_id
                )

                outro = db.session.get(
                    Utilizador,
                    outro_id,
                )

                conversas[
                    conversa_id
                ] = {
                    "conversa_id": (
                        conversa_id
                    ),
                    "assunto": (
                        item.assunto
                    ),
                    "ultima": item,
                    "outro": outro,
                    "outro_nome": (
                        MensagemService
                        ._nome_utilizador(
                            outro
                        )
                    ),
                    "nao_lidas": 0,
                }

            if (
                item.destinatario_id
                == utilizador_id
                and item.lida_em is None
                and not item
                .arquivada_destinatario
            ):
                conversas[
                    conversa_id
                ][
                    "nao_lidas"
                ] += 1

        return list(
            conversas.values()
        )

    @staticmethod
    def caixa_entrada(
        *,
        escola_id,
        utilizador_id,
    ):
        return (
            MensagemService
            ._resumo_conversas(
                escola_id=escola_id,
                utilizador_id=utilizador_id,
                caixa="entrada",
            )
        )

    @staticmethod
    def enviadas(
        *,
        escola_id,
        utilizador_id,
    ):
        return (
            MensagemService
            ._resumo_conversas(
                escola_id=escola_id,
                utilizador_id=utilizador_id,
                caixa="enviadas",
            )
        )

    @staticmethod
    def arquivar_conversa(
        *,
        escola_id,
        utilizador_id,
        conversa_id,
        commit=True,
    ):
        mensagens = (
            MensagemService
            ._mensagens_da_conversa(
                escola_id=escola_id,
                conversa_id=conversa_id,
            )
        )

        if not mensagens:
            return {
                "sucesso": False,
                "mensagem": (
                    "Conversa não encontrada."
                ),
            }

        participante = any(
            (
                item.remetente_id
                == utilizador_id
                or item.destinatario_id
                == utilizador_id
            )
            for item in mensagens
        )

        if not participante:
            return {
                "sucesso": False,
                "mensagem": (
                    "Conversa não encontrada."
                ),
            }

        try:
            for item in mensagens:
                if (
                    item.remetente_id
                    == utilizador_id
                ):
                    item.arquivada_remetente = (
                        True
                    )

                if (
                    item.destinatario_id
                    == utilizador_id
                ):
                    item.arquivada_destinatario = (
                        True
                    )

            db.session.flush()

            if commit:
                db.session.commit()

            return {
                "sucesso": True,
                "mensagem": (
                    "Conversa arquivada."
                ),
            }

        except SQLAlchemyError:
            db.session.rollback()

            return {
                "sucesso": False,
                "mensagem": (
                    "Não foi possível arquivar "
                    "a conversa."
                ),
            }

    @staticmethod
    def iniciais_utilizador(utilizador):
        nome = MensagemService._nome_utilizador(utilizador)
        partes = [parte for parte in nome.split() if parte]

        if not partes:
            return "U"

        if len(partes) == 1:
            return partes[0][:2].upper()

        return (
            partes[0][0]
            + partes[-1][0]
        ).upper()

    @staticmethod
    def listar_conversas(
        *,
        escola_id,
        utilizador_id,
        caixa="todas",
        pesquisa="",
    ):
        """
        Lista resumida para o Chat Profissional V33.

        A pesquisa é aplicada sobre assunto, nome do outro
        participante e conteúdo da última mensagem.
        """

        conversas = (
            MensagemService
            ._resumo_conversas(
                escola_id=escola_id,
                utilizador_id=utilizador_id,
                caixa=caixa,
            )
        )

        pesquisa = (
            pesquisa or ""
        ).strip().lower()

        resultado = []

        for item in conversas:
            item = dict(item)
            item["iniciais"] = (
                MensagemService
                .iniciais_utilizador(
                    item.get("outro")
                )
            )

            ultima = item.get("ultima")
            conteudo = (
                getattr(
                    ultima,
                    "conteudo",
                    "",
                )
                or ""
            )

            if pesquisa:
                universo = " ".join(
                    [
                        str(
                            item.get(
                                "assunto",
                                "",
                            )
                        ),
                        str(
                            item.get(
                                "outro_nome",
                                "",
                            )
                        ),
                        conteudo,
                    ]
                ).lower()

                if pesquisa not in universo:
                    continue

            resultado.append(item)

        return resultado

    @staticmethod
    def conversa_serializada(
        *,
        escola_id,
        utilizador_id,
        conversa_id,
        marcar_lida=True,
        commit=True,
    ):
        conversa = (
            MensagemService
            .conversa(
                escola_id=escola_id,
                utilizador_id=utilizador_id,
                conversa_id=conversa_id,
                marcar_lida=marcar_lida,
                commit=commit,
            )
        )

        if conversa is None:
            return None

        mensagens = []

        for item in conversa["mensagens"]:
            mensagens.append(
                {
                    "id": item.id,
                    "conteudo": item.conteudo,
                    "minha": (
                        item.remetente_id
                        == utilizador_id
                    ),
                    "remetente_id": (
                        item.remetente_id
                    ),
                    "destinatario_id": (
                        item.destinatario_id
                    ),
                    "criada_em": (
                        item.criada_em.isoformat()
                        if item.criada_em
                        else None
                    ),
                    "criada_em_rotulo": (
                        item.criada_em.strftime(
                            "%d/%m/%Y %H:%M"
                        )
                        if item.criada_em
                        else ""
                    ),
                    "lida": bool(
                        item.lida_em
                    ),
                    "mensagem_pai_id": (
                        item.mensagem_pai_id
                    ),
                    "resposta_a": (
                        {
                            "id": item.mensagem_pai.id,
                            "conteudo": item.mensagem_pai.conteudo,
                        }
                        if getattr(
                            item,
                            "mensagem_pai",
                            None,
                        )
                        else None
                    ),
                    "reacoes": [
                        {
                            "emoji": reacao.emoji,
                            "utilizador_id": reacao.utilizador_id,
                        }
                        for reacao in getattr(
                            item,
                            "reacoes",
                            [],
                        )
                    ],
                    "anexos": [
                        {
                            "id": anexo.id,
                            "nome": anexo.nome_original,
                            "tipo": anexo.tipo,
                            "mime_type": anexo.mime_type,
                            "tamanho_bytes": anexo.tamanho_bytes,
                        }
                        for anexo in getattr(
                            item,
                            "anexos",
                            [],
                        )
                    ],
                }
            )

        return {
            "conversa_id": conversa["conversa_id"],
            "assunto": conversa["assunto"],
            "outro_nome": conversa["outro_nome"],
            "outro_iniciais": (
                MensagemService
                .iniciais_utilizador(
                    conversa.get("outro")
                )
            ),
            "mensagens": mensagens,
            "total_nao_lidas": (
                MensagemService
                .contar_nao_lidas(
                    escola_id=escola_id,
                    utilizador_id=utilizador_id,
                )
            ),
        }

    @staticmethod
    def reagir(
        *,
        escola_id,
        utilizador_id,
        mensagem_id,
        emoji,
        commit=True,
    ):
        permitidos = {
            "👍",
            "❤️",
            "😂",
            "😮",
            "😢",
            "👏",
        }

        if emoji not in permitidos:
            return {
                "sucesso": False,
                "mensagem": "Reação inválida.",
            }

        mensagem = (
            db.session.execute(
                db.select(Mensagem).where(
                    Mensagem.id == mensagem_id,
                    Mensagem.escola_id == escola_id,
                    or_(
                        Mensagem.remetente_id == utilizador_id,
                        Mensagem.destinatario_id == utilizador_id,
                    ),
                )
            )
            .scalar_one_or_none()
        )

        if mensagem is None:
            return {
                "sucesso": False,
                "mensagem": "Mensagem não encontrada.",
            }

        existente = (
            db.session.execute(
                db.select(MensagemReacao).where(
                    MensagemReacao.mensagem_id == mensagem_id,
                    MensagemReacao.utilizador_id == utilizador_id,
                    MensagemReacao.emoji == emoji,
                )
            )
            .scalar_one_or_none()
        )

        try:
            if existente is not None:
                db.session.delete(existente)
                acao = "removida"
            else:
                db.session.add(
                    MensagemReacao(
                        mensagem_id=mensagem_id,
                        utilizador_id=utilizador_id,
                        emoji=emoji,
                    )
                )
                acao = "adicionada"

            db.session.flush()

            if commit:
                db.session.commit()

            return {
                "sucesso": True,
                "mensagem": f"Reação {acao}.",
            }

        except SQLAlchemyError:
            db.session.rollback()

            return {
                "sucesso": False,
                "mensagem": "Não foi possível atualizar a reação.",
            }

    @staticmethod
    def adicionar_anexo(
        *,
        mensagem,
        nome_original,
        nome_guardado,
        caminho,
        mime_type,
        tamanho_bytes,
        tipo="arquivo",
        commit=True,
    ):
        try:
            anexo = MensagemAnexo(
                mensagem_id=mensagem.id,
                nome_original=nome_original,
                nome_guardado=nome_guardado,
                caminho=caminho,
                mime_type=mime_type,
                tamanho_bytes=int(tamanho_bytes or 0),
                tipo=tipo,
            )

            db.session.add(anexo)
            db.session.flush()

            if commit:
                db.session.commit()

            return {
                "sucesso": True,
                "objeto": anexo,
                "mensagem": "Anexo registado.",
            }

        except SQLAlchemyError:
            db.session.rollback()

            return {
                "sucesso": False,
                "mensagem": "Não foi possível registar o anexo.",
            }

    @staticmethod
    def responder_especifica(
        *,
        escola_id,
        utilizador_id,
        conversa_id,
        mensagem_pai_id,
        conteudo,
        commit=True,
    ):
        conteudo = (conteudo or "").strip()

        if not conteudo:
            return {
                "sucesso": False,
                "mensagem": "Escreva uma resposta.",
            }

        pai = (
            db.session.execute(
                db.select(Mensagem).where(
                    Mensagem.id == mensagem_pai_id,
                    Mensagem.escola_id == escola_id,
                    Mensagem.conversa_id == conversa_id,
                    or_(
                        Mensagem.remetente_id == utilizador_id,
                        Mensagem.destinatario_id == utilizador_id,
                    ),
                )
            )
            .scalar_one_or_none()
        )

        if pai is None:
            return {
                "sucesso": False,
                "mensagem": "Mensagem original não encontrada.",
            }

        if pai.remetente_id == utilizador_id:
            destinatario_id = pai.destinatario_id
        else:
            destinatario_id = pai.remetente_id

        remetente = db.session.get(
            Utilizador,
            utilizador_id,
        )

        destinatario = db.session.get(
            Utilizador,
            destinatario_id,
        )

        validacao = MensagemService._validar_participantes(
            escola_id=escola_id,
            remetente=remetente,
            destinatario=destinatario,
        )

        if not validacao["sucesso"]:
            return validacao

        try:
            resposta = Mensagem(
                escola_id=escola_id,
                conversa_id=conversa_id,
                mensagem_pai_id=pai.id,
                remetente_id=utilizador_id,
                destinatario_id=destinatario_id,
                assunto=pai.assunto,
                conteudo=conteudo,
            )

            db.session.add(resposta)
            db.session.flush()

            if commit:
                db.session.commit()

            return {
                "sucesso": True,
                "mensagem": "Resposta enviada.",
                "objeto": resposta,
            }

        except SQLAlchemyError:
            db.session.rollback()

            return {
                "sucesso": False,
                "mensagem": "Não foi possível enviar a resposta.",
            }

