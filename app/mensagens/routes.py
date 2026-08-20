import os
from pathlib import Path

from flask import (
    abort,
    flash,
    jsonify,
    send_file,
    redirect,
    render_template,
    request,
    url_for,
)
from flask_login import (
    current_user,
    login_required,
)

from app.decorators import (
    utilizador_escolar_required,
)
from app.mensagens import mensagens_bp
from app.services.mensagem_service import (
    MensagemService,
)
from app.services.mensagem_storage_service import (
    MensagemStorageService,
)
from app.services.mensagem_grupo_service import (
    MensagemGrupoService,
)
from app.models import (
    MensagemAnexo,
    MensagemGrupoAnexo,
    Utilizador,
)
from app.extensions import db


@mensagens_bp.context_processor
def contexto_mensagens():
    if not current_user.is_authenticated:
        return {
            "total_mensagens_nao_lidas": 0,
        }

    escola_id = getattr(
        current_user,
        "escola_id",
        None,
    )

    if escola_id is None:
        return {
            "total_mensagens_nao_lidas": 0,
        }

    return {
        "total_mensagens_nao_lidas": (
            MensagemService
            .contar_nao_lidas(
                escola_id=escola_id,
                utilizador_id=current_user.id,
            )
        ),
    }


def _render_chat(
    *,
    conversa_id=None,
):
    pesquisa = request.args.get(
        "q",
        "",
    ).strip()

    caixa = request.args.get(
        "caixa",
        "todas",
    ).strip().lower()

    if caixa not in {
        "todas",
        "entrada",
        "enviadas",
    }:
        caixa = "todas"

    conversas = (
        MensagemService
        .listar_conversas(
            escola_id=current_user.escola_id,
            utilizador_id=current_user.id,
            caixa=caixa,
            pesquisa=pesquisa,
        )
    )

    conversa = None

    if conversa_id is not None:
        conversa = (
            MensagemService
            .conversa(
                escola_id=current_user.escola_id,
                utilizador_id=current_user.id,
                conversa_id=conversa_id,
                marcar_lida=True,
                commit=True,
            )
        )

        if conversa is None:
            abort(404)

        conversa["outro_iniciais"] = (
            MensagemService
            .iniciais_utilizador(
                conversa.get("outro")
            )
        )

    return render_template(
        "mensagens/chat.html",
        escola=current_user.escola,
        conversas=conversas,
        conversa=conversa,
        pesquisa=pesquisa,
        caixa=caixa,
    )


@mensagens_bp.route("/")
@login_required
@utilizador_escolar_required
def caixa_entrada():
    return _render_chat()


@mensagens_bp.route(
    "/conversa/<int:conversa_id>"
)
@login_required
@utilizador_escolar_required
def conversa(
    conversa_id,
):
    return _render_chat(
        conversa_id=conversa_id,
    )


@mensagens_bp.route("/nova")
@login_required
@utilizador_escolar_required
def nova():
    """
    Atalho principal para iniciar uma nova conversa privada.
    As comunidades possuem fluxo próprio em /grupos/novo.
    """
    return redirect(
        url_for("mensagens.nova_privada")
    )


@mensagens_bp.route(
    "/nova-privada",
    methods=["GET", "POST"],
)
@login_required
@utilizador_escolar_required
def nova_privada():
    destinatarios = (
        MensagemService
        .destinatarios_administrativos(
            escola_id=current_user.escola_id,
            excluir_utilizador_id=current_user.id,
        )
    )

    if request.method == "POST":
        resultado = (
            MensagemService
            .criar(
                escola_id=current_user.escola_id,
                remetente_id=current_user.id,
                destinatario_id=(
                    request.form.get(
                        "destinatario_id",
                        type=int,
                    )
                ),
                assunto=request.form.get(
                    "assunto"
                ),
                conteudo=request.form.get(
                    "conteudo"
                ),
                commit=True,
            )
        )

        flash(
            resultado["mensagem"],
            (
                "success"
                if resultado["sucesso"]
                else "danger"
            ),
        )

        if resultado["sucesso"]:
            return redirect(
                url_for(
                    "mensagens.conversa",
                    conversa_id=(
                        resultado[
                            "conversa_id"
                        ]
                    ),
                )
            )

    return render_template(
        "mensagens/nova.html",
        escola=current_user.escola,
        destinatarios=destinatarios,
    )


@mensagens_bp.route(
    "/conversa/<int:conversa_id>/responder",
    methods=["POST"],
)
@login_required
@utilizador_escolar_required
def responder(
    conversa_id,
):
    conteudo = (
        request.form.get(
            "conteudo"
        )
        or ""
    ).strip()

    mensagem_pai_id = request.form.get(
        "mensagem_pai_id",
        type=int,
    )

    ficheiro = request.files.get(
        "anexo"
    )

    if (
        not conteudo
        and (
            ficheiro is None
            or not ficheiro.filename
        )
    ):
        flash(
            "Escreva uma mensagem ou selecione um anexo.",
            "warning",
        )
        return redirect(
            url_for(
                "mensagens.conversa",
                conversa_id=conversa_id,
            )
        )

    texto_envio = (
        conteudo
        if conteudo
        else "Anexo"
    )

    if mensagem_pai_id:
        resultado = (
            MensagemService
            .responder_especifica(
                escola_id=current_user.escola_id,
                utilizador_id=current_user.id,
                conversa_id=conversa_id,
                mensagem_pai_id=mensagem_pai_id,
                conteudo=texto_envio,
                commit=True,
            )
        )
    else:
        resultado = (
            MensagemService
            .responder(
                escola_id=current_user.escola_id,
                utilizador_id=current_user.id,
                conversa_id=conversa_id,
                conteudo=texto_envio,
                commit=True,
            )
        )

    if (
        resultado["sucesso"]
        and ficheiro is not None
        and ficheiro.filename
    ):
        guardado = (
            MensagemStorageService
            .guardar(
                ficheiro
            )
        )

        if guardado["sucesso"]:
            registo = (
                MensagemService
                .adicionar_anexo(
                    mensagem=resultado[
                        "objeto"
                    ],
                    nome_original=guardado[
                        "nome_original"
                    ],
                    nome_guardado=guardado[
                        "nome_guardado"
                    ],
                    caminho=guardado[
                        "caminho"
                    ],
                    mime_type=guardado[
                        "mime_type"
                    ],
                    tamanho_bytes=guardado[
                        "tamanho_bytes"
                    ],
                    tipo=guardado[
                        "tipo"
                    ],
                    commit=True,
                )
            )

            if not registo["sucesso"]:
                flash(
                    registo["mensagem"],
                    "warning",
                )
        else:
            flash(
                guardado["mensagem"],
                "warning",
            )

    flash(
        resultado["mensagem"],
        (
            "success"
            if resultado["sucesso"]
            else "danger"
        ),
    )

    return redirect(
        url_for(
            "mensagens.conversa",
            conversa_id=conversa_id,
        )
    )


@mensagens_bp.route(
    "/conversa/<int:conversa_id>/arquivar",
    methods=["POST"],
)
@login_required
@utilizador_escolar_required
def arquivar(
    conversa_id,
):
    resultado = (
        MensagemService
        .arquivar_conversa(
            escola_id=current_user.escola_id,
            utilizador_id=current_user.id,
            conversa_id=conversa_id,
            commit=True,
        )
    )

    flash(
        resultado["mensagem"],
        (
            "success"
            if resultado["sucesso"]
            else "danger"
        ),
    )

    return redirect(
        url_for(
            "mensagens.caixa_entrada"
        )
    )


@mensagens_bp.route(
    "/conversa/<int:conversa_id>/dados"
)
@login_required
@utilizador_escolar_required
def conversa_dados(
    conversa_id,
):
    dados = (
        MensagemService
        .conversa_serializada(
            escola_id=current_user.escola_id,
            utilizador_id=current_user.id,
            conversa_id=conversa_id,
            marcar_lida=True,
            commit=True,
        )
    )

    if dados is None:
        abort(404)

    return jsonify(dados)



@mensagens_bp.route(
    "/mensagem/<int:mensagem_id>/reagir",
    methods=["POST"],
)
@login_required
@utilizador_escolar_required
def reagir_mensagem(
    mensagem_id,
):
    resultado = (
        MensagemService
        .reagir(
            escola_id=current_user.escola_id,
            utilizador_id=current_user.id,
            mensagem_id=mensagem_id,
            emoji=request.form.get(
                "emoji"
            ),
            commit=True,
        )
    )

    return jsonify(
        resultado
    )


@mensagens_bp.route(
    "/anexo/<int:anexo_id>"
)
@login_required
@utilizador_escolar_required
def baixar_anexo(
    anexo_id,
):
    anexo = db.session.get(
        MensagemAnexo,
        anexo_id,
    )

    if anexo is None:
        abort(404)

    mensagem = anexo.mensagem

    if (
        mensagem.escola_id
        != current_user.escola_id
        or current_user.id
        not in {
            mensagem.remetente_id,
            mensagem.destinatario_id,
        }
    ):
        abort(404)

    return send_file(
        anexo.caminho,
        as_attachment=(
            anexo.tipo
            == "arquivo"
        ),
        download_name=(
            anexo.nome_original
        ),
    )



# ============================================================
# V35 - GRUPOS E COMUNIDADES
# ============================================================

@mensagens_bp.route("/grupos")
@login_required
@utilizador_escolar_required
def grupos():
    itens = MensagemGrupoService.listar_grupos(
        escola_id=current_user.escola_id,
        utilizador_id=current_user.id,
    )
    return render_template(
        "mensagens/grupos.html",
        escola=current_user.escola,
        grupos=itens,
    )


@mensagens_bp.route("/grupos/novo", methods=["GET", "POST"])
@login_required
@utilizador_escolar_required
def novo_grupo():
    perfil_codigo = str(
        getattr(
            getattr(current_user, "perfil", None),
            "codigo",
            "",
        )
        or ""
    ).strip().upper()

    if perfil_codigo == "ALUNO":
        abort(403)

    turmas = MensagemGrupoService.turmas_disponiveis(
        escola_id=current_user.escola_id,
    )

    if request.method == "POST":
        resultado = MensagemGrupoService.criar_por_publico(
            escola_id=current_user.escola_id,
            criador_id=current_user.id,
            nome=request.form.get("nome"),
            descricao=request.form.get("descricao"),
            publico=request.form.get("publico"),
            turma_id=request.form.get("turma_id", type=int),
            commit=True,
        )

        flash(
            resultado["mensagem"],
            "success" if resultado["sucesso"] else "danger",
        )

        if resultado["sucesso"]:
            return redirect(
                url_for(
                    "mensagens.grupo_chat",
                    grupo_id=resultado["grupo"].id,
                )
            )

    return render_template(
        "mensagens/novo_grupo.html",
        escola=current_user.escola,
        turmas=turmas,
    )


@mensagens_bp.route("/grupos/<int:grupo_id>")
@login_required
@utilizador_escolar_required
def grupo_chat(grupo_id):
    dados = MensagemGrupoService.mensagens_do_grupo(
        escola_id=current_user.escola_id,
        grupo_id=grupo_id,
        utilizador_id=current_user.id,
        marcar_lida=True,
        commit=True,
    )
    if dados is None:
        abort(404)

    grupo = dados["grupo"]

    return render_template(
        "mensagens/grupo_chat.html",
        escola=current_user.escola,
        grupo=grupo,
        mensagens=dados["mensagens"],
        pode_gerir=(
            grupo.criado_por_id
            == current_user.id
        ),
    )


