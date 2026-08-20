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

from app.decorators import (
    permissao_required,
    utilizador_escolar_required,
)
from app.financeiro_escolar import (
    financeiro_escolar_bp,
)
from app.services import (
    MotorFinanceiroEscolar,
)
from app.services.financeiro_escolar_dashboard_service import (
    FinanceiroEscolarDashboardService,
)
from app.services.relatorios_financeiros_escolares_service import (
    RelatoriosFinanceirosEscolaresService,
)

from app.services.documentos_financeiros_escolares_service import (
    DocumentosFinanceirosEscolaresService,
)

from app.services.extrato_financeiro_aluno_service import (
    ExtratoFinanceiroAlunoService,
)

from app.services.motor_regularidade_financeira import (
    MotorRegularidadeFinanceira,
)

from app.services.entrega_notificacao_financeira_service import (
    EntregaNotificacaoFinanceiraService,
)

# =========================================================
# CONTAS A RECEBER
# =========================================================

@financeiro_escolar_bp.route("/")
@login_required
@utilizador_escolar_required
@permissao_required("FINANCEIRO_VER")
def contas_receber():
    escola_id = current_user.escola_id

    filtros = {
        "q": request.args.get(
            "q",
            "",
        ).strip(),
        "estado": request.args.get(
            "estado",
            "",
        ).strip(),
        "competencia": request.args.get(
            "competencia",
            "",
        ).strip(),
        "vencidas": (
            request.args.get(
                "vencidas"
            )
            == "1"
        ),
    }

    return render_template(
        "financeiro_escolar/contas_receber_v22.html",
        escola=current_user.escola,
        resumo=(
            FinanceiroEscolarDashboardService
            .resumo(
                escola_id=escola_id
            )
        ),
        contas=(
            FinanceiroEscolarDashboardService
            .listar_contas_receber(
                escola_id=escola_id,
                pesquisa=filtros["q"],
                estado=filtros["estado"],
                competencia=(
                    filtros[
                        "competencia"
                    ]
                ),
                apenas_vencidas=(
                    filtros[
                        "vencidas"
                    ]
                ),
            )
        ),
        filtros=filtros,
    )


# =========================================================
# DETALHE DA COBRANÇA
# =========================================================

@financeiro_escolar_bp.route(
    "/cobrancas/<int:cobranca_id>"
)
@login_required
@utilizador_escolar_required
@permissao_required("FINANCEIRO_VER")
def cobranca(
    cobranca_id,
):
    cobranca = (
        MotorFinanceiroEscolar
        .obter_cobranca(
            escola_id=(
                current_user.escola_id
            ),
            cobranca_id=cobranca_id,
        )
    )

    if cobranca is None:
        abort(404)

    return render_template(
        "financeiro_escolar/cobranca.html",
        escola=current_user.escola,
        cobranca=cobranca,
    )


# =========================================================
# REGISTAR PAGAMENTO
# =========================================================

@financeiro_escolar_bp.route(
    "/cobrancas/<int:cobranca_id>/pagar",
    methods=["POST"],
)
@login_required
@utilizador_escolar_required
@permissao_required("FINANCEIRO_RECEBER")
def pagar(
    cobranca_id,
):
    cobranca = (
        MotorFinanceiroEscolar
        .obter_cobranca(
            escola_id=(
                current_user.escola_id
            ),
            cobranca_id=cobranca_id,
        )
    )

    if cobranca is None:
        abort(404)

    resultado = (
        MotorFinanceiroEscolar
        .registar_pagamento(
            escola_id=(
                current_user.escola_id
            ),
            aluno_id=(
                cobranca.aluno_id
            ),
            cobranca_id=(
                cobranca.id
            ),
            utilizador=current_user,
            valor=request.form.get(
                "valor"
            ),
            data_pagamento=(
                request.form.get(
                    "data_pagamento"
                )
            ),
            forma_pagamento=(
                request.form.get(
                    "forma_pagamento"
                )
            ),
            referencia_externa=(
                request.form.get(
                    "referencia_externa"
                )
            ),
            banco=request.form.get(
                "banco"
            ),
            observacoes=(
                request.form.get(
                    "observacoes"
                )
            ),
            parcelas_ids=(
                request.form.getlist(
                    "parcelas_ids"
                )
            ),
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
                "financeiro_escolar.recibo",
                pagamento_id=(
                    resultado[
                        "pagamento"
                    ].id
                ),
            )
        )

    return redirect(
        url_for(
            "financeiro_escolar.cobranca",
            cobranca_id=cobranca.id,
        )
    )


# =========================================================
# RECIBO
# =========================================================

@financeiro_escolar_bp.route(
    "/recibos/<int:pagamento_id>"
)
@login_required
@utilizador_escolar_required
@permissao_required("FINANCEIRO_RECIBO")
def recibo(pagamento_id):
    documento = (
        DocumentosFinanceirosEscolaresService
        .recibo(
            escola_id=current_user.escola_id,
            pagamento_id=pagamento_id,
        )
    )

    if documento is None:
        abort(404)

    return render_template(
        "financeiro_escolar/recibo_v25.html",
        escola=current_user.escola,
        documento=documento,
    )

# =========================================================
# ESTORNAR PAGAMENTO
# =========================================================

@financeiro_escolar_bp.route(
    "/pagamentos/<int:pagamento_id>/estornar",
    methods=["POST"],
)
@login_required
@utilizador_escolar_required
@permissao_required("FINANCEIRO_ESTORNAR")
def estornar(
    pagamento_id,
):
    resultado = (
        MotorFinanceiroEscolar
        .estornar_pagamento(
            escola_id=(
                current_user.escola_id
            ),
            pagamento_id=(
                pagamento_id
            ),
            utilizador=current_user,
            motivo=request.form.get(
                "motivo",
                "",
            ),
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
            "financeiro_escolar.recibo",
            pagamento_id=(
                pagamento_id
            ),
        )
    )


# =========================================================
# DASHBOARD FINANCEIRO
# =========================================================

@financeiro_escolar_bp.route(
    "/dashboard"
)
@login_required
@utilizador_escolar_required
@permissao_required("FINANCEIRO_VER")
def dashboard():
    escola_id = (
        current_user.escola_id
    )

    return render_template(
        "financeiro_escolar/dashboard.html",
        escola=current_user.escola,
        resumo=(
            FinanceiroEscolarDashboardService
            .resumo(
                escola_id=escola_id
            )
        ),
        pagamentos_recentes=(
            FinanceiroEscolarDashboardService
            .pagamentos_recentes(
                escola_id=escola_id,
                limite=10,
            )
        ),
    )


# =========================================================
# INADIMPLÊNCIA
# =========================================================

@financeiro_escolar_bp.route(
    "/inadimplencia"
)
@login_required
@utilizador_escolar_required
@permissao_required(
    "FINANCEIRO_RELATORIOS"
)
def inadimplencia():
    dias = request.args.get(
        "dias",
        1,
        type=int,
    )

    filtros = {
        "q": request.args.get(
            "q",
            "",
        ).strip(),
        "dias": max(
            dias or 1,
            1,
        ),
    }

    mapa = (
        RelatoriosFinanceirosEscolaresService
        .mapa_inadimplencia(
            escola_id=(
                current_user.escola_id
            ),
            pesquisa=(
                filtros["q"]
            ),
            dias_minimos=(
                filtros["dias"]
            ),
        )
    )

    return render_template(
        "financeiro_escolar/inadimplencia.html",
        escola=current_user.escola,
        mapa=mapa,
        filtros=filtros,
    )


# =========================================================
# CAIXA
# =========================================================

@financeiro_escolar_bp.route(
    "/caixa"
)
@login_required
@utilizador_escolar_required
@permissao_required(
    "FINANCEIRO_RELATORIOS"
)
def caixa():
    resultado = (
        RelatoriosFinanceirosEscolaresService
        .caixa(
            escola_id=(
                current_user.escola_id
            ),
            data_inicio=(
                request.args.get(
                    "inicio"
                )
            ),
            data_fim=(
                request.args.get(
                    "fim"
                )
            ),
        )
    )

    return render_template(
        "financeiro_escolar/caixa.html",
        escola=current_user.escola,
        caixa=resultado,
    )


# =========================================================
# RELATÓRIOS FINANCEIROS
# =========================================================

@financeiro_escolar_bp.route(
    "/relatorios"
)
@login_required
@utilizador_escolar_required
@permissao_required(
    "FINANCEIRO_RELATORIOS"
)
def relatorios():
    resultado = (
        RelatoriosFinanceirosEscolaresService
        .por_servico(
            escola_id=(
                current_user.escola_id
            ),
        )
    )

    return render_template(
        "financeiro_escolar/relatorios.html",
        escola=current_user.escola,
        relatorio=resultado,
    )

# =========================================================
# AUDITORIA
# =========================================================
@financeiro_escolar_bp.route(
    "/auditoria"
)
@login_required
@utilizador_escolar_required
@permissao_required("FINANCEIRO_RELATORIOS")
def auditoria():
    eventos = (
        DocumentosFinanceirosEscolaresService
        .auditoria(
            escola_id=current_user.escola_id,
            limite=200,
        )
    )

    return render_template(
        "financeiro_escolar/auditoria.html",
        escola=current_user.escola,
        eventos=eventos,
    )

@financeiro_escolar_bp.route(
    "/extrato-aluno"
)
@login_required
@utilizador_escolar_required
@permissao_required(
    "FINANCEIRO_RELATORIOS"
)
def extrato_aluno():
    aluno_id = request.args.get(
        "aluno_id",
        type=int,
    )

    extrato = None

    if aluno_id:
        extrato = (
            ExtratoFinanceiroAlunoService
            .obter(
                escola_id=current_user.escola_id,
                aluno_id=aluno_id,
            )
        )

    return render_template(
        "financeiro_escolar/extrato_aluno.html",
        escola=current_user.escola,
        alunos=(
            ExtratoFinanceiroAlunoService
            .listar_alunos(
                escola_id=current_user.escola_id
            )
        ),
        aluno_id=aluno_id,
        extrato=extrato,
    )

# ============================================================
# REGULARIDADE DE PROPINAS
# ============================================================

@financeiro_escolar_bp.route(
    "/regularidade-propinas"
)
@login_required
@utilizador_escolar_required
@permissao_required(
    "FINANCEIRO_RELATORIOS"
)
def regularidade_propinas():

    # Processamento idempotente.
    # Ao abrir a central, multas/notificações pendentes
    # são verificadas sem duplicação.
    MotorRegularidadeFinanceira.processar_escola(
        escola_id=current_user.escola_id,
        utilizador=current_user,
        commit=True,
    )

    return render_template(
        "financeiro_escolar/regularidade_propinas.html",
        escola=current_user.escola,
        mapa=(
            MotorRegularidadeFinanceira
            .mapa(
                escola_id=current_user.escola_id
            )
        ),
    )

# ============================================================
# PROCESSAR AGORA
# ============================================================

@financeiro_escolar_bp.route(
    "/regularidade-propinas/processar",
    methods=["POST"],
)
@login_required
@utilizador_escolar_required
@permissao_required(
    "FINANCEIRO_RELATORIOS"
)
def processar_regularidade():

    resultado = (
        MotorRegularidadeFinanceira
        .processar_escola(
            escola_id=current_user.escola_id,
            utilizador=current_user,
            commit=True,
        )
    )

    if resultado["sucesso"]:
        entrega = (
        EntregaNotificacaoFinanceiraService
        .entregar_pendentes(
            escola_id=current_user.escola_id,
            commit=True,
        )
    )

    if not entrega["sucesso"]:
        flash(entrega["mensagem"], "warning")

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
            "financeiro_escolar.regularidade_propinas"
        )
    )


# ============================================================
# NOTIFICAR SELECIONADOS
# ============================================================

@financeiro_escolar_bp.route(
    "/regularidade-propinas/notificar",
    methods=["POST"],
)
@login_required
@utilizador_escolar_required
@permissao_required(
    "FINANCEIRO_RELATORIOS"
)
def notificar_regularidade():

    aluno_ids = request.form.getlist(
        "aluno_ids"
    )

    if not aluno_ids:
        flash(
            "Selecione pelo menos um aluno.",
            "warning",
        )

        return redirect(
            url_for(
                "financeiro_escolar.regularidade_propinas"
            )
        )

    resultado = (
        MotorRegularidadeFinanceira
        .gerar_notificacoes(
            escola_id=current_user.escola_id,
            utilizador=current_user,
            aluno_ids=aluno_ids,
            automatico=False,
            commit=True,
        )
    )

    if resultado["sucesso"]:
        entrega = (
        EntregaNotificacaoFinanceiraService
        .entregar_pendentes(
            escola_id=current_user.escola_id,
            commit=True,
        )
    )

    if entrega["sucesso"]:
        resultado["mensagem"] = (
            f"{resultado['mensagem']} "
            f"{entrega['entregues']} entregue(s) no portal."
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
            "financeiro_escolar.regularidade_propinas"
        )
    )


# ============================================================
# POLÍTICA FINANCEIRA
# ============================================================

@financeiro_escolar_bp.route(
    "/politica-financeira",
    methods=["GET", "POST"],
)
@login_required
@utilizador_escolar_required
@permissao_required(
    "FINANCEIRO_ESTORNAR"
)
def politica_financeira():

    politica = (
        MotorRegularidadeFinanceira
        .politica(
            escola_id=current_user.escola_id,
            criar=True,
        )
    )

    if request.method == "POST":

        resultado = (
            MotorRegularidadeFinanceira
            .atualizar_politica(
                escola_id=current_user.escola_id,
                dados=request.form,
                utilizador=current_user,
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
                    "financeiro_escolar.politica_financeira"
                )
            )

    return render_template(
        "financeiro_escolar/politica_financeira.html",
        escola=current_user.escola,
        politica=politica,
    )

