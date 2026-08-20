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

from app.alunos import alunos_bp
from app.decorators import (
    permissao_required,
    utilizador_escolar_required,
)
from app.services import (
    AlunoService,
    LocalizacaoService,
)


def _dados_vazios():
    return {
        "nome": "",
        "sobrenome": "",
        "tipo_documento": "BI",
        "numero_documento": "",
        "nif": "",
        "numero_registo_nascimento": "",
        "data_nascimento": "",
        "sexo": "",
        "nacionalidade": "Angolana",
        "naturalidade": "",
        "email": "",
        "telefone": "",
        "telefone_alternativo": "",
        "pais": "Angola",
        "provincia_id": "",
        "municipio_id": "",
        "endereco": "",
        "bairro": "",
        "numero_processo": "",
        "escola_anterior": "",
        "classe_anterior": "",
        "ano_letivo_anterior": "",
        "grupo_sanguineo": "",
        "alergias": "",
        "necessidades_especiais": "",
        "observacoes_saude": "",
        "observacoes": "",
    }


def _dados_post():
    dados = _dados_vazios()
    for chave in dados:
        dados[chave] = request.form.get(
            chave,
            dados[chave],
        )
    return dados


def _dados_existentes(aluno):
    return {
        "nome": aluno.nome or "",
        "sobrenome": aluno.sobrenome or "",
        "tipo_documento": aluno.tipo_documento or "BI",
        "numero_documento": aluno.numero_documento or "",
        "nif": aluno.nif or "",
        "numero_registo_nascimento": aluno.numero_registo_nascimento or "",
        "data_nascimento": (
            aluno.data_nascimento.isoformat()
            if aluno.data_nascimento
            else ""
        ),
        "sexo": aluno.sexo or "",
        "nacionalidade": aluno.nacionalidade or "Angolana",
        "naturalidade": aluno.naturalidade or "",
        "email": aluno.email or "",
        "telefone": aluno.telefone or "",
        "telefone_alternativo": aluno.telefone_alternativo or "",
        "pais": aluno.pais or "Angola",
        "provincia_id": aluno.provincia_id or "",
        "municipio_id": aluno.municipio_id or "",
        "endereco": aluno.endereco or "",
        "bairro": aluno.bairro or "",
        "numero_processo": aluno.numero_processo or "",
        "escola_anterior": aluno.escola_anterior or "",
        "classe_anterior": aluno.classe_anterior or "",
        "ano_letivo_anterior": aluno.ano_letivo_anterior or "",
        "grupo_sanguineo": aluno.grupo_sanguineo or "",
        "alergias": aluno.alergias or "",
        "necessidades_especiais": aluno.necessidades_especiais or "",
        "observacoes_saude": aluno.observacoes_saude or "",
        "observacoes": aluno.observacoes or "",
    }


def _localizacao(dados):
    resultado_provincias = (
        LocalizacaoService
        .listar_provincias_ativas()
    )
    provincias = (
        resultado_provincias["provincias"]
        if resultado_provincias["sucesso"]
        else []
    )

    municipios = []
    provincia_id = (
        AlunoService._inteiro(
            dados.get("provincia_id")
        )
    )

    if provincia_id:
        resultado = (
            LocalizacaoService
            .listar_municipios_provincia(
                provincia_id
            )
        )
        if resultado["sucesso"]:
            municipios = resultado["municipios"]

    return provincias, municipios


@alunos_bp.route("/")
@login_required
@utilizador_escolar_required
@permissao_required(
    "ALUNOS_VER"
)
def listar():
    filtros = {
        "q": request.args.get("q", ""),
        "estado": request.args.get("estado", ""),
    }

    alunos = AlunoService.listar(
        escola_id=current_user.escola_id,
        pesquisa=filtros["q"],
        estado=filtros["estado"],
    )

    return render_template(
        "alunos/listar.html",
        escola=current_user.escola,
        alunos=alunos,
        filtros=filtros,
    )


@alunos_bp.route(
    "/novo",
    methods=["GET", "POST"],
)
@login_required
@utilizador_escolar_required
@permissao_required(
    "ALUNOS_CRIAR"
)
def novo():
    dados = _dados_vazios()

    if request.method == "POST":
        dados = _dados_post()

        resultado = AlunoService.criar(
            escola_id=current_user.escola_id,
            utilizador=current_user,
            dados=dados,
            fotografia=request.files.get(
                "fotografia"
            ),
            servicos_ids=request.form.getlist(
                "servicos_ids"
            ),
        )

        flash(
            resultado["mensagem"],
            "success" if resultado["sucesso"] else "danger",
        )

        if resultado["sucesso"]:
            return redirect(
                url_for(
                    "alunos.detalhe",
                    aluno_id=resultado["aluno"].id,
                )
            )

    provincias, municipios = _localizacao(dados)

    return render_template(
        "alunos/novo.html",
        escola=current_user.escola,
        dados=dados,
        provincias=provincias,
        municipios=municipios,
        servicos=AlunoService.listar_servicos_escola(
            escola_id=current_user.escola_id
        ),
        servicos_selecionados=set(
            request.form.getlist("servicos_ids")
        ),
    )


@alunos_bp.route(
    "/<int:aluno_id>"
)
@login_required
@utilizador_escolar_required
@permissao_required(
    "ALUNOS_VER"
)
def detalhe(aluno_id):
    aluno = AlunoService.obter(
        escola_id=current_user.escola_id,
        aluno_id=aluno_id,
    )

    if aluno is None:
        abort(404)

    return render_template(
        "alunos/detalhe.html",
        escola=current_user.escola,
        aluno=aluno,
        servicos_aluno=AlunoService.obter_servicos_aluno(
            escola_id=current_user.escola_id,
            aluno_id=aluno.id,
        ),
    )


