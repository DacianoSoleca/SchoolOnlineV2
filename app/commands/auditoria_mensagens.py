from collections import defaultdict

import click
from flask.cli import with_appcontext

from app.extensions import db
from app.models import (
    Mensagem,
    Utilizador,
)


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


def _auditar_escola(
    *,
    escola_id,
):
    mensagens = (
        db.session.execute(
            db.select(
                Mensagem
            )
            .where(
                Mensagem.escola_id
                == escola_id
            )
            .order_by(
                Mensagem.id.asc()
            )
        )
        .scalars()
        .all()
    )

    problemas = []
    avisos = []

    por_conversa = defaultdict(
        list
    )

    utilizadores_cache = {}

    def utilizador(
        utilizador_id,
    ):
        if (
            utilizador_id
            not in utilizadores_cache
        ):
            utilizadores_cache[
                utilizador_id
            ] = db.session.get(
                Utilizador,
                utilizador_id,
            )

        return utilizadores_cache[
            utilizador_id
        ]

    for mensagem in mensagens:

        conversa_id = (
            mensagem.conversa_id
            or mensagem.id
        )

        por_conversa[
            conversa_id
        ].append(
            mensagem
        )

        remetente = utilizador(
            mensagem.remetente_id
        )

        destinatario = utilizador(
            mensagem.destinatario_id
        )

        # ====================================================
        # PARTICIPANTES EXISTENTES
        # ====================================================

        if remetente is None:
            problemas.append(
                {
                    "nivel": "CRITICO",
                    "codigo": "REMETENTE_INEXISTENTE",
                    "mensagem_id": mensagem.id,
                    "detalhe": (
                        f"remetente_id="
                        f"{mensagem.remetente_id}"
                    ),
                }
            )

        if destinatario is None:
            problemas.append(
                {
                    "nivel": "CRITICO",
                    "codigo": "DESTINATARIO_INEXISTENTE",
                    "mensagem_id": mensagem.id,
                    "detalhe": (
                        f"destinatario_id="
                        f"{mensagem.destinatario_id}"
                    ),
                }
            )

        if (
            remetente is None
            or destinatario is None
        ):
            continue

        # ====================================================
        # ISOLAMENTO POR ESCOLA
        # ====================================================

        if (
            getattr(
                remetente,
                "escola_id",
                None,
            )
            != escola_id
        ):
            problemas.append(
                {
                    "nivel": "CRITICO",
                    "codigo": "REMETENTE_OUTRA_ESCOLA",
                    "mensagem_id": mensagem.id,
                    "detalhe": (
                        f"mensagem.escola_id="
                        f"{escola_id}; "
                        f"remetente.escola_id="
                        f"{getattr(remetente, 'escola_id', None)}"
                    ),
                }
            )

        if (
            getattr(
                destinatario,
                "escola_id",
                None,
            )
            != escola_id
        ):
            problemas.append(
                {
                    "nivel": "CRITICO",
                    "codigo": "DESTINATARIO_OUTRA_ESCOLA",
                    "mensagem_id": mensagem.id,
                    "detalhe": (
                        f"mensagem.escola_id="
                        f"{escola_id}; "
                        f"destinatario.escola_id="
                        f"{getattr(destinatario, 'escola_id', None)}"
                    ),
                }
            )

        # ====================================================
        # AUTOENVIO
        # ====================================================

        if (
            mensagem.remetente_id
            == mensagem.destinatario_id
        ):
            problemas.append(
                {
                    "nivel": "ALTO",
                    "codigo": "AUTOENVIO",
                    "mensagem_id": mensagem.id,
                    "detalhe": (
                        "Remetente e destinatário "
                        "são o mesmo utilizador."
                    ),
                }
            )

        # ====================================================
        # ALUNO -> ALUNO
        # ====================================================

        if (
            _perfil_codigo(
                remetente
            )
            == "ALUNO"
            and _perfil_codigo(
                destinatario
            )
            == "ALUNO"
        ):
            problemas.append(
                {
                    "nivel": "ALTO",
                    "codigo": "ALUNO_PARA_ALUNO",
                    "mensagem_id": mensagem.id,
                    "detalhe": (
                        "Conversa direta entre "
                        "dois alunos."
                    ),
                }
            )

        # ====================================================
        # CONVERSA_ID
        # ====================================================

        if mensagem.conversa_id is None:
            problemas.append(
                {
                    "nivel": "ALTO",
                    "codigo": "CONVERSA_SEM_ID",
                    "mensagem_id": mensagem.id,
                    "detalhe": (
                        "conversa_id está NULL."
                    ),
                }
            )

        # ====================================================
        # MENSAGEM PAI
        # ====================================================

        if mensagem.mensagem_pai_id:
            pai = db.session.get(
                Mensagem,
                mensagem.mensagem_pai_id,
            )

            if pai is None:
                problemas.append(
                    {
                        "nivel": "CRITICO",
                        "codigo": "PAI_INEXISTENTE",
                        "mensagem_id": mensagem.id,
                        "detalhe": (
                            f"mensagem_pai_id="
                            f"{mensagem.mensagem_pai_id}"
                        ),
                    }
                )

            elif (
                pai.escola_id
                != mensagem.escola_id
            ):
                problemas.append(
                    {
                        "nivel": "CRITICO",
                        "codigo": "PAI_OUTRA_ESCOLA",
                        "mensagem_id": mensagem.id,
                        "detalhe": (
                            f"pai.escola_id="
                            f"{pai.escola_id}"
                        ),
                    }
                )

            elif (
                pai.conversa_id
                != mensagem.conversa_id
            ):
                problemas.append(
                    {
                        "nivel": "ALTO",
                        "codigo": "PAI_OUTRA_CONVERSA",
                        "mensagem_id": mensagem.id,
                        "detalhe": (
                            f"pai.conversa_id="
                            f"{pai.conversa_id}; "
                            f"mensagem.conversa_id="
                            f"{mensagem.conversa_id}"
                        ),
                    }
                )

    # ========================================================
    # AUDITORIA POR CONVERSA
    # ========================================================

    for (
        conversa_id,
        itens,
    ) in por_conversa.items():

        participantes = set()

        for item in itens:
            participantes.add(
                item.remetente_id
            )
            participantes.add(
                item.destinatario_id
            )

        if len(participantes) > 2:
            problemas.append(
                {
                    "nivel": "ALTO",
                    "codigo": "CONVERSA_MULTIPARTICIPANTE",
                    "mensagem_id": None,
                    "detalhe": (
                        f"conversa_id={conversa_id}; "
                        f"participantes="
                        f"{sorted(participantes)}"
                    ),
                }
            )

        primeira = itens[0]

        if (
            primeira.id
            == conversa_id
            and primeira.mensagem_pai_id
            is not None
        ):
            avisos.append(
                {
                    "codigo": "RAIZ_COM_PAI",
                    "detalhe": (
                        f"conversa_id={conversa_id}; "
                        f"mensagem raiz id="
                        f"{primeira.id}"
                    ),
                }
            )

    nao_lidas = sum(
        1
        for mensagem
        in mensagens
        if (
            mensagem.lida_em is None
            and not mensagem
            .arquivada_destinatario
        )
    )

    return {
        "escola_id": escola_id,
        "mensagens": len(
            mensagens
        ),
        "conversas": len(
            por_conversa
        ),
        "nao_lidas": nao_lidas,
        "problemas": problemas,
        "avisos": avisos,
    }


def registrar_comandos_auditoria_mensagens(
    app,
):

    @app.cli.command(
        "mensagens-auditar"
    )
    @click.option(
        "--escola-id",
        type=int,
        default=None,
        help=(
            "Audita apenas uma escola. "
            "Sem esta opção, audita todas "
            "as escolas que possuem mensagens."
        ),
    )
    @with_appcontext
    def mensagens_auditar(
        escola_id,
    ):
        """
        Audita a integridade estrutural e de segurança
        do módulo Mensagens V32.
        """

        if escola_id is not None:
            escolas_ids = [
                escola_id
            ]
        else:
            escolas_ids = [
                item
                for item
                in db.session.execute(
                    db.select(
                        Mensagem.escola_id
                    )
                    .distinct()
                    .order_by(
                        Mensagem.escola_id.asc()
                    )
                )
                .scalars()
                .all()
                if item is not None
            ]

        if not escolas_ids:
            click.echo(
                "Nenhuma mensagem encontrada."
            )
            click.echo(
                "AUDITORIA FINAL: APROVADA"
            )
            return

        total_problemas = 0
        total_criticos = 0
        total_altos = 0
        total_avisos = 0

        for atual_id in escolas_ids:
            resultado = (
                _auditar_escola(
                    escola_id=atual_id
                )
            )

            problemas = resultado[
                "problemas"
            ]

            avisos = resultado[
                "avisos"
            ]

            criticos = sum(
                1
                for item
                in problemas
                if item[
                    "nivel"
                ]
                == "CRITICO"
            )

            altos = sum(
                1
                for item
                in problemas
                if item[
                    "nivel"
                ]
                == "ALTO"
            )

            total_problemas += len(
                problemas
            )
            total_criticos += criticos
            total_altos += altos
            total_avisos += len(
                avisos
            )

            click.echo(
                ""
            )
            click.echo(
                "=" * 64
            )
            click.echo(
                f"ESCOLA {atual_id}"
            )
            click.echo(
                "=" * 64
            )

            click.echo(
                "Mensagens: "
                f"{resultado['mensagens']}"
            )

            click.echo(
                "Conversas: "
                f"{resultado['conversas']}"
            )

            click.echo(
                "Não lidas: "
                f"{resultado['nao_lidas']}"
            )

            click.echo(
                "Problemas: "
                f"{len(problemas)}"
            )

            click.echo(
                "Críticos: "
                f"{criticos}"
            )

            click.echo(
                "Altos: "
                f"{altos}"
            )

            click.echo(
                "Avisos: "
                f"{len(avisos)}"
            )

            for item in problemas:
                mensagem_id = (
                    f"mensagem={item['mensagem_id']} "
                    if item[
                        "mensagem_id"
                    ]
                    is not None
                    else ""
                )

                click.echo(
                    f"[{item['nivel']}] "
                    f"{item['codigo']} "
                    f"{mensagem_id}"
                    f"- {item['detalhe']}"
                )

            for aviso in avisos:
                click.echo(
                    f"[AVISO] "
                    f"{aviso['codigo']} "
                    f"- {aviso['detalhe']}"
                )

            if not problemas:
                click.echo(
                    "[OK] Integridade de mensagens validada."
                )

        click.echo(
            ""
        )

        if total_problemas == 0:
            click.echo(
                "AUDITORIA FINAL: APROVADA"
            )
        else:
            click.echo(
                "AUDITORIA FINAL: REPROVADA"
            )
            click.echo(
                f"Problemas totais: "
                f"{total_problemas}"
            )
            click.echo(
                f"Críticos: "
                f"{total_criticos}"
            )
            click.echo(
                f"Altos: "
                f"{total_altos}"
            )
            click.echo(
                f"Avisos: "
                f"{total_avisos}"
            )
