from flask import flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from app.academico import academico_bp
from app.decorators import permissao_required, utilizador_escolar_required
from app.services.catalogo_disciplinas import CatalogoDisciplinasService

@academico_bp.route("/disciplinas/catalogo")
@login_required
@utilizador_escolar_required
@permissao_required("ACADEMICO_VER")
def catalogo_disciplinas():
    CatalogoDisciplinasService.garantir_catalogo_inicial()

    pesquisa = request.args.get("q", "")
    grupo = request.args.get("grupo", "")

    catalogo, importados = CatalogoDisciplinasService.listar_catalogo(
        escola_id=current_user.escola_id,
        pesquisa=pesquisa,
        grupo=grupo,
    )

    grupos = sorted({
        item.grupo
        for item in catalogo
        if item.grupo
    })

    return render_template(
        "academico/disciplinas/catalogo.html",
        escola=current_user.escola,
        catalogo=catalogo,
        importados=importados,
        grupos=grupos,
        pesquisa=pesquisa,
        grupo=grupo,
    )

@academico_bp.route("/disciplinas/catalogo/importar", methods=["POST"])
@login_required
@utilizador_escolar_required
@permissao_required("ACADEMICO_GERIR")
def importar_catalogo_disciplinas():
    resultado = CatalogoDisciplinasService.importar(
        escola_id=current_user.escola_id,
        catalogo_ids=request.form.getlist("catalogo_ids"),
        utilizador=current_user,
    )

    if resultado["sucesso"]:
        flash(
            (
                f"{resultado['mensagem']} "
                f"Adicionadas: {resultado['quantidade_criada']}; "
                f"já existentes: {resultado['quantidade_ignorada']}."
            ),
            "success",
        )
    else:
        flash(resultado["mensagem"], "danger")

    return redirect(url_for("academico.catalogo_disciplinas"))