@mensagens_bp.route("/grupos/<int:grupo_id>/enviar", methods=["POST"])
@login_required
@utilizador_escolar_required
def grupo_enviar(grupo_id):
    conteudo = (request.form.get("conteudo") or "").strip()
    ficheiro = request.files.get("anexo")

    if not conteudo and (ficheiro is None or not ficheiro.filename):
        flash("Escreva uma mensagem ou selecione um anexo.", "warning")
        return redirect(url_for("mensagens.grupo_chat", grupo_id=grupo_id))

    resultado = MensagemGrupoService.enviar(
        escola_id=current_user.escola_id,
        grupo_id=grupo_id,
        utilizador_id=current_user.id,
        conteudo=conteudo or "Anexo",
        mensagem_pai_id=request.form.get("mensagem_pai_id", type=int),
        commit=True,
    )

    if resultado["sucesso"] and ficheiro is not None and ficheiro.filename:
        guardado = MensagemStorageService.guardar(ficheiro)
        if guardado["sucesso"]:
            MensagemGrupoService.adicionar_anexo(
                mensagem=resultado["objeto"],
                dados=guardado,
                commit=True,
            )
        else:
            flash(guardado["mensagem"], "warning")

    flash(
        resultado["mensagem"],
        "success" if resultado["sucesso"] else "danger",
    )
    return redirect(url_for("mensagens.grupo_chat", grupo_id=grupo_id))


@mensagens_bp.route(
    "/grupos/<int:grupo_id>/mensagem/<int:mensagem_id>/reagir",
    methods=["POST"],
)
@login_required
@utilizador_escolar_required
def grupo_reagir(grupo_id, mensagem_id):
    return jsonify(
        MensagemGrupoService.reagir(
            escola_id=current_user.escola_id,
            grupo_id=grupo_id,
            utilizador_id=current_user.id,
            mensagem_id=mensagem_id,
            emoji=request.form.get("emoji"),
            commit=True,
        )
    )


@mensagens_bp.route("/grupos/<int:grupo_id>/dados")
@login_required
@utilizador_escolar_required
def grupo_dados(grupo_id):
    dados = MensagemGrupoService.serializar(
        escola_id=current_user.escola_id,
        grupo_id=grupo_id,
        utilizador_id=current_user.id,
    )
    if dados is None:
        abort(404)
    return jsonify(dados)


@mensagens_bp.route("/grupos/anexo/<int:anexo_id>")
@login_required
@utilizador_escolar_required
def grupo_baixar_anexo(anexo_id):
    anexo = db.session.get(MensagemGrupoAnexo, anexo_id)
    if anexo is None:
        abort(404)

    mensagem = anexo.mensagem
    grupo = MensagemGrupoService.obter_grupo(
        escola_id=current_user.escola_id,
        grupo_id=mensagem.grupo_id,
        utilizador_id=current_user.id,
    )
    if grupo is None:
        abort(404)

    return send_file(
        anexo.caminho,
        as_attachment=(anexo.tipo == "arquivo"),
        download_name=anexo.nome_original,
    )



@mensagens_bp.route(
    "/grupos/<int:grupo_id>/editar",
    methods=["GET", "POST"],
)
@login_required
@utilizador_escolar_required
def editar_grupo(
    grupo_id,
):
    grupo = MensagemGrupoService.obter_grupo(
        escola_id=current_user.escola_id,
        grupo_id=grupo_id,
        utilizador_id=current_user.id,
    )

    if grupo is None:
        abort(404)

    if grupo.criado_por_id != current_user.id:
        abort(403)

    if request.method == "POST":
        imagem_dados = None
        imagem = request.files.get(
            "imagem"
        )

        if (
            imagem is not None
            and imagem.filename
        ):
            guardado = (
                MensagemStorageService
                .guardar(
                    imagem
                )
            )

            if not guardado["sucesso"]:
                flash(
                    guardado["mensagem"],
                    "danger",
                )
                return redirect(
                    url_for(
                        "mensagens.editar_grupo",
                        grupo_id=grupo_id,
                    )
                )

            if guardado.get("tipo") != "imagem":
                caminho = guardado.get(
                    "caminho"
                )

                if caminho:
                    try:
                        Path(
                            caminho
                        ).unlink(
                            missing_ok=True
                        )
                    except OSError:
                        pass

                flash(
                    "A imagem da comunidade deve ser JPG, PNG ou WEBP.",
                    "danger",
                )

                return redirect(
                    url_for(
                        "mensagens.editar_grupo",
                        grupo_id=grupo_id,
                    )
                )

            imagem_dados = guardado

        resultado = (
            MensagemGrupoService
            .atualizar_comunidade(
                escola_id=current_user.escola_id,
                grupo_id=grupo_id,
                utilizador_id=current_user.id,
                nome=request.form.get(
                    "nome"
                ),
                descricao=request.form.get(
                    "descricao"
                ),
                imagem_dados=imagem_dados,
                commit=True,
            )
        )

        flash(
            resultado["mensagem"],
            (
                "success"
                if resultado["sucesso"]
                else "danger"
            ),
        )

        if resultado["sucesso"]:
            return redirect(
                url_for(
                    "mensagens.editar_grupo",
                    grupo_id=grupo_id,
                )
            )

    membros = (
        MensagemGrupoService
        .membros_ativos(
            escola_id=current_user.escola_id,
            grupo_id=grupo_id,
        )
    )

    candidatos = (
        MensagemGrupoService
        .candidatos_membros(
            escola_id=current_user.escola_id,
            grupo_id=grupo_id,
        )
    )

    return render_template(
        "mensagens/editar_grupo.html",
        escola=current_user.escola,
        grupo=grupo,
        membros=membros,
        candidatos=candidatos,
    )


@mensagens_bp.route(
    "/grupos/<int:grupo_id>/membros/adicionar",
    methods=["POST"],
)
@login_required
@utilizador_escolar_required
def grupo_adicionar_membro(
    grupo_id,
):
    resultado = (
        MensagemGrupoService
        .adicionar_membro(
            escola_id=current_user.escola_id,
            grupo_id=grupo_id,
            administrador_id=current_user.id,
            utilizador_id=request.form.get(
                "utilizador_id",
                type=int,
            ),
            commit=True,
        )
    )

    flash(
        resultado["mensagem"],
        (
            "success"
            if resultado["sucesso"]
            else "danger"
        ),
    )

    return redirect(
        url_for(
            "mensagens.editar_grupo",
            grupo_id=grupo_id,
        )
    )


@mensagens_bp.route(
    "/grupos/<int:grupo_id>/membros/<int:membro_id>/remover",
    methods=["POST"],
)
@login_required
@utilizador_escolar_required
def grupo_remover_membro(
    grupo_id,
    membro_id,
):
    resultado = (
        MensagemGrupoService
        .remover_membro(
            escola_id=current_user.escola_id,
            grupo_id=grupo_id,
            administrador_id=current_user.id,
            membro_id=membro_id,
            commit=True,
        )
    )

    flash(
        resultado["mensagem"],
        (
            "success"
            if resultado["sucesso"]
            else "danger"
        ),
    )

    return redirect(
        url_for(
            "mensagens.editar_grupo",
            grupo_id=grupo_id,
        )
    )


@mensagens_bp.route(
    "/grupos/<int:grupo_id>/imagem"
)
@login_required
@utilizador_escolar_required
def grupo_imagem(
    grupo_id,
):
    grupo = (
        MensagemGrupoService
        .obter_grupo(
            escola_id=current_user.escola_id,
            grupo_id=grupo_id,
            utilizador_id=current_user.id,
        )
    )

    if (
        grupo is None
        or not grupo.imagem_caminho
    ):
        abort(404)

    return send_file(
        grupo.imagem_caminho,
        mimetype=grupo.imagem_mime_type,
        as_attachment=False,
    )