@alunos_bp.route(
    "/<int:aluno_id>/editar",
    methods=["GET", "POST"],
)
@login_required
@utilizador_escolar_required
@permissao_required(
    "ALUNOS_EDITAR"
)
def editar(aluno_id):
    aluno = AlunoService.obter(
        escola_id=current_user.escola_id,
        aluno_id=aluno_id,
    )

    if aluno is None:
        abort(404)

    dados = _dados_existentes(aluno)

    if request.method == "POST":
        dados = _dados_post()

        resultado = AlunoService.atualizar(
            escola_id=current_user.escola_id,
            aluno_id=aluno.id,
            utilizador=current_user,
            dados=dados,
            fotografia=request.files.get(
                "fotografia"
            ),
            servicos_ids=request.form.getlist(
                "servicos_ids"
            ),
        )

        flash(
            resultado["mensagem"],
            "success" if resultado["sucesso"] else "danger",
        )

        if resultado["sucesso"]:
            return redirect(
                url_for(
                    "alunos.detalhe",
                    aluno_id=aluno.id,
                )
            )

    provincias, municipios = _localizacao(dados)

    if request.method == "POST":
        servicos_selecionados = set(request.form.getlist("servicos_ids"))
    else:
        servicos_selecionados = {
            str(item.servico_id)
            for item in AlunoService.obter_servicos_aluno(
                escola_id=current_user.escola_id,
                aluno_id=aluno.id,
            )
        }

    return render_template(
        "alunos/editar.html",
        escola=current_user.escola,
        aluno=aluno,
        dados=dados,
        provincias=provincias,
        municipios=municipios,
        servicos=AlunoService.listar_servicos_escola(
            escola_id=current_user.escola_id
        ),
        servicos_selecionados=servicos_selecionados,
    )


@alunos_bp.route(
    "/<int:aluno_id>/encarregados/novo",
    methods=["POST"],
)
@login_required
@utilizador_escolar_required
@permissao_required(
    "ALUNOS_GERIR_ENCARREGADOS"
)
def adicionar_encarregado(aluno_id):
    dados = {
        "nome": request.form.get("nome", ""),
        "sobrenome": request.form.get("sobrenome", ""),
        "tipo_documento": request.form.get("tipo_documento", ""),
        "numero_documento": request.form.get("numero_documento", ""),
        "nif": request.form.get("nif", ""),
        "profissao": request.form.get("profissao", ""),
        "local_trabalho": request.form.get("local_trabalho", ""),
        "email": request.form.get("email", ""),
        "telefone": request.form.get("telefone", ""),
        "telefone_alternativo": request.form.get("telefone_alternativo", ""),
        "parentesco": request.form.get("parentesco", "outro"),
        "e_principal": request.form.get("e_principal"),
        "responsavel_financeiro": request.form.get("responsavel_financeiro"),
        "autorizado_recolher": request.form.get("autorizado_recolher"),
        "recebe_notificacoes": request.form.get("recebe_notificacoes"),
    }

    resultado = AlunoService.associar_encarregado(
        escola_id=current_user.escola_id,
        aluno_id=aluno_id,
        utilizador=current_user,
        dados=dados,
    )

    flash(
        resultado["mensagem"],
        "success" if resultado["sucesso"] else "danger",
    )

    return redirect(
        url_for(
            "alunos.detalhe",
            aluno_id=aluno_id,
        )
    )


@alunos_bp.route(
    "/<int:aluno_id>/ativar",
    methods=["POST"],
)
@login_required
@utilizador_escolar_required
@permissao_required(
    "ALUNOS_ATIVAR"
)
def ativar(aluno_id):
    resultado = AlunoService.alterar_estado(
        escola_id=current_user.escola_id,
        aluno_id=aluno_id,
        estado="ativo",
    )

    flash(
        resultado["mensagem"],
        "success" if resultado["sucesso"] else "danger",
    )

    return redirect(
        url_for("alunos.detalhe", aluno_id=aluno_id)
    )


@alunos_bp.route(
    "/<int:aluno_id>/desativar",
    methods=["POST"],
)
@login_required
@utilizador_escolar_required
@permissao_required(
    "ALUNOS_DESATIVAR"
)
def desativar(aluno_id):
    resultado = AlunoService.alterar_estado(
        escola_id=current_user.escola_id,
        aluno_id=aluno_id,
        estado="inativo",
        motivo=request.form.get("motivo", ""),
    )

    flash(
        resultado["mensagem"],
        "success" if resultado["sucesso"] else "danger",
    )

    return redirect(
        url_for("alunos.detalhe", aluno_id=aluno_id)
    )


@alunos_bp.route(
    "/<int:aluno_id>/arquivar",
    methods=["POST"],
)
@login_required
@utilizador_escolar_required
@permissao_required(
    "ALUNOS_ARQUIVAR"
)
def arquivar(aluno_id):
    resultado = AlunoService.alterar_estado(
        escola_id=current_user.escola_id,
        aluno_id=aluno_id,
        estado="arquivado",
        motivo=request.form.get("motivo", ""),
    )

    flash(
        resultado["mensagem"],
        "success" if resultado["sucesso"] else "danger",
    )

    if resultado["sucesso"]:
        return redirect(
            url_for("alunos.listar")
        )

    return redirect(
        url_for("alunos.detalhe", aluno_id=aluno_id)
    )
