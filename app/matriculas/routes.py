from flask import abort, flash, jsonify, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from app.decorators import permissao_required, utilizador_escolar_required
from app.extensions import db
from app.matriculas import matriculas_bp
from app.models import Aluno, AnoLetivo, Classe, ServicoEscola, Turma
from app.services import MatriculaService
from app.services.acesso_aluno_service import AcessoAlunoService


def _listar_alunos(escola_id):
    return (
        db.session.execute(
            db.select(Aluno)
            .where(
                Aluno.escola_id == escola_id,
                Aluno.estado == "ativo",
            )
            .order_by(Aluno.nome_completo.asc())
        )
        .scalars()
        .all()
    )


def _listar_anos(escola_id):
    return (
        db.session.execute(
            db.select(AnoLetivo)
            .where(AnoLetivo.escola_id == escola_id)
            .order_by(AnoLetivo.id.desc())
        )
        .scalars()
        .all()
    )


def _listar_classes(escola_id):
    return (
        db.session.execute(
            db.select(Classe)
            .where(
                Classe.escola_id == escola_id,
                Classe.estado == "ativo",
            )
            .order_by(
                Classe.ordem.asc(),
                Classe.nome.asc(),
            )
        )
        .scalars()
        .all()
    )


def _listar_servicos(escola_id):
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


def _dados_vazios():
    return {
        "aluno_id": "",
        "ano_letivo_id": "",
        "classe_id": "",
        "turma_id": "",
        "data_matricula": "",
        "data_inicio": "",
        "tipo": "matricula",
        "origem": "",
        "observacoes": "",
        "servicos_ids": [],
        "incluir_servicos_obrigatorios": True,
        "primeiro_vencimento": "",
        "periodo_inicio": "",
        "periodo_fim": "",
        "quantidade_parcelas": "",
    }


def _dados_post():
    dados = _dados_vazios()

    for chave in [
        "aluno_id",
        "ano_letivo_id",
        "classe_id",
        "turma_id",
        "data_matricula",
        "data_inicio",
        "tipo",
        "origem",
        "observacoes",
        "primeiro_vencimento",
        "periodo_inicio",
        "periodo_fim",
        "quantidade_parcelas",
    ]:
        dados[chave] = request.form.get(
            chave,
            dados[chave],
        )

    dados["servicos_ids"] = request.form.getlist(
        "servicos_ids"
    )

    dados["incluir_servicos_obrigatorios"] = (
        request.form.get(
            "incluir_servicos_obrigatorios"
        )
        == "1"
    )

    return dados


@matriculas_bp.route("/")
@login_required
@utilizador_escolar_required
@permissao_required("MATRICULAS_VER")
def listar():
    escola_id = current_user.escola_id

    filtros = {
        "q": request.args.get("q", ""),
        "ano_letivo_id": request.args.get("ano_letivo_id", ""),
        "classe_id": request.args.get("classe_id", ""),
        "turma_id": request.args.get("turma_id", ""),
        "estado": request.args.get("estado", ""),
    }

    matriculas = MatriculaService.listar(
        escola_id=escola_id,
        pesquisa=filtros["q"],
        ano_letivo_id=filtros["ano_letivo_id"],
        classe_id=filtros["classe_id"],
        turma_id=filtros["turma_id"],
        estado=filtros["estado"],
    )

    return render_template(
        "matriculas/listar.html",
        escola=current_user.escola,
        matriculas=matriculas,
        resumo=MatriculaService.obter_resumo(
            escola_id=escola_id
        ),
        anos_letivos=_listar_anos(escola_id),
        classes=_listar_classes(escola_id),
        filtros=filtros,
    )


@matriculas_bp.route("/nova", methods=["GET", "POST"])
@login_required
@utilizador_escolar_required
@permissao_required("MATRICULAS_CRIAR")
def nova():
    escola_id = current_user.escola_id
    dados = _dados_vazios()

    aluno_id = request.args.get(
        "aluno_id",
        type=int,
    )

    if aluno_id:
        dados["aluno_id"] = str(
            aluno_id
        )

    if request.method == "POST":
        dados = _dados_post()

        resultado = MatriculaService.criar(
            escola_id=escola_id,
            utilizador=current_user,
            dados=dados,
        )

        if resultado["sucesso"]:
            matricula = resultado[
                "matricula"
            ]

            return render_template(
                "matriculas/comprovativo.html",
                escola=current_user.escola,
                matricula=matricula,
                aluno=matricula.aluno,
                acesso=resultado.get(
                    "acesso"
                ),
                username=resultado.get(
                    "username"
                ),
                password_provisoria=(
                    resultado.get(
                        "password_provisoria"
                    )
                ),
                criou_acesso=resultado.get(
                    "criou_acesso",
                    False,
                ),
                primeira_emissao=True,
            )

        flash(
            resultado["mensagem"],
            "danger",
        )

    return render_template(
        "matriculas/nova.html",
        escola=current_user.escola,
        dados=dados,
        alunos=_listar_alunos(escola_id),
        anos_letivos=_listar_anos(escola_id),
        classes=_listar_classes(escola_id),
        servicos=_listar_servicos(escola_id),
    )


