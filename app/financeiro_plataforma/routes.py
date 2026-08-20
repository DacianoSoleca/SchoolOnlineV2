from flask import (
    flash,
    redirect,
    render_template,
    request,
    url_for,
)

from flask_login import current_user

from app.decorators import superadmin_required
from app.financeiro_plataforma import (
    financeiro_plataforma_bp,
)
from app.services import (
    AssinaturaService,
    FinanceiroPlataformaService,
    PagamentoPlataformaService,
)


@financeiro_plataforma_bp.route("/")
@superadmin_required
def dashboard():

    resultado = (
        FinanceiroPlataformaService.obter_dashboard()
    )

    if not resultado["sucesso"]:
        flash(
            resultado["mensagem"],
            "danger"
        )

    return render_template(
        "financeiro_plataforma/dashboard.html",
        dados=resultado,
    )


@financeiro_plataforma_bp.route("/pagamentos")
@superadmin_required
def listar_pagamentos():

    pesquisa = request.args.get(
        "pesquisa",
        ""
    )

    estado = request.args.get(
        "estado",
        ""
    )

    resultado = (
        FinanceiroPlataformaService.listar_pagamentos(
            pesquisa=pesquisa,
            estado=estado,
        )
    )

    if not resultado["sucesso"]:
        flash(
            resultado["mensagem"],
            "danger"
        )

    return render_template(
        "financeiro_plataforma/pagamentos.html",
        pagamentos=resultado["pagamentos"],
        total=resultado["total"],
        pesquisa=pesquisa,
        estado=estado,
    )


@financeiro_plataforma_bp.route(
    "/pagamentos/<int:pagamento_id>"
)
@superadmin_required
def detalhes_pagamento(pagamento_id):

    pagamento = (
        FinanceiroPlataformaService.obter_pagamento(
            pagamento_id
        )
    )

    if pagamento is None:
        flash(
            "Pagamento não encontrado.",
            "danger"
        )

        return redirect(
            url_for(
                "financeiro_plataforma.listar_pagamentos"
            )
        )

    return render_template(
        "financeiro_plataforma/pagamento_detalhes.html",
        pagamento=pagamento,
    )


@financeiro_plataforma_bp.route(
    "/adesoes/<int:adesao_id>/pagamento",
    methods=["GET", "POST"],
)
@superadmin_required
def registar_pagamento(adesao_id):

    adesao = (
        FinanceiroPlataformaService.obter_adesao(
            adesao_id
        )
    )

    if adesao is None:
        flash(
            "Adesão não encontrada.",
            "danger"
        )

        return redirect(
            url_for(
                "plataforma.listar_adesoes"
            )
        )

    if adesao.estado in {
        "ativado",
        "cancelado",
    }:
        flash(
            (
                "Esta adesão não permite o registo "
                "de um novo pagamento."
            ),
            "danger"
        )

        return redirect(
            url_for(
                "plataforma.detalhes_adesao",
                adesao_id=adesao.id,
            )
        )

    if request.method == "POST":

        resultado = (
            PagamentoPlataformaService.registar_pagamento(
                superadmin=current_user,
                adesao_id=adesao.id,
                valor=request.form.get(
                    "valor",
                    ""
                ),
                metodo=request.form.get(
                    "metodo",
                    ""
                ),
                moeda=request.form.get(
                    "moeda",
                    adesao.moeda
                ),
                referencia_externa=request.form.get(
                    "referencia_externa",
                    ""
                ),
                comprovativo=request.form.get(
                    "comprovativo",
                    ""
                ),
                observacoes=request.form.get(
                    "observacoes",
                    ""
                ),
            )
        )

        if not resultado["sucesso"]:
            flash(
                resultado["mensagem"],
                "danger"
            )

            return render_template(
                "financeiro_plataforma/registar_pagamento.html",
                adesao=adesao,
            )

        flash(
            resultado["mensagem"],
            "success"
        )

        return redirect(
            url_for(
                "financeiro_plataforma.detalhes_pagamento",
                pagamento_id=resultado["pagamento_id"],
            )
        )

    return render_template(
        "financeiro_plataforma/registar_pagamento.html",
        adesao=adesao,
    )


@financeiro_plataforma_bp.route(
    "/pagamentos/<int:pagamento_id>/confirmar",
    methods=["POST"],
)
@superadmin_required
def confirmar_pagamento(pagamento_id):

    resultado = (
        PagamentoPlataformaService.confirmar_pagamento(
            superadmin=current_user,
            pagamento_id=pagamento_id,
            observacoes=request.form.get(
                "observacoes",
                ""
            ),
        )
    )

    flash(
        resultado["mensagem"],
        (
            "success"
            if resultado["sucesso"]
            else "danger"
        )
    )

    return redirect(
        url_for(
            "financeiro_plataforma.detalhes_pagamento",
            pagamento_id=pagamento_id,
        )
    )


@financeiro_plataforma_bp.route(
    "/pagamentos/<int:pagamento_id>/rejeitar",
    methods=["POST"],
)
@superadmin_required
def rejeitar_pagamento(pagamento_id):

    resultado = (
        PagamentoPlataformaService.rejeitar_pagamento(
            superadmin=current_user,
            pagamento_id=pagamento_id,
            motivo=request.form.get(
                "motivo",
                ""
            ),
        )
    )

    flash(
        resultado["mensagem"],
        (
            "success"
            if resultado["sucesso"]
            else "danger"
        )
    )

    return redirect(
        url_for(
            "financeiro_plataforma.detalhes_pagamento",
            pagamento_id=pagamento_id,
        )
    )


@financeiro_plataforma_bp.route(
    "/pagamentos/<int:pagamento_id>/estornar",
    methods=["POST"],
)
@superadmin_required
def estornar_pagamento(pagamento_id):

    resultado = (
        PagamentoPlataformaService.estornar_pagamento(
            superadmin=current_user,
            pagamento_id=pagamento_id,
            motivo=request.form.get(
                "motivo",
                ""
            ),
        )
    )

    flash(
        resultado["mensagem"],
        (
            "success"
            if resultado["sucesso"]
            else "danger"
        )
    )

    return redirect(
        url_for(
            "financeiro_plataforma.detalhes_pagamento",
            pagamento_id=pagamento_id,
        )
    )


@financeiro_plataforma_bp.route(
    "/adesoes/<int:adesao_id>/ativar",
    methods=["POST"],
)
@superadmin_required
def ativar_adesao(adesao_id):

    resultado = (
        AssinaturaService.ativar_adesao_paga(
            superadmin=current_user,
            adesao_id=adesao_id,
        )
    )

    flash(
        resultado["mensagem"],
        (
            "success"
            if resultado["sucesso"]
            else "danger"
        )
    )

    if resultado["sucesso"]:
        return redirect(
            url_for(
                "plataforma.listar_escolas"
            )
        )

    return redirect(
        url_for(
            "plataforma.detalhes_adesao",
            adesao_id=adesao_id,
        )
    )