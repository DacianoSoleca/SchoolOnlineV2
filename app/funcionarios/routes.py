from flask import (
    abort,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from flask_login import (
    current_user,
    login_required,
)

from app.decorators import (
    utilizador_escolar_required,
    permissao_required,
)
from app.extensions import db
from app.funcionarios import funcionarios_bp
from app.models import Departamento
from app.services import (
    EstruturaOrganizacionalService,
    FuncionarioService,
    GestaoFuncionariosService,
    LocalizacaoService,
)


def _dados_funcionario_vazios():
    return {
        "nome": "",
        "sobrenome": "",
        "tipo_documento": "BI",
        "numero_documento": "",
        "nif": "",
        "numero_seguranca_social": "",
        "data_nascimento": "",
        "sexo": "",
        "estado_civil": "",
        "nacionalidade": "Angolana",
        "naturalidade": "",
        "email": "",
        "telefone": "",
        "telefone_alternativo": "",
        "contacto_emergencia_nome": "",
        "contacto_emergencia_parentesco": "",
        "contacto_emergencia_telefone": "",
        "pais": "Angola",
        "provincia_id": "",
        "municipio_id": "",
        "endereco": "",
        "categoria_profissional": "",
        "especialidade": "",
        "habilitacao_academica": "",
        "instituicao_formacao": "",
        "ano_conclusao_formacao": "",
        "observacoes": "",
    }


def _dados_vinculo_vazios():
    return {
        "departamento_id": "",
        "cargo_id": "",
        "funcao_id": "",
        "tipo_vinculo": "contrato",
        "numero_contrato": "",
        "data_admissao": "",
        "data_inicio": "",
        "data_fim": "",
        "periodo_experimental_ate": "",
        "regime_trabalho": "tempo_integral",
        "carga_horaria_semanal": "",
        "salario_base": "",
        "moeda": "AOA",
        "observacoes_vinculo": "",
    }


def _copiar_dados_post():
    dados_funcionario = _dados_funcionario_vazios()
    dados_vinculo = _dados_vinculo_vazios()

    for chave in dados_funcionario:
        dados_funcionario[chave] = request.form.get(
            chave,
            dados_funcionario[chave],
        )

    for chave in dados_vinculo:
        dados_vinculo[chave] = request.form.get(
            chave,
            dados_vinculo[chave],
        )

    return dados_funcionario, dados_vinculo



def _valor_data(valor):
    if valor is None:
        return ""

    try:
        return valor.isoformat()
    except AttributeError:
        return str(valor)


def _dados_funcionario_existente(
    funcionario,
):
    return {
        "nome": funcionario.nome or "",
        "sobrenome": funcionario.sobrenome or "",
        "tipo_documento": funcionario.tipo_documento or "BI",
        "numero_documento": funcionario.numero_documento or "",
        "nif": funcionario.nif or "",
        "numero_seguranca_social": (
            funcionario.numero_seguranca_social or ""
        ),
        "data_nascimento": _valor_data(
            funcionario.data_nascimento
        ),
        "sexo": funcionario.sexo or "",
        "estado_civil": funcionario.estado_civil or "",
        "nacionalidade": funcionario.nacionalidade or "Angolana",
        "naturalidade": funcionario.naturalidade or "",
        "email": funcionario.email or "",
        "telefone": funcionario.telefone or "",
        "telefone_alternativo": (
            funcionario.telefone_alternativo or ""
        ),
        "contacto_emergencia_nome": (
            funcionario.contacto_emergencia_nome or ""
        ),
        "contacto_emergencia_parentesco": (
            funcionario.contacto_emergencia_parentesco or ""
        ),
        "contacto_emergencia_telefone": (
            funcionario.contacto_emergencia_telefone or ""
        ),
        "pais": funcionario.pais or "Angola",
        "provincia_id": funcionario.provincia_id or "",
        "municipio_id": funcionario.municipio_id or "",
        "endereco": funcionario.endereco or "",
        "categoria_profissional": (
            funcionario.categoria_profissional or ""
        ),
        "especialidade": funcionario.especialidade or "",
        "habilitacao_academica": (
            funcionario.habilitacao_academica or ""
        ),
        "instituicao_formacao": (
            funcionario.instituicao_formacao or ""
        ),
        "ano_conclusao_formacao": (
            funcionario.ano_conclusao_formacao or ""
        ),
        "observacoes": funcionario.observacoes or "",
    }


def _dados_vinculo_existente(
    vinculo,
):
    if vinculo is None:
        return _dados_vinculo_vazios()

    return {
        "departamento_id": vinculo.departamento_id or "",
        "cargo_id": vinculo.cargo_id or "",
        "funcao_id": vinculo.funcao_id or "",
        "tipo_vinculo": vinculo.tipo_vinculo or "contrato",
        "numero_contrato": vinculo.numero_contrato or "",
        "data_admissao": _valor_data(
            vinculo.data_admissao
        ),
        "data_inicio": _valor_data(
            vinculo.data_inicio
        ),
        "data_fim": _valor_data(
            vinculo.data_fim
        ),
        "periodo_experimental_ate": _valor_data(
            vinculo.periodo_experimental_ate
        ),
        "regime_trabalho": (
            vinculo.regime_trabalho or "tempo_integral"
        ),
        "carga_horaria_semanal": (
            vinculo.carga_horaria_semanal
            if vinculo.carga_horaria_semanal is not None
            else ""
        ),
        "salario_base": (
            vinculo.salario_base
            if vinculo.salario_base is not None
            else ""
        ),
        "moeda": vinculo.moeda or "AOA",
        "observacoes_vinculo": vinculo.observacoes or "",
    }


@funcionarios_bp.route("/")
@login_required
@utilizador_escolar_required
@permissao_required(
    "FUNCIONARIOS_VER"
)
def listar():
    escola_id = current_user.escola_id

    filtros = {
        "pesquisa": request.args.get("q", ""),
        "departamento_id": request.args.get("departamento_id", ""),
        "estado": request.args.get("estado", ""),
        "acesso": request.args.get("acesso", ""),
    }

    funcionarios = GestaoFuncionariosService.listar(
        escola_id=escola_id,
        pesquisa=filtros["pesquisa"],
        departamento_id=filtros["departamento_id"],
        estado=filtros["estado"],
        acesso=filtros["acesso"],
    )

    return render_template(
        "funcionarios/listar.html",
        escola=current_user.escola,
        funcionarios=funcionarios,
        departamentos=GestaoFuncionariosService.listar_departamentos(escola_id),
        resumo=GestaoFuncionariosService.obter_resumo(escola_id),
        filtros=filtros,
    )


@funcionarios_bp.route(
    "/novo",
    methods=["GET", "POST"],
)
@login_required
@utilizador_escolar_required
@permissao_required(
    "FUNCIONARIOS_CRIAR"
)
def novo():
    escola = current_user.escola

    dados_funcionario = _dados_funcionario_vazios()
    dados_vinculo = _dados_vinculo_vazios()
    criar_acesso = False
    perfil_id = ""
    credenciais = None

    departamentos = FuncionarioService.listar_departamentos(escola.id)

    if not departamentos:
        resultado_estrutura = EstruturaOrganizacionalService.criar_catalogo_inicial(
            escola=escola,
            utilizador=current_user,
        )
        if not resultado_estrutura["sucesso"]:
            flash(resultado_estrutura["mensagem"], "danger")
            return redirect(url_for("funcionarios.listar"))
        departamentos = FuncionarioService.listar_departamentos(escola.id)

    resultado_provincias = LocalizacaoService.listar_provincias_ativas()
    provincias = (
        resultado_provincias["provincias"]
        if resultado_provincias["sucesso"]
        else []
    )
    perfis = FuncionarioService.listar_perfis_escola(escola.id)

    if request.method == "POST":
        dados_funcionario, dados_vinculo = _copiar_dados_post()
        criar_acesso = request.form.get("criar_acesso") == "1"
        perfil_id = request.form.get("perfil_id", "")

        if (
            criar_acesso
            and not current_user.possui_permissao(
                "FUNCIONARIOS_GERIR_ACESSO"
            )
        ):
            abort(403)

        if (
            criar_acesso
            and not current_user.possui_permissao(
                "FUNCIONARIOS_GERIR_PERFIL"
            )
        ):
            abort(403)

        resultado = FuncionarioService.criar(
            escola=escola,
            utilizador=current_user,
            dados_funcionario=dados_funcionario,
            dados_vinculo=dados_vinculo,
            criar_acesso=criar_acesso,
            perfil_id=perfil_id,
        )

        if not resultado["sucesso"]:
            flash(resultado["mensagem"], "danger")
        else:
            flash(resultado["mensagem"], "success")

            if resultado.get("criou_acesso"):
                funcionario = resultado["funcionario"]
                utilizador = resultado.get("utilizador")
                vinculo = resultado.get("vinculo")

                credenciais = {
                    "funcionario_id": funcionario.id,
                    "codigo_funcionario": funcionario.codigo,
                    "nome": funcionario.nome_completo,
                    "username": resultado["username"],
                    "password": resultado["password_provisoria"],
                    "email": funcionario.email or "",
                    "telefone": funcionario.telefone or "",
                    "perfil": (
                        utilizador.perfil.nome
                        if utilizador and utilizador.perfil
                        else ""
                    ),
                    "departamento": (
                        vinculo.departamento.nome
                        if vinculo and vinculo.departamento
                        else ""
                    ),
                    "cargo": (
                        vinculo.cargo.nome
                        if vinculo and vinculo.cargo
                        else ""
                    ),
                    "funcao": (
                        vinculo.funcao.nome
                        if vinculo and vinculo.funcao
                        else ""
                    ),
                }
                session["credenciais_funcionario"] = credenciais
                return redirect(url_for("funcionarios.credenciais"))

            return redirect(
                url_for(
                    "funcionarios.detalhe",
                    funcionario_id=resultado["funcionario_id"],
                )
            )

    municipios = []
    cargos = []
    funcoes = []

    provincia_id = FuncionarioService.converter_inteiro(
        dados_funcionario.get("provincia_id")
    )
    if provincia_id:
        resultado_municipios = LocalizacaoService.listar_municipios_provincia(
            provincia_id
        )
        if resultado_municipios["sucesso"]:
            municipios = resultado_municipios["municipios"]

    departamento_id = FuncionarioService.converter_inteiro(
        dados_vinculo.get("departamento_id")
    )
    if departamento_id:
        cargos = FuncionarioService.listar_cargos(
            escola.id,
            departamento_id=departamento_id,
        )
        funcoes = FuncionarioService.listar_funcoes(
            escola.id,
            departamento_id=departamento_id,
        )

    return render_template(
        "funcionarios/novo.html",
        escola=escola,
        dados_funcionario=dados_funcionario,
        dados_vinculo=dados_vinculo,
        criar_acesso=criar_acesso,
        perfil_id=perfil_id,
        provincias=provincias,
        municipios=municipios,
        departamentos=departamentos,
        cargos=cargos,
        funcoes=funcoes,
        perfis=perfis,
        credenciais=credenciais,
    )


@funcionarios_bp.route(
    "/<int:funcionario_id>"
)
@login_required
@utilizador_escolar_required
@permissao_required(
    "FUNCIONARIOS_VER"
)
def detalhe(
    funcionario_id,
):

    funcionario = (
        GestaoFuncionariosService
        .obter(
            escola_id=current_user.escola_id,
            funcionario_id=funcionario_id,
        )
    )

    if funcionario is None:
        abort(404)

    ultimo_vinculo = (
        GestaoFuncionariosService
        .obter_ultimo_vinculo_encerrado(
            escola_id=current_user.escola_id,
            funcionario_id=funcionario.id,
        )
    )

    return render_template(
        "funcionarios/detalhe.html",
        escola=current_user.escola,
        funcionario=funcionario,
        vinculo=funcionario.vinculo_atual,
        ultimo_vinculo=ultimo_vinculo,
    )

@funcionarios_bp.route(
    "/<int:funcionario_id>/editar",
    methods=[
        "GET",
        "POST",
    ],
)
@login_required
@utilizador_escolar_required
@permissao_required(
    "FUNCIONARIOS_EDITAR"
)
def editar(
    funcionario_id,
):
    escola = current_user.escola

    funcionario = (
        GestaoFuncionariosService
        .obter(
            escola_id=escola.id,
            funcionario_id=funcionario_id,
        )
    )

    if funcionario is None:
        abort(404)

    if funcionario.estado == "arquivado":
        flash(
            (
                "Um funcionário arquivado "
                "não pode ser editado."
            ),
            "warning",
        )
        return redirect(
            url_for(
                "funcionarios.detalhe",
                funcionario_id=funcionario.id,
            )
        )

    vinculo = funcionario.vinculo_atual

    dados_funcionario = (
        _dados_funcionario_existente(
            funcionario
        )
    )
    dados_vinculo = (
        _dados_vinculo_existente(
            vinculo
        )
    )

    if request.method == "POST":
        (
            dados_funcionario,
            dados_vinculo,
        ) = _copiar_dados_post()

        resultado = (
            GestaoFuncionariosService
            .atualizar(
                escola_id=escola.id,
                funcionario_id=funcionario.id,
                utilizador_atual=current_user,
                dados_funcionario=dados_funcionario,
                dados_vinculo=dados_vinculo,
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
                    "funcionarios.detalhe",
                    funcionario_id=funcionario.id,
                )
            )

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
        FuncionarioService
        .converter_inteiro(
            dados_funcionario.get(
                "provincia_id"
            )
        )
    )

    if provincia_id:
        resultado_municipios = (
            LocalizacaoService
            .listar_municipios_provincia(
                provincia_id
            )
        )

        if resultado_municipios["sucesso"]:
            municipios = (
                resultado_municipios[
                    "municipios"
                ]
            )

    departamentos = (
        FuncionarioService
        .listar_departamentos(
            escola.id
        )
    )

    cargos = []
    funcoes = []

    departamento_id = (
        FuncionarioService
        .converter_inteiro(
            dados_vinculo.get(
                "departamento_id"
            )
        )
    )

    if departamento_id:
        cargos = (
            FuncionarioService
            .listar_cargos(
                escola.id,
                departamento_id=departamento_id,
            )
        )

        funcoes = (
            FuncionarioService
            .listar_funcoes(
                escola.id,
                departamento_id=departamento_id,
            )
        )

    return render_template(
        "funcionarios/editar.html",
        escola=escola,
        funcionario=funcionario,
        vinculo=funcionario.vinculo_atual,
        dados_funcionario=dados_funcionario,
        dados_vinculo=dados_vinculo,
        provincias=provincias,
        municipios=municipios,
        departamentos=departamentos,
        cargos=cargos,
        funcoes=funcoes,
    )


@funcionarios_bp.route(
    "/<int:funcionario_id>/ativar",
    methods=["POST"],
)
@login_required
@utilizador_escolar_required
@permissao_required(
    "FUNCIONARIOS_ATIVAR"
)
def ativar(
    funcionario_id,
):
    resultado = (
        GestaoFuncionariosService
        .ativar(
            escola_id=current_user.escola_id,
            funcionario_id=funcionario_id,
            utilizador_atual=current_user,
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
            "funcionarios.detalhe",
            funcionario_id=funcionario_id,
        )
    )


@funcionarios_bp.route(
    "/<int:funcionario_id>/desativar",
    methods=["POST"],
)
@login_required
@utilizador_escolar_required
@permissao_required(
    "FUNCIONARIOS_DESATIVAR"
)
def desativar(
    funcionario_id,
):
    resultado = (
        GestaoFuncionariosService
        .desativar(
            escola_id=current_user.escola_id,
            funcionario_id=funcionario_id,
            utilizador_atual=current_user,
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
            "funcionarios.detalhe",
            funcionario_id=funcionario_id,
        )
    )


@funcionarios_bp.route(
    "/<int:funcionario_id>/eliminar",
    methods=["POST"],
)
@login_required
@utilizador_escolar_required
@permissao_required(
    "FUNCIONARIOS_ELIMINAR"
)
def eliminar(
    funcionario_id,
):
    resultado = (
        GestaoFuncionariosService
        .arquivar(
            escola_id=current_user.escola_id,
            funcionario_id=funcionario_id,
            utilizador_atual=current_user,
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

    if resultado["sucesso"]:
        return redirect(
            url_for(
                "funcionarios.listar"
            )
        )

    return redirect(
        url_for(
            "funcionarios.detalhe",
            funcionario_id=funcionario_id,
        )
    )

@funcionarios_bp.route(
    "/<int:funcionario_id>/restaurar",
    methods=["POST"],
)
@login_required
@utilizador_escolar_required
@permissao_required(
    "FUNCIONARIOS_RESTAURAR"
)
def restaurar(
    funcionario_id,
):
    resultado = (
        GestaoFuncionariosService
        .restaurar(
            escola_id=current_user.escola_id,
            funcionario_id=funcionario_id,
            utilizador_atual=current_user,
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
            "funcionarios.detalhe",
            funcionario_id=funcionario_id,
        )
    )

@funcionarios_bp.route(
    "/<int:funcionario_id>/reativar-vinculo",
    methods=["POST"],
)
@login_required
@utilizador_escolar_required
@permissao_required(
    "FUNCIONARIOS_EDITAR"
)
def reativar_vinculo(
    funcionario_id,
):

    funcionario = (
        GestaoFuncionariosService
        .obter(
            escola_id=current_user.escola_id,
            funcionario_id=funcionario_id,
        )
    )

    if funcionario is None:
        abort(404)

    if funcionario.estado == "arquivado":

        flash(
            (
                "Restaure primeiro o funcionário "
                "antes de reativar o vínculo."
            ),
            "warning",
        )

        return redirect(
            url_for(
                "funcionarios.detalhe",
                funcionario_id=funcionario.id,
            )
        )

    if funcionario.vinculo_atual is not None:

        flash(
            (
                "O funcionário já possui um "
                "vínculo profissional ativo."
            ),
            "warning",
        )

        return redirect(
            url_for(
                "funcionarios.detalhe",
                funcionario_id=funcionario.id,
            )
        )

    data_inicio = (
        request.form.get(
            "data_inicio",
            "",
        )
        .strip()
    )

    resultado = (
        GestaoFuncionariosService
        .reativar_ultimo_vinculo(
            escola_id=current_user.escola_id,
            funcionario_id=funcionario.id,
            utilizador_atual=current_user,
            data_inicio=data_inicio,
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
            "funcionarios.detalhe",
            funcionario_id=funcionario.id,
        )
    )

@funcionarios_bp.route(
    "/<int:funcionario_id>/vinculos/novo",
    methods=[
        "GET",
        "POST",
    ],
)
@login_required
@utilizador_escolar_required
@permissao_required(
    "FUNCIONARIOS_EDITAR"
)
def novo_vinculo(
    funcionario_id,
):

    escola = current_user.escola

    funcionario = (
        GestaoFuncionariosService
        .obter(
            escola_id=escola.id,
            funcionario_id=funcionario_id,
        )
    )

    if funcionario is None:
        abort(404)

    if funcionario.estado == "arquivado":

        flash(
            (
                "Restaure primeiro o funcionário "
                "antes de criar um novo vínculo."
            ),
            "warning",
        )

        return redirect(
            url_for(
                "funcionarios.detalhe",
                funcionario_id=funcionario.id,
            )
        )

    if funcionario.vinculo_atual is not None:

        flash(
            (
                "O funcionário já possui "
                "um vínculo profissional ativo."
            ),
            "warning",
        )

        return redirect(
            url_for(
                "funcionarios.detalhe",
                funcionario_id=funcionario.id,
            )
        )

    vinculo_suspenso = next(
        (
            vinculo
            for vinculo
            in funcionario.vinculos
            if vinculo.estado == "suspenso"
        ),
        None,
    )

    if vinculo_suspenso is not None:

        flash(
            (
                "O funcionário possui um vínculo "
                "profissional suspenso. "
                "Use a ativação normal."
            ),
            "warning",
        )

        return redirect(
            url_for(
                "funcionarios.detalhe",
                funcionario_id=funcionario.id,
            )
        )

    dados_vinculo = {
        "departamento_id": "",
        "cargo_id": "",
        "funcao_id": "",
        "tipo_vinculo": "contrato",
        "numero_contrato": "",
        "data_admissao": "",
        "data_inicio": "",
        "data_fim": "",
        "periodo_experimental_ate": "",
        "regime_trabalho": "tempo_integral",
        "carga_horaria_semanal": "",
        "salario_base": "",
        "moeda": "AOA",
        "observacoes_vinculo": "",
    }

    if request.method == "POST":

        dados_vinculo = {
            "departamento_id": request.form.get(
                "departamento_id",
                "",
            ),
            "cargo_id": request.form.get(
                "cargo_id",
                "",
            ),
            "funcao_id": request.form.get(
                "funcao_id",
                "",
            ),
            "tipo_vinculo": request.form.get(
                "tipo_vinculo",
                "contrato",
            ),
            "numero_contrato": request.form.get(
                "numero_contrato",
                "",
            ),
            "data_admissao": request.form.get(
                "data_admissao",
                "",
            ),
            "data_inicio": request.form.get(
                "data_inicio",
                "",
            ),
            "data_fim": request.form.get(
                "data_fim",
                "",
            ),
            "periodo_experimental_ate": request.form.get(
                "periodo_experimental_ate",
                "",
            ),
            "regime_trabalho": request.form.get(
                "regime_trabalho",
                "",
            ),
            "carga_horaria_semanal": request.form.get(
                "carga_horaria_semanal",
                "",
            ),
            "salario_base": request.form.get(
                "salario_base",
                "",
            ),
            "moeda": request.form.get(
                "moeda",
                "AOA",
            ),
            "observacoes_vinculo": request.form.get(
                "observacoes_vinculo",
                "",
            ),
        }

        resultado = (
            GestaoFuncionariosService
            .criar_novo_vinculo(
                escola_id=escola.id,
                funcionario_id=funcionario.id,
                utilizador_atual=current_user,
                dados=dados_vinculo,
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
                    "funcionarios.detalhe",
                    funcionario_id=funcionario.id,
                )
            )

    departamentos = (
        FuncionarioService
        .listar_departamentos(
            escola.id
        )
    )

    cargos = []
    funcoes = []

    departamento_id = (
        FuncionarioService
        .converter_inteiro(
            dados_vinculo.get(
                "departamento_id"
            )
        )
    )

    if departamento_id:

        cargos = (
            FuncionarioService
            .listar_cargos(
                escola.id,
                departamento_id=departamento_id,
            )
        )

        funcoes = (
            FuncionarioService
            .listar_funcoes(
                escola.id,
                departamento_id=departamento_id,
            )
        )

    return render_template(
        "funcionarios/novo_vinculo.html",
        escola=escola,
        funcionario=funcionario,
        dados_vinculo=dados_vinculo,
        departamentos=departamentos,
        cargos=cargos,
        funcoes=funcoes,
    )

@funcionarios_bp.route("/credenciais")
@login_required
@utilizador_escolar_required
@permissao_required(
    "FUNCIONARIOS_GERIR_ACESSO"
)
def credenciais():
    credenciais = session.get("credenciais_funcionario")

    if not credenciais:
        flash(
            "Não existem credenciais provisórias disponíveis para impressão.",
            "warning",
        )
        return redirect(url_for("funcionarios.listar"))

    return render_template(
        "onboarding/credenciais_funcionario.html",
        escola=current_user.escola,
        credenciais=credenciais,
    )


@funcionarios_bp.route("/credenciais/fechar", methods=["POST"])
@login_required
@utilizador_escolar_required
@permissao_required(
    "FUNCIONARIOS_GERIR_ACESSO"
)
def fechar_credenciais():
    session.pop("credenciais_funcionario", None)
    return redirect(url_for("funcionarios.listar"))


@funcionarios_bp.route("/api/estrutura/cargos")
@login_required
@utilizador_escolar_required
def api_cargos():
    departamento_id = request.args.get("departamento_id", type=int)

    if not departamento_id:
        return jsonify({"sucesso": True, "dados": []})

    departamento = db.session.get(Departamento, departamento_id)
    if (
        departamento is None
        or departamento.escola_id != current_user.escola_id
        or departamento.estado != "ativo"
    ):
        return jsonify(
            {
                "sucesso": False,
                "dados": [],
                "mensagem": "Departamento inválido.",
            }
        ), 400

    cargos = FuncionarioService.listar_cargos(
        current_user.escola_id,
        departamento_id=departamento_id,
    )

    return jsonify(
        {
            "sucesso": True,
            "dados": [
                {"id": cargo.id, "codigo": cargo.codigo, "nome": cargo.nome}
                for cargo in cargos
            ],
        }
    )


@funcionarios_bp.route("/api/estrutura/funcoes")
@login_required
@utilizador_escolar_required
def api_funcoes():
    departamento_id = request.args.get("departamento_id", type=int)

    if not departamento_id:
        return jsonify({"sucesso": True, "dados": []})

    departamento = db.session.get(Departamento, departamento_id)
    if (
        departamento is None
        or departamento.escola_id != current_user.escola_id
        or departamento.estado != "ativo"
    ):
        return jsonify(
            {
                "sucesso": False,
                "dados": [],
                "mensagem": "Departamento inválido.",
            }
        ), 400

    funcoes = FuncionarioService.listar_funcoes(
        current_user.escola_id,
        departamento_id=departamento_id,
    )

    return jsonify(
        {
            "sucesso": True,
            "dados": [
                {"id": funcao.id, "codigo": funcao.codigo, "nome": funcao.nome}
                for funcao in funcoes
            ],
        }
    )


@funcionarios_bp.route("/api/estrutura/perfil-sugerido")
@login_required
@utilizador_escolar_required
def api_perfil_sugerido():
    resultado = FuncionarioService.sugerir_perfil_acesso(
        escola_id=current_user.escola_id,
        cargo_id=request.args.get("cargo_id", type=int),
        funcao_id=request.args.get("funcao_id", type=int),
    )

    return jsonify(
        {
            "sucesso": True,
            "perfil_id": resultado.get("perfil_id"),
            "perfil_codigo": resultado.get("perfil_codigo"),
            "perfil_nome": resultado.get("perfil_nome"),
            "origem": resultado.get("origem"),
        }
    )