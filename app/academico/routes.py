from flask import (
    abort,
    flash,
    redirect,
    render_template,
    request,
    url_for,
)
from flask_login import (
    current_user,
    login_required,
)

from app.academico import academico_bp
from app.academico.service import DisciplinaService
from app.decorators import (
    permissao_required,
    utilizador_escolar_required,
)

@academico_bp.route("/")
@login_required
@utilizador_escolar_required
@permissao_required("ACADEMICO_VER")
def dashboard():
    return redirect(
        url_for(
            "academico.disciplinas"
        )
    )


@academico_bp.route(
    "/disciplinas"
)
@login_required
@utilizador_escolar_required
@permissao_required("ACADEMICO_VER")
def disciplinas():
    filtros = {
        "q": request.args.get(
            "q",
            "",
        ),
        "estado": request.args.get(
            "estado",
            "",
        ),
    }

    itens = DisciplinaService.listar(
        escola_id=current_user.escola_id,
        pesquisa=filtros["q"],
        estado=filtros["estado"],
    )

    totais = {
        "total": len(
            DisciplinaService.listar(
                escola_id=current_user.escola_id,
            )
        ),
        "ativas": len(
            DisciplinaService.listar(
                escola_id=current_user.escola_id,
                estado="ativo",
            )
        ),
        "inativas": len(
            DisciplinaService.listar(
                escola_id=current_user.escola_id,
                estado="inativo",
            )
        ),
        "arquivadas": len(
            DisciplinaService.listar(
                escola_id=current_user.escola_id,
                estado="arquivado",
            )
        ),
    }

    return render_template(
        "academico/disciplinas/listar.html",
        escola=current_user.escola,
        disciplinas=itens,
        filtros=filtros,
        totais=totais,
    )


@academico_bp.route(
    "/disciplinas/nova",
    methods=[
        "GET",
        "POST",
    ],
)
@login_required
@utilizador_escolar_required
@permissao_required("ACADEMICO_GERIR")
def nova_disciplina():
    dados = {}

    if request.method == "POST":
        dados = request.form.to_dict()

        resultado = (
            DisciplinaService.criar(
                escola_id=current_user.escola_id,
                dados=dados,
                utilizador=current_user,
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
                    "academico.detalhe_disciplina",
                    disciplina_id=(
                        resultado[
                            "disciplina"
                        ].id
                    ),
                )
            )

    return render_template(
        "academico/disciplinas/formulario.html",
        escola=current_user.escola,
        disciplina=None,
        dados=dados,
    )


@academico_bp.route(
    "/disciplinas/<int:disciplina_id>"
)
@login_required
@utilizador_escolar_required
@permissao_required("ACADEMICO_VER")
def detalhe_disciplina(
    disciplina_id,
):
    disciplina = (
        DisciplinaService.obter(
            escola_id=current_user.escola_id,
            disciplina_id=disciplina_id,
        )
    )

    if disciplina is None:
        abort(404)

    return render_template(
        "academico/disciplinas/detalhe.html",
        escola=current_user.escola,
        disciplina=disciplina,
    )


@academico_bp.route(
    "/disciplinas/<int:disciplina_id>/editar",
    methods=[
        "GET",
        "POST",
    ],
)
@login_required
@utilizador_escolar_required
@permissao_required("ACADEMICO_GERIR")
def editar_disciplina(
    disciplina_id,
):
    disciplina = (
        DisciplinaService.obter(
            escola_id=current_user.escola_id,
            disciplina_id=disciplina_id,
        )
    )

    if disciplina is None:
        abort(404)

    dados = {}

    if request.method == "POST":
        dados = request.form.to_dict()

        resultado = (
            DisciplinaService.atualizar(
                disciplina=disciplina,
                dados=dados,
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
                    "academico.detalhe_disciplina",
                    disciplina_id=disciplina.id,
                )
            )

    return render_template(
        "academico/disciplinas/formulario.html",
        escola=current_user.escola,
        disciplina=disciplina,
        dados=dados,
    )


@academico_bp.route(
    "/disciplinas/<int:disciplina_id>/arquivar",
    methods=["POST"],
)
@login_required
@utilizador_escolar_required
@permissao_required("ACADEMICO_GERIR")
def arquivar_disciplina(
    disciplina_id,
):
    disciplina = (
        DisciplinaService.obter(
            escola_id=current_user.escola_id,
            disciplina_id=disciplina_id,
        )
    )

    if disciplina is None:
        abort(404)

    resultado = DisciplinaService.arquivar(
        disciplina=disciplina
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
            "academico.disciplinas"
        )
    )


@academico_bp.route(
    "/disciplinas/<int:disciplina_id>/restaurar",
    methods=["POST"],
)
@login_required
@utilizador_escolar_required
@permissao_required("ACADEMICO_GERIR")
def restaurar_disciplina(
    disciplina_id,
):
    disciplina = (
        DisciplinaService.obter(
            escola_id=current_user.escola_id,
            disciplina_id=disciplina_id,
        )
    )

    if disciplina is None:
        abort(404)

    resultado = DisciplinaService.restaurar(
        disciplina=disciplina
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
            "academico.detalhe_disciplina",
            disciplina_id=disciplina.id,
        )
    )