@matriculas_bp.route("/<int:matricula_id>")
@login_required
@utilizador_escolar_required
@permissao_required("MATRICULAS_VER")
def detalhe(matricula_id):
    matricula = MatriculaService.obter(
        escola_id=current_user.escola_id,
        matricula_id=matricula_id,
    )

    if matricula is None:
        abort(404)

    historico = MatriculaService.obter_historico_aluno(
        escola_id=current_user.escola_id,
        aluno_id=matricula.aluno_id,
    )

    return render_template(
        "matriculas/detalhe.html",
        escola=current_user.escola,
        matricula=matricula,
        historico=historico,
    )


@matriculas_bp.route(
    "/<int:matricula_id>/garantir-acesso",
    methods=["POST"],
)
@login_required
@utilizador_escolar_required
@permissao_required("MATRICULAS_EDITAR")
def garantir_acesso(matricula_id):
    matricula = MatriculaService.obter(
        escola_id=current_user.escola_id,
        matricula_id=matricula_id,
    )

    if matricula is None:
        abort(404)

    resultado = AcessoAlunoService.provisionar(
        aluno=matricula.aluno,
        commit=True,
    )

    if not resultado["sucesso"]:
        flash(
            resultado["mensagem"],
            "danger",
        )

        return redirect(
            url_for(
                "matriculas.detalhe",
                matricula_id=matricula.id,
            )
        )

    if not resultado.get(
        "criou_acesso",
        False,
    ):
        flash(
            "O aluno já possui acesso ao sistema.",
            "success",
        )

        return redirect(
            url_for(
                "matriculas.detalhe",
                matricula_id=matricula.id,
            )
        )

    return render_template(
        "matriculas/comprovativo.html",
        escola=current_user.escola,
        matricula=matricula,
        aluno=matricula.aluno,
        acesso=resultado,
        username=resultado.get(
            "username"
        ),
        password_provisoria=resultado.get(
            "password_provisoria"
        ),
        criou_acesso=True,
        primeira_emissao=True,
    )


@matriculas_bp.route(
    "/<int:matricula_id>/sincronizar-financeiro",
    methods=["POST"],
)
@login_required
@utilizador_escolar_required
@permissao_required("MATRICULAS_EDITAR")
def sincronizar_financeiro(matricula_id):
    resultado = MatriculaService.sincronizar_financeiro(
        escola_id=current_user.escola_id,
        matricula_id=matricula_id,
        utilizador=current_user,
        primeiro_vencimento=request.form.get(
            "primeiro_vencimento"
        ),
        periodo_inicio=request.form.get(
            "periodo_inicio"
        ),
        periodo_fim=request.form.get(
            "periodo_fim"
        ),
        quantidade_parcelas=request.form.get(
            "quantidade_parcelas"
        ),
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
            "matriculas.detalhe",
            matricula_id=matricula_id,
        )
    )


@matriculas_bp.route(
    "/<int:matricula_id>/editar",
    methods=["GET", "POST"],
)
@login_required
@utilizador_escolar_required
@permissao_required("MATRICULAS_EDITAR")
def editar(matricula_id):
    matricula = MatriculaService.obter(
        escola_id=current_user.escola_id,
        matricula_id=matricula_id,
    )

    if matricula is None:
        abort(404)

    if matricula.estado != "ativa":
        flash(
            "Apenas matrículas ativas podem ser editadas.",
            "warning",
        )
        return redirect(
            url_for(
                "matriculas.detalhe",
                matricula_id=matricula.id,
            )
        )

    dados = {
        "ano_letivo_id": matricula.ano_letivo_id or "",
        "classe_id": matricula.classe_id or "",
        "turma_id": matricula.turma_id or "",
        "data_inicio": (
            matricula.data_inicio.isoformat()
            if matricula.data_inicio
            else ""
        ),
        "tipo": matricula.tipo or "matricula",
        "origem": matricula.origem or "",
        "observacoes": matricula.observacoes or "",
    }

    if request.method == "POST":
        dados = {
            "ano_letivo_id": request.form.get("ano_letivo_id", ""),
            "classe_id": request.form.get("classe_id", ""),
            "turma_id": request.form.get("turma_id", ""),
            "data_inicio": request.form.get("data_inicio", ""),
            "tipo": request.form.get("tipo", "matricula"),
            "origem": request.form.get("origem", ""),
            "observacoes": request.form.get("observacoes", ""),
        }

        resultado = MatriculaService.atualizar(
            escola_id=current_user.escola_id,
            matricula_id=matricula.id,
            utilizador=current_user,
            dados=dados,
        )

        flash(
            resultado["mensagem"],
            "success"
            if resultado["sucesso"]
            else "danger",
        )

        if resultado["sucesso"]:
            return redirect(
                url_for(
                    "matriculas.detalhe",
                    matricula_id=matricula.id,
                )
            )

    return render_template(
        "matriculas/editar.html",
        escola=current_user.escola,
        matricula=matricula,
        dados=dados,
        anos_letivos=_listar_anos(
            current_user.escola_id
        ),
        classes=_listar_classes(
            current_user.escola_id
        ),
    )


