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
from app.extensions import db
from app.models import (
    AnoLetivo,
    Funcionario,
)
from app.services import (
    EstruturaAcademicaService,
)
from app.turmas import turmas_bp


def _dados_turma_vazios():
    return {
        "ano_letivo_id": "",
        "classe_id": "",
        "codigo": "",
        "nome": "",
        "descricao": "",
        "turno": "",
        "sala": "",
        "capacidade": "",
        "diretor_turma_id": "",
        "ordem": "0",
    }


def _dados_turma_post():
    dados = _dados_turma_vazios()

    for chave in dados:
        dados[chave] = request.form.get(
            chave,
            dados[chave],
        )

    return dados


def _dados_turma_existente(
    turma,
):
    return {
        "ano_letivo_id": (
            turma.ano_letivo_id
            or ""
        ),
        "classe_id": (
            turma.classe_id
            or ""
        ),
        "codigo": (
            turma.codigo
            or ""
        ),
        "nome": (
            turma.nome
            or ""
        ),
        "descricao": (
            turma.descricao
            or ""
        ),
        "turno": (
            turma.turno
            or ""
        ),
        "sala": (
            turma.sala
            or ""
        ),
        "capacidade": (
            turma.capacidade
            if turma.capacidade is not None
            else ""
        ),
        "diretor_turma_id": (
            turma.diretor_turma_id
            or ""
        ),
        "ordem": (
            turma.ordem
            if turma.ordem is not None
            else 0
        ),
    }


def _listar_anos_letivos(
    escola_id,
):
    return (
        db.session.execute(
            db.select(
                AnoLetivo
            )
            .where(
                AnoLetivo.escola_id
                == escola_id
            )
            .order_by(
                AnoLetivo.id.desc()
            )
        )
        .scalars()
        .all()
    )


def _listar_diretores_turma(
    escola_id,
):
    return (
        db.session.execute(
            db.select(
                Funcionario
            )
            .where(
                Funcionario.escola_id
                == escola_id,
                Funcionario.estado
                == "ativo",
            )
            .order_by(
                Funcionario.nome_completo.asc()
            )
        )
        .scalars()
        .all()
    )


@turmas_bp.route("/")
@login_required
@utilizador_escolar_required
@permissao_required(
    "TURMAS_VER"
)
def listar():
    escola_id = current_user.escola_id

    filtros = {
        "ano_letivo_id": request.args.get(
            "ano_letivo_id",
            "",
        ),
        "classe_id": request.args.get(
            "classe_id",
            "",
        ),
        "estado": request.args.get(
            "estado",
            "",
        ),
    }

    turmas = (
        EstruturaAcademicaService
        .listar_turmas(
            escola_id=escola_id,
            ano_letivo_id=(
                filtros[
                    "ano_letivo_id"
                ]
            ),
            classe_id=(
                filtros[
                    "classe_id"
                ]
            ),
            estado=(
                filtros[
                    "estado"
                ]
            ),
        )
    )

    return render_template(
        "turmas/listar.html",
        escola=current_user.escola,
        turmas=turmas,
        anos_letivos=(
            _listar_anos_letivos(
                escola_id
            )
        ),
        classes=(
            EstruturaAcademicaService
            .listar_classes(
                escola_id=escola_id,
                apenas_ativas=False,
            )
        ),
        filtros=filtros,
    )


@turmas_bp.route(
    "/nova",
    methods=[
        "GET",
        "POST",
    ],
)
@login_required
@utilizador_escolar_required
@permissao_required(
    "TURMAS_CRIAR"
)
def nova():
    escola = current_user.escola
    dados = _dados_turma_vazios()

    if request.method == "POST":
        dados = _dados_turma_post()

        resultado = (
            EstruturaAcademicaService
            .criar_turma(
                escola_id=escola.id,
                utilizador=current_user,
                dados=dados,
            )
        )

        flash(
            resultado[
                "mensagem"
            ],
            (
                "success"
                if resultado[
                    "sucesso"
                ]
                else "danger"
            ),
        )

        if resultado[
            "sucesso"
        ]:
            return redirect(
                url_for(
                    "turmas.listar"
                )
            )

    return render_template(
        "turmas/nova.html",
        escola=escola,
        dados=dados,
        anos_letivos=(
            _listar_anos_letivos(
                escola.id
            )
        ),
        classes=(
            EstruturaAcademicaService
            .listar_classes(
                escola_id=escola.id,
            )
        ),
        diretores_turma=(
            _listar_diretores_turma(
                escola.id
            )
        ),
    )


@turmas_bp.route(
    "/<int:turma_id>/editar",
    methods=[
        "GET",
        "POST",
    ],
)
@login_required
@utilizador_escolar_required
@permissao_required(
    "TURMAS_EDITAR"
)
def editar(
    turma_id,
):
    escola = current_user.escola

    turma = (
        EstruturaAcademicaService
        .obter_turma(
            escola_id=escola.id,
            turma_id=turma_id,
        )
    )

    if turma is None:
        abort(404)

    dados = (
        _dados_turma_existente(
            turma
        )
    )

    if request.method == "POST":
        dados = _dados_turma_post()

        resultado = (
            EstruturaAcademicaService
            .atualizar_turma(
                escola_id=escola.id,
                turma_id=turma.id,
                utilizador=current_user,
                dados=dados,
            )
        )

        flash(
            resultado[
                "mensagem"
            ],
            (
                "success"
                if resultado[
                    "sucesso"
                ]
                else "danger"
            ),
        )

        if resultado[
            "sucesso"
        ]:
            return redirect(
                url_for(
                    "turmas.listar"
                )
            )

    return render_template(
        "turmas/editar.html",
        escola=escola,
        turma=turma,
        dados=dados,
        anos_letivos=(
            _listar_anos_letivos(
                escola.id
            )
        ),
        classes=(
            EstruturaAcademicaService
            .listar_classes(
                escola_id=escola.id,
            )
        ),
        diretores_turma=(
            _listar_diretores_turma(
                escola.id
            )
        ),
    )


@turmas_bp.route(
    "/<int:turma_id>/ativar",
    methods=["POST"],
)
@login_required
@utilizador_escolar_required
@permissao_required(
    "TURMAS_ATIVAR"
)
def ativar(
    turma_id,
):
    resultado = (
        EstruturaAcademicaService
        .alterar_estado_turma(
            escola_id=current_user.escola_id,
            turma_id=turma_id,
            estado="ativo",
        )
    )

    flash(
        resultado[
            "mensagem"
        ],
        (
            "success"
            if resultado[
                "sucesso"
            ]
            else "danger"
        ),
    )

    return redirect(
        url_for(
            "turmas.listar"
        )
    )


@turmas_bp.route(
    "/<int:turma_id>/desativar",
    methods=["POST"],
)
@login_required
@utilizador_escolar_required
@permissao_required(
    "TURMAS_DESATIVAR"
)
def desativar(
    turma_id,
):
    resultado = (
        EstruturaAcademicaService
        .alterar_estado_turma(
            escola_id=current_user.escola_id,
            turma_id=turma_id,
            estado="inativo",
        )
    )

    flash(
        resultado[
            "mensagem"
        ],
        (
            "success"
            if resultado[
                "sucesso"
            ]
            else "danger"
        ),
    )

    return redirect(
        url_for(
            "turmas.listar"
        )
    )


@turmas_bp.route(
    "/<int:turma_id>/arquivar",
    methods=["POST"],
)
@login_required
@utilizador_escolar_required
@permissao_required(
    "TURMAS_ARQUIVAR"
)
def arquivar(
    turma_id,
):
    resultado = (
        EstruturaAcademicaService
        .alterar_estado_turma(
            escola_id=current_user.escola_id,
            turma_id=turma_id,
            estado="arquivado",
        )
    )

    flash(
        resultado[
            "mensagem"
        ],
        (
            "success"
            if resultado[
                "sucesso"
            ]
            else "danger"
        ),
    )

    return redirect(
        url_for(
            "turmas.listar"
        )
    )