@matriculas_bp.route(
    "/<int:matricula_id>/transferir",
    methods=["POST"],
)
@login_required
@utilizador_escolar_required
@permissao_required("MATRICULAS_EDITAR")
def transferir(matricula_id):
    resultado = MatriculaService.transferir(
        escola_id=current_user.escola_id,
        matricula_id=matricula_id,
        classe_id=request.form.get("classe_id"),
        turma_id=request.form.get("turma_id"),
        observacoes=request.form.get("observacoes"),
    )

    flash(
        resultado["mensagem"],
        "success"
        if resultado["sucesso"]
        else "danger",
    )

    return redirect(
        url_for(
            "matriculas.detalhe",
            matricula_id=matricula_id,
        )
    )


@matriculas_bp.route(
    "/<int:matricula_id>/cancelar",
    methods=["POST"],
)
@login_required
@utilizador_escolar_required
@permissao_required("MATRICULAS_CANCELAR")
def cancelar(matricula_id):
    resultado = MatriculaService.cancelar(
        escola_id=current_user.escola_id,
        matricula_id=matricula_id,
        motivo=request.form.get("motivo", ""),
    )

    flash(
        resultado["mensagem"],
        "success"
        if resultado["sucesso"]
        else "danger",
    )

    return redirect(
        url_for(
            "matriculas.detalhe",
            matricula_id=matricula_id,
        )
    )


@matriculas_bp.route(
    "/<int:matricula_id>/concluir",
    methods=["POST"],
)
@login_required
@utilizador_escolar_required
@permissao_required("MATRICULAS_CONCLUIR")
def concluir(matricula_id):
    resultado = MatriculaService.concluir(
        escola_id=current_user.escola_id,
        matricula_id=matricula_id,
        situacao_academica=request.form.get(
            "situacao_academica",
            "concluido",
        ),
    )

    flash(
        resultado["mensagem"],
        "success"
        if resultado["sucesso"]
        else "danger",
    )

    return redirect(
        url_for(
            "matriculas.detalhe",
            matricula_id=matricula_id,
        )
    )


@matriculas_bp.route(
    "/<int:matricula_id>/reativar",
    methods=["POST"],
)
@login_required
@utilizador_escolar_required
@permissao_required("MATRICULAS_EDITAR")
def reativar(matricula_id):
    resultado = MatriculaService.reativar(
        escola_id=current_user.escola_id,
        matricula_id=matricula_id,
        utilizador=current_user,
    )

    flash(
        resultado["mensagem"],
        "success"
        if resultado["sucesso"]
        else "danger",
    )

    return redirect(
        url_for(
            "matriculas.detalhe",
            matricula_id=matricula_id,
        )
    )


@matriculas_bp.route("/api/turmas")
@login_required
@utilizador_escolar_required
def api_turmas():
    ano_letivo_id = request.args.get(
        "ano_letivo_id",
        type=int,
    )
    classe_id = request.args.get(
        "classe_id",
        type=int,
    )

    if not ano_letivo_id or not classe_id:
        return jsonify(
            {
                "sucesso": True,
                "dados": [],
            }
        )

    turmas = (
        db.session.execute(
            db.select(Turma)
            .where(
                Turma.escola_id
                == current_user.escola_id,
                Turma.ano_letivo_id
                == ano_letivo_id,
                Turma.classe_id
                == classe_id,
                Turma.estado
                == "ativo",
            )
            .order_by(
                Turma.nome.asc()
            )
        )
        .scalars()
        .all()
    )

    return jsonify(
        {
            "sucesso": True,
            "dados": [
                {
                    "id": turma.id,
                    "codigo": turma.codigo,
                    "nome": turma.nome,
                    "turno": turma.turno,
                    "capacidade": turma.capacidade,
                }
                for turma in turmas
            ],
        }
    )