from flask import abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from app.extensions import db

from app.academico import academico_bp
from app.academico.nucleo_service import NucleoAcademicoService
from app.decorators import permissao_required, utilizador_escolar_required
from app.services.motor_academico import MotorAcademico
from app.services.motor_horario_escolar import MotorHorarioEscolar
from app.services.motor_avaliacao_escolar import MotorAvaliacaoEscolar
from app.services.motor_medias_escolares import MotorMediasEscolares
from app.services.motor_frequencia_escolar import MotorFrequenciaEscolar
from app.services.motor_encerramento_academico import (
    MotorEncerramentoAcademico,
)
from app.services.motor_historico_academico import (
    MotorHistoricoAcademico,
)
from app.services.motor_regularidade_financeira import (
    MotorRegularidadeFinanceira,
)

def _flash_resultado(resultado):
    flash(resultado['mensagem'], 'success' if resultado['sucesso'] else 'danger')


@academico_bp.route('/nucleo')
@login_required
@utilizador_escolar_required
def nucleo_dashboard():
    escola_id = current_user.escola_id
    modo_professor = MotorAvaliacaoEscolar.e_professor(current_user)

    # O Professor pode entrar no seu painel académico sem receber
    # a permissão administrativa global ACADEMICO_VER.
    # Para qualquer outro perfil, mantemos a exigência normal.
    if (
        not modo_professor
        and not current_user.possui_permissao('ACADEMICO_VER')
    ):
        abort(403)

    if modo_professor:
        avaliacoes = MotorAvaliacaoEscolar.listar_avaliacoes(
            escola_id=escola_id,
            utilizador=current_user,
        )

        return render_template(
            'academico/nucleo/dashboard.html',
            escola=current_user.escola,
            modo_professor=True,
            totais={
                'subsistemas': 0,
                'ciclos': 0,
                'areas': 0,
                'cursos': 0,
                'disciplinas': 0,
                'ofertas': 0,
                'matrizes': 0,
                'turmas': 0,
                'horarios': 0,
                'avaliacoes': len(avaliacoes),
                'medias': 0,
            },
        )

    avaliacoes = MotorAvaliacaoEscolar.listar_avaliacoes(
        escola_id=escola_id
    )

    medias = MotorMediasEscolares.listar(
        escola_id=escola_id
    )

    horarios = MotorHorarioEscolar.listar_horarios(
        escola_id=escola_id
    )

    return render_template(
        'academico/nucleo/dashboard.html',
        escola=current_user.escola,
        modo_professor=False,
        totais={
            'subsistemas': len(
                NucleoAcademicoService.subsistemas(escola_id)
            ),
            'ciclos': len(
                NucleoAcademicoService.ciclos(escola_id)
            ),
            'areas': len(
                NucleoAcademicoService.areas(escola_id)
            ),
            'cursos': len(
                NucleoAcademicoService.cursos(escola_id)
            ),
            'disciplinas': len(
                NucleoAcademicoService.disciplinas(escola_id)
            ),
            'ofertas': len(
                NucleoAcademicoService.ofertas_classes(escola_id)
            ),
            'matrizes': len(
                NucleoAcademicoService.matrizes(escola_id)
            ),
            'turmas': len(
                NucleoAcademicoService.turmas(escola_id)
            ),
            'horarios': len(horarios),
            'avaliacoes': len(avaliacoes),
            'medias': len(medias),
        },
    )


@academico_bp.route('/nucleo/estrutura')
@login_required
@utilizador_escolar_required
@permissao_required('ACADEMICO_VER')
def nucleo_estrutura():
    escola_id = current_user.escola_id
    return render_template(
        'academico/nucleo/estrutura.html',
        escola=current_user.escola,
        subsistemas=NucleoAcademicoService.subsistemas(escola_id),
        ciclos=NucleoAcademicoService.ciclos(escola_id),
        areas=NucleoAcademicoService.areas(escola_id),
        cursos=NucleoAcademicoService.cursos(escola_id),
    )


@academico_bp.route('/nucleo/subsistemas/criar', methods=['POST'])
@login_required
@utilizador_escolar_required
@permissao_required('ACADEMICO_GERIR')
def nucleo_criar_subsistema():
    resultado = NucleoAcademicoService.criar_subsistema(
        escola_id=current_user.escola_id, dados=request.form, utilizador=current_user
    )
    _flash_resultado(resultado)
    return redirect(url_for('academico.nucleo_estrutura'))


@academico_bp.route('/nucleo/subsistemas/<int:item_id>/editar', methods=['POST'])
@login_required
@utilizador_escolar_required
@permissao_required('ACADEMICO_GERIR')
def nucleo_editar_subsistema(item_id):
    objeto = NucleoAcademicoService.obter_subsistema(escola_id=current_user.escola_id, item_id=item_id)
    if objeto is None:
        abort(404)
    resultado = NucleoAcademicoService.atualizar_subsistema(objeto=objeto, dados=request.form)
    _flash_resultado(resultado)
    return redirect(url_for('academico.nucleo_estrutura'))


@academico_bp.route('/nucleo/subsistemas/<int:item_id>/arquivar', methods=['POST'])
@login_required
@utilizador_escolar_required
@permissao_required('ACADEMICO_GERIR')
def nucleo_arquivar_subsistema(item_id):
    objeto = NucleoAcademicoService.obter_subsistema(escola_id=current_user.escola_id, item_id=item_id)
    if objeto is None:
        abort(404)
    resultado = NucleoAcademicoService.arquivar_subsistema(objeto=objeto)
    _flash_resultado(resultado)
    return redirect(url_for('academico.nucleo_estrutura'))


@academico_bp.route('/nucleo/ciclos/criar', methods=['POST'])
@login_required
@utilizador_escolar_required
@permissao_required('ACADEMICO_GERIR')
def nucleo_criar_ciclo():
    resultado = NucleoAcademicoService.criar_ciclo(
        escola_id=current_user.escola_id, dados=request.form, utilizador=current_user
    )
    _flash_resultado(resultado)
    return redirect(url_for('academico.nucleo_estrutura'))


@academico_bp.route('/nucleo/ciclos/<int:item_id>/editar', methods=['POST'])
@login_required
@utilizador_escolar_required
@permissao_required('ACADEMICO_GERIR')
def nucleo_editar_ciclo(item_id):
    objeto = NucleoAcademicoService.obter_ciclo(escola_id=current_user.escola_id, item_id=item_id)
    if objeto is None:
        abort(404)
    resultado = NucleoAcademicoService.atualizar_ciclo(
        escola_id=current_user.escola_id, objeto=objeto, dados=request.form
    )
    _flash_resultado(resultado)
    return redirect(url_for('academico.nucleo_estrutura'))


@academico_bp.route('/nucleo/ciclos/<int:item_id>/arquivar', methods=['POST'])
@login_required
@utilizador_escolar_required
@permissao_required('ACADEMICO_GERIR')
def nucleo_arquivar_ciclo(item_id):
    objeto = NucleoAcademicoService.obter_ciclo(escola_id=current_user.escola_id, item_id=item_id)
    if objeto is None:
        abort(404)
    resultado = NucleoAcademicoService.arquivar_ciclo(objeto=objeto)
    _flash_resultado(resultado)
    return redirect(url_for('academico.nucleo_estrutura'))


@academico_bp.route('/nucleo/areas/criar', methods=['POST'])
@login_required
@utilizador_escolar_required
@permissao_required('ACADEMICO_GERIR')
def nucleo_criar_area():
    resultado = NucleoAcademicoService.criar_area(
        escola_id=current_user.escola_id, dados=request.form, utilizador=current_user
    )
    _flash_resultado(resultado)
    return redirect(url_for('academico.nucleo_estrutura'))


@academico_bp.route('/nucleo/areas/<int:item_id>/editar', methods=['POST'])
@login_required
@utilizador_escolar_required
@permissao_required('ACADEMICO_GERIR')
def nucleo_editar_area(item_id):
    objeto = NucleoAcademicoService.obter_area(escola_id=current_user.escola_id, item_id=item_id)
    if objeto is None:
        abort(404)
    resultado = NucleoAcademicoService.atualizar_area(
        escola_id=current_user.escola_id, objeto=objeto, dados=request.form
    )
    _flash_resultado(resultado)
    return redirect(url_for('academico.nucleo_estrutura'))


@academico_bp.route('/nucleo/areas/<int:item_id>/arquivar', methods=['POST'])
@login_required
@utilizador_escolar_required
@permissao_required('ACADEMICO_GERIR')
def nucleo_arquivar_area(item_id):
    objeto = NucleoAcademicoService.obter_area(escola_id=current_user.escola_id, item_id=item_id)
    if objeto is None:
        abort(404)
    resultado = NucleoAcademicoService.arquivar_area(objeto=objeto)
    _flash_resultado(resultado)
    return redirect(url_for('academico.nucleo_estrutura'))


@academico_bp.route('/nucleo/cursos/criar', methods=['POST'])
@login_required
@utilizador_escolar_required
@permissao_required('ACADEMICO_GERIR')
def nucleo_criar_curso():
    resultado = NucleoAcademicoService.criar_curso(
        escola_id=current_user.escola_id, dados=request.form, utilizador=current_user
    )
    _flash_resultado(resultado)
    return redirect(url_for('academico.nucleo_estrutura'))


@academico_bp.route('/nucleo/cursos/<int:item_id>/editar', methods=['POST'])
@login_required
@utilizador_escolar_required
@permissao_required('ACADEMICO_GERIR')
def nucleo_editar_curso(item_id):
    objeto = NucleoAcademicoService.obter_curso(escola_id=current_user.escola_id, item_id=item_id)
    if objeto is None:
        abort(404)
    resultado = NucleoAcademicoService.atualizar_curso(
        escola_id=current_user.escola_id, objeto=objeto, dados=request.form
    )
    _flash_resultado(resultado)
    return redirect(url_for('academico.nucleo_estrutura'))


@academico_bp.route('/nucleo/cursos/<int:item_id>/arquivar', methods=['POST'])
@login_required
@utilizador_escolar_required
@permissao_required('ACADEMICO_GERIR')
def nucleo_arquivar_curso(item_id):
    objeto = NucleoAcademicoService.obter_curso(escola_id=current_user.escola_id, item_id=item_id)
    if objeto is None:
        abort(404)
    resultado = NucleoAcademicoService.arquivar_curso(objeto=objeto)
    _flash_resultado(resultado)
    return redirect(url_for('academico.nucleo_estrutura'))


@academico_bp.route('/nucleo/ofertas-classes')
@login_required
@utilizador_escolar_required
@permissao_required('ACADEMICO_VER')
def nucleo_ofertas_classes():
    escola_id = current_user.escola_id
    return render_template(
        'academico/nucleo/ofertas_classes.html',
        escola=current_user.escola,
        ofertas=NucleoAcademicoService.ofertas_classes(escola_id),
        anos=NucleoAcademicoService.anos_letivos(escola_id),
        classes=NucleoAcademicoService.classes(escola_id),
        subsistemas=NucleoAcademicoService.subsistemas(escola_id),
        ciclos=NucleoAcademicoService.ciclos(escola_id),
        areas=NucleoAcademicoService.areas(escola_id),
        cursos=NucleoAcademicoService.cursos(escola_id),
        ciclos_classes=NucleoAcademicoService.ciclos_classes(escola_id),
    )


@academico_bp.route(
    "/nucleo/ciclos/<int:ciclo_id>/classes",
    methods=["POST"],
)
@login_required
@utilizador_escolar_required
@permissao_required("ACADEMICO_GERIR")
def nucleo_configurar_classes_ciclo(ciclo_id):
    resultado = NucleoAcademicoService.sincronizar_classes_ciclo(
        escola_id=current_user.escola_id,
        ciclo_id=ciclo_id,
        classes_ids=request.form.getlist("classes_ids"),
        utilizador=current_user,
    )
    _flash_resultado(resultado)
    return redirect(url_for("academico.nucleo_ofertas_classes"))


@academico_bp.route('/nucleo/ofertas-classes/criar', methods=['POST'])
@login_required
@utilizador_escolar_required
@permissao_required('ACADEMICO_GERIR')
def nucleo_criar_oferta_classe():
    resultado = NucleoAcademicoService.criar_oferta_classe(
        escola_id=current_user.escola_id, dados=request.form, utilizador=current_user
    )
    _flash_resultado(resultado)
    return redirect(url_for('academico.nucleo_ofertas_classes'))


@academico_bp.route(
    "/nucleo/ofertas-classes/<int:oferta_id>/matriz"
)
@login_required
@utilizador_escolar_required
@permissao_required("ACADEMICO_GERIR")
def nucleo_matriz_da_oferta(oferta_id):
    resultado = (
        NucleoAcademicoService
        .abrir_ou_criar_matriz_oferta(
            escola_id=current_user.escola_id,
            oferta_id=oferta_id,
            utilizador=current_user,
        )
    )

    if not resultado["sucesso"]:
        _flash_resultado(resultado)

        return redirect(
            url_for(
                "academico.nucleo_ofertas_classes"
            )
        )

    if resultado.get("criou"):
        flash(
            resultado["mensagem"],
            "success",
        )

    return redirect(
        url_for(
            "academico.nucleo_matriz_detalhe",
            matriz_id=resultado["objeto"].id,
        )
    )


@academico_bp.route("/nucleo/matrizes")
@login_required
@utilizador_escolar_required
@permissao_required("ACADEMICO_VER")
def nucleo_matrizes():
    escola_id = current_user.escola_id

    return render_template(
        "academico/nucleo/matrizes.html",
        escola=current_user.escola,
        matrizes=(
            NucleoAcademicoService.matrizes(
                escola_id
            )
        ),
        ofertas=(
            NucleoAcademicoService.ofertas_classes(
                escola_id
            )
        ),
    )


@academico_bp.route(
    "/nucleo/matrizes/criar",
    methods=["POST"],
)
@login_required
@utilizador_escolar_required
@permissao_required("ACADEMICO_GERIR")
def nucleo_criar_matriz():
    resultado = (
        NucleoAcademicoService.criar_matriz(
            escola_id=current_user.escola_id,
            dados=request.form,
            utilizador=current_user,
        )
    )

    _flash_resultado(resultado)

    if resultado["sucesso"]:
        return redirect(
            url_for(
                "academico.nucleo_matriz_detalhe",
                matriz_id=resultado["objeto"].id,
            )
        )

    return redirect(
        url_for("academico.nucleo_matrizes")
    )


@academico_bp.route(
    "/nucleo/matrizes/<int:matriz_id>"
)
@login_required
@utilizador_escolar_required
@permissao_required("ACADEMICO_VER")
def nucleo_matriz_detalhe(matriz_id):
    matriz = (
        NucleoAcademicoService.obter_matriz(
            escola_id=current_user.escola_id,
            matriz_id=matriz_id,
        )
    )

    if matriz is None:
        abort(404)

    disponiveis = (
        NucleoAcademicoService
        .disciplinas_disponiveis_matriz(
            escola_id=current_user.escola_id,
            matriz=matriz,
        )
    )

    grupos = {}

    for disciplina in disponiveis:
        grupo = disciplina.area or "Outras"
        grupos.setdefault(
            grupo,
            [],
        ).append(
            disciplina
        )

    return render_template(
        "academico/nucleo/matriz_detalhe.html",
        escola=current_user.escola,
        matriz=matriz,
        disciplinas_disponiveis=disponiveis,
        disciplinas_por_grupo=grupos,
    )


@academico_bp.route(
    "/nucleo/matrizes/"
    "<int:matriz_id>/disciplinas/adicionar",
    methods=["POST"],
)
@login_required
@utilizador_escolar_required
@permissao_required("ACADEMICO_GERIR")
def nucleo_matriz_adicionar_disciplinas(
    matriz_id,
):
    matriz = (
        NucleoAcademicoService.obter_matriz(
            escola_id=current_user.escola_id,
            matriz_id=matriz_id,
        )
    )

    if matriz is None:
        abort(404)

    resultado = (
        NucleoAcademicoService
        .adicionar_disciplinas_matriz(
            escola_id=current_user.escola_id,
            matriz=matriz,
            disciplinas_ids=request.form.getlist(
                "disciplinas_ids"
            ),
            dados=request.form,
            utilizador=current_user,
        )
    )

    if resultado["sucesso"]:
        flash(
            (
                f"{resultado['mensagem']} "
                f"Adicionadas: "
                f"{resultado['quantidade_criada']}; "
                f"já existentes: "
                f"{resultado['quantidade_ignorada']}."
            ),
            "success",
        )
    else:
        flash(
            resultado["mensagem"],
            "danger",
        )

    return redirect(
        url_for(
            "academico.nucleo_matriz_detalhe",
            matriz_id=matriz.id,
        )
    )


@academico_bp.route(
    "/nucleo/matrizes/<int:matriz_id>/"
    "disciplinas/<int:item_id>/editar",
    methods=["POST"],
)
@login_required
@utilizador_escolar_required
@permissao_required("ACADEMICO_GERIR")
def nucleo_matriz_editar_disciplina(
    matriz_id,
    item_id,
):
    matriz = (
        NucleoAcademicoService.obter_matriz(
            escola_id=current_user.escola_id,
            matriz_id=matriz_id,
        )
    )

    if matriz is None:
        abort(404)

    item = (
        NucleoAcademicoService.obter_item_matriz(
            escola_id=current_user.escola_id,
            matriz=matriz,
            item_id=item_id,
        )
    )

    if item is None:
        abort(404)

    resultado = (
        NucleoAcademicoService.atualizar_item_matriz(
            matriz=matriz,
            item=item,
            dados=request.form,
        )
    )

    _flash_resultado(resultado)

    return redirect(
        url_for(
            "academico.nucleo_matriz_detalhe",
            matriz_id=matriz.id,
        )
    )


@academico_bp.route(
    "/nucleo/matrizes/<int:matriz_id>/"
    "disciplinas/<int:item_id>/remover",
    methods=["POST"],
)
@login_required
@utilizador_escolar_required
@permissao_required("ACADEMICO_GERIR")
def nucleo_matriz_remover_disciplina(
    matriz_id,
    item_id,
):
    matriz = (
        NucleoAcademicoService.obter_matriz(
            escola_id=current_user.escola_id,
            matriz_id=matriz_id,
        )
    )

    if matriz is None:
        abort(404)

    item = (
        NucleoAcademicoService.obter_item_matriz(
            escola_id=current_user.escola_id,
            matriz=matriz,
            item_id=item_id,
        )
    )

    if item is None:
        abort(404)

    resultado = (
        NucleoAcademicoService.remover_item_matriz(
            matriz=matriz,
            item=item,
        )
    )

    _flash_resultado(resultado)

    return redirect(
        url_for(
            "academico.nucleo_matriz_detalhe",
            matriz_id=matriz.id,
        )
    )


@academico_bp.route(
    "/nucleo/matrizes/<int:matriz_id>/regime-avaliacao",
    methods=["POST"],
)
@login_required
@utilizador_escolar_required
@permissao_required("ACADEMICO_GERIR")
def nucleo_matriz_atualizar_regime_avaliacao(matriz_id):
    matriz = NucleoAcademicoService.obter_matriz(
        escola_id=current_user.escola_id,
        matriz_id=matriz_id,
    )

    if matriz is None:
        abort(404)

    resultado = NucleoAcademicoService.atualizar_regime_avaliacao(
        matriz=matriz,
        regime_avaliacao_periodo=request.form.get(
            "regime_avaliacao_periodo"
        ),
        casas_decimais_media=request.form.get(
            "casas_decimais_media"
        ),
    )

    _flash_resultado(resultado)
    return redirect(
        url_for(
            "academico.nucleo_matriz_detalhe",
            matriz_id=matriz.id,
        )
    )


@academico_bp.route(
    "/nucleo/matrizes/<int:matriz_id>/semanas-letivas",
    methods=["POST"],
)
@login_required
@utilizador_escolar_required
@permissao_required("ACADEMICO_GERIR")
def nucleo_matriz_atualizar_semanas(matriz_id):
    matriz = (
        NucleoAcademicoService.obter_matriz(
            escola_id=current_user.escola_id,
            matriz_id=matriz_id,
        )
    )

    if matriz is None:
        abort(404)

    resultado = (
        NucleoAcademicoService
        .atualizar_semanas_letivas(
            matriz=matriz,
            semanas_letivas=request.form.get(
                "semanas_letivas"
            ),
        )
    )

    _flash_resultado(resultado)

    return redirect(
        url_for(
            "academico.nucleo_matriz_detalhe",
            matriz_id=matriz.id,
        )
    )


@academico_bp.route(
    "/nucleo/matrizes/<int:matriz_id>/recalcular-cargas",
    methods=["POST"],
)
@login_required
@utilizador_escolar_required
@permissao_required("ACADEMICO_GERIR")
def nucleo_matriz_recalcular_cargas(matriz_id):
    matriz = (
        NucleoAcademicoService.obter_matriz(
            escola_id=current_user.escola_id,
            matriz_id=matriz_id,
        )
    )

    if matriz is None:
        abort(404)

    resultado = (
        NucleoAcademicoService
        .recalcular_cargas_matriz(
            matriz=matriz,
        )
    )

    _flash_resultado(resultado)

    return redirect(
        url_for(
            "academico.nucleo_matriz_detalhe",
            matriz_id=matriz.id,
        )
    )


@academico_bp.route(
    "/nucleo/matrizes/<int:matriz_id>/publicar",
    methods=["POST"],
)
@login_required
@utilizador_escolar_required
@permissao_required("ACADEMICO_GERIR")
def nucleo_publicar_matriz(matriz_id):
    matriz = (
        NucleoAcademicoService.obter_matriz(
            escola_id=current_user.escola_id,
            matriz_id=matriz_id,
        )
    )

    if matriz is None:
        abort(404)

    resultado = (
        NucleoAcademicoService.publicar_matriz(
            matriz=matriz,
            utilizador=current_user,
        )
    )

    _flash_resultado(resultado)

    return redirect(
        url_for(
            "academico.nucleo_matriz_detalhe",
            matriz_id=matriz.id,
        )
    )


@academico_bp.route(
    '/nucleo/salas/<int:sala_id>/editar',
    methods=['POST'],
)
@login_required
@utilizador_escolar_required
@permissao_required('ACADEMICO_GERIR')
def nucleo_editar_sala(sala_id):
    resultado = (
        MotorAcademico.atualizar_sala(
            escola_id=current_user.escola_id,
            sala_id=sala_id,
            dados=request.form,
        )
    )

    _flash_resultado(resultado)

    return redirect(
        url_for(
            'academico.nucleo_turmas'
        )
    )


@academico_bp.route(
    '/nucleo/salas/<int:sala_id>/arquivar',
    methods=['POST'],
)
@login_required
@utilizador_escolar_required
@permissao_required('ACADEMICO_GERIR')
def nucleo_arquivar_sala(sala_id):
    resultado = (
        MotorAcademico.arquivar_sala(
            escola_id=current_user.escola_id,
            sala_id=sala_id,
        )
    )

    _flash_resultado(resultado)

    return redirect(
        url_for(
            'academico.nucleo_turmas'
        )
    )


@academico_bp.route(
    '/nucleo/turmas/<int:turma_id>/editar',
    methods=['POST'],
)
@login_required
@utilizador_escolar_required
@permissao_required('ACADEMICO_GERIR')
def nucleo_editar_turma(turma_id):
    resultado = (
        MotorAcademico.atualizar_turma(
            escola_id=current_user.escola_id,
            turma_id=turma_id,
            dados=request.form,
        )
    )

    _flash_resultado(resultado)

    return redirect(
        url_for(
            'academico.nucleo_turmas'
        )
    )


@academico_bp.route(
    '/nucleo/turmas/<int:turma_id>/arquivar',
    methods=['POST'],
)
@login_required
@utilizador_escolar_required
@permissao_required('ACADEMICO_GERIR')
def nucleo_arquivar_turma(turma_id):
    resultado = (
        MotorAcademico.arquivar_turma(
            escola_id=current_user.escola_id,
            turma_id=turma_id,
        )
    )

    _flash_resultado(resultado)

    return redirect(
        url_for(
            'academico.nucleo_turmas'
        )
    )


@academico_bp.route(
    '/nucleo/salas/criar',
    methods=['POST'],
)
@login_required
@utilizador_escolar_required
@permissao_required('ACADEMICO_GERIR')
def nucleo_criar_sala():
    resultado = (
        MotorAcademico.criar_sala(
            escola_id=current_user.escola_id,
            dados=request.form,
            utilizador=current_user,
        )
    )

    _flash_resultado(resultado)

    return redirect(
        url_for(
            'academico.nucleo_turmas'
        )
    )


@academico_bp.route(
    '/nucleo/turmas/criar',
    methods=['POST'],
)
@login_required
@utilizador_escolar_required
@permissao_required('ACADEMICO_GERIR')
def nucleo_criar_turma():
    resultado = (
        MotorAcademico.criar_turma_por_oferta(
            escola_id=current_user.escola_id,
            oferta_classe_id=request.form.get(
                'oferta_classe_id'
            ),
            dados=request.form,
            utilizador=current_user,
        )
    )

    _flash_resultado(resultado)

    return redirect(
        url_for(
            'academico.nucleo_turmas'
        )
    )


@academico_bp.route('/nucleo/turmas')
@login_required
@utilizador_escolar_required
@permissao_required('ACADEMICO_VER')
def nucleo_turmas():
    escola_id = current_user.escola_id

    turmas = (
        NucleoAcademicoService.turmas(
            escola_id
        )
    )

    ofertas_por_turma = {
        turma.id: (
            NucleoAcademicoService
            .oferta_turma_por_turma(
                escola_id=escola_id,
                turma_id=turma.id,
            )
        )
        for turma in turmas
    }

    ofertas_classes = [
        oferta
        for oferta
        in NucleoAcademicoService
        .ofertas_classes(escola_id)
        if (
            oferta.estado == 'ativo'
            and oferta.arquivado_em is None
        )
    ]

    # A Turma só pode receber matrizes publicadas.
    matrizes = [
        matriz
        for matriz
        in NucleoAcademicoService
        .matrizes(escola_id)
        if (
            matriz.estado == 'publicada'
            and matriz.arquivado_em is None
        )
    ]

    return render_template(
        'academico/nucleo/turmas.html',
        escola=current_user.escola,
        turmas=turmas,
        ofertas_por_turma=ofertas_por_turma,
        ofertas_classes=ofertas_classes,
        matrizes=matrizes,
        funcionarios=(
            NucleoAcademicoService
            .funcionarios(escola_id)
        ),
        professores=(
            MotorAcademico
            .listar_professores_ativos(
                escola_id=escola_id
            )
        ),
        salas=(
            MotorAcademico
            .listar_salas_ativas(
                escola_id=escola_id
            )
        ),
    )


@academico_bp.route('/nucleo/turmas/<int:turma_id>/sincronizar', methods=['POST'])
@login_required
@utilizador_escolar_required
@permissao_required('ACADEMICO_GERIR')
def nucleo_sincronizar_turma(turma_id):
    resultado = MotorAcademico.sincronizar_oferta_turma(
        escola_id=current_user.escola_id,
        turma_id=turma_id,
        oferta_classe_id=request.form.get('oferta_classe_id'),
        matriz_curricular_id=request.form.get('matriz_curricular_id'),
        utilizador=current_user,
    )
    if resultado['sucesso']:
        flash(
            f"{resultado['mensagem']} Criadas: {resultado['quantidade_criada']}; ja existentes: {resultado['quantidade_ignorada']}.",
            'success',
        )
    else:
        flash(resultado['mensagem'], 'danger')
    return redirect(url_for('academico.nucleo_turmas'))


@academico_bp.route('/nucleo/ofertas-disciplinas/<int:oferta_disciplina_id>/professor', methods=['POST'])
@login_required
@utilizador_escolar_required
@permissao_required('ACADEMICO_GERIR')
def nucleo_associar_professor(oferta_disciplina_id):
    professor_id = request.form.get('professor_id')
    if professor_id:
        resultado = MotorAcademico.associar_professor(
            escola_id=current_user.escola_id,
            oferta_turma_disciplina_id=oferta_disciplina_id,
            professor_id=professor_id,
            utilizador=current_user,
        )
    else:
        resultado = MotorAcademico.remover_professor(
            escola_id=current_user.escola_id,
            oferta_turma_disciplina_id=oferta_disciplina_id,
            utilizador=current_user,
        )
    _flash_resultado(resultado)
    return redirect(url_for('academico.nucleo_turmas'))

@academico_bp.route('/nucleo/horarios')
@login_required
@utilizador_escolar_required
@permissao_required('ACADEMICO_VER')
def nucleo_horarios():
    escola_id = current_user.escola_id

    turma_id = request.args.get(
        'turma_id',
        type=int,
    )

    disciplinas = (
        MotorHorarioEscolar
        .disciplinas_operacionais(
            escola_id=escola_id
        )
    )

    horarios = (
        MotorHorarioEscolar
        .listar_horarios(
            escola_id=escola_id,
            turma_id=turma_id,
        )
    )

    turmas = []
    ids = set()

    for item in disciplinas:
        turma = item.oferta_turma.turma

        if (
            turma
            and turma.id not in ids
        ):
            ids.add(turma.id)
            turmas.append(turma)

    turmas.sort(
        key=lambda turma: (
            turma.ano_letivo_id,
            turma.nome,
        )
    )

    return render_template(
        'academico/nucleo/horarios.html',
        escola=current_user.escola,
        disciplinas=disciplinas,
        horarios=horarios,
        turmas=turmas,
        turnos=(
            MotorHorarioEscolar
            .listar_turnos(
                escola_id=escola_id
            )
        ),
        filtros={
            'turma_id': turma_id,
        },
    )


@academico_bp.route(
    '/nucleo/turnos/criar',
    methods=['POST'],
)
@login_required
@utilizador_escolar_required
@permissao_required('ACADEMICO_GERIR')
def nucleo_criar_turno():
    resultado = (
        MotorHorarioEscolar.criar_turno(
            escola_id=current_user.escola_id,
            dados=request.form,
            utilizador=current_user,
        )
    )

    _flash_resultado(resultado)

    return redirect(
        url_for(
            'academico.nucleo_horarios'
        )
    )


@academico_bp.route(
    '/nucleo/turnos/<int:turno_id>/editar',
    methods=['POST'],
)
@login_required
@utilizador_escolar_required
@permissao_required('ACADEMICO_GERIR')
def nucleo_editar_turno(turno_id):
    resultado = (
        MotorHorarioEscolar.atualizar_turno(
            escola_id=current_user.escola_id,
            turno_id=turno_id,
            dados=request.form,
        )
    )

    _flash_resultado(resultado)

    return redirect(
        url_for(
            'academico.nucleo_horarios'
        )
    )


@academico_bp.route(
    '/nucleo/horarios/aulas/criar',
    methods=['POST'],
)
@login_required
@utilizador_escolar_required
@permissao_required('ACADEMICO_GERIR')
def nucleo_criar_horario_aula():
    resultado = (
        MotorHorarioEscolar.criar_aula(
            escola_id=current_user.escola_id,
            oferta_turma_disciplina_id=(
                request.form.get(
                    'oferta_turma_disciplina_id'
                )
            ),
            dia_semana=request.form.get(
                'dia_semana'
            ),
            hora_inicio=request.form.get(
                'hora_inicio'
            ),
            hora_fim=request.form.get(
                'hora_fim'
            ),
            observacoes=request.form.get(
                'observacoes'
            ),
            utilizador=current_user,
        )
    )

    _flash_resultado(resultado)

    return redirect(
        url_for(
            'academico.nucleo_horarios'
        )
    )


@academico_bp.route(
    '/nucleo/horarios/aulas/<int:horario_id>/arquivar',
    methods=['POST'],
)
@login_required
@utilizador_escolar_required
@permissao_required('ACADEMICO_GERIR')
def nucleo_arquivar_horario_aula(horario_id):
    resultado = (
        MotorHorarioEscolar.arquivar_aula(
            escola_id=current_user.escola_id,
            horario_id=horario_id,
        )
    )

    _flash_resultado(resultado)

    return redirect(
        url_for(
            'academico.nucleo_horarios'
        )
    )



@academico_bp.route('/nucleo/avaliacoes')
@login_required
@utilizador_escolar_required
def nucleo_avaliacoes():
    escola_id = current_user.escola_id

    if not MotorAvaliacaoEscolar.pode_monitorar(current_user):
        abort(403)

    modo_professor = MotorAvaliacaoEscolar.e_professor(
        current_user
    )
    pode_gerir_tipos = (
        MotorAvaliacaoEscolar.pode_gerir_tipos(
            current_user
        )
    )

    disciplinas = (
        MotorAvaliacaoEscolar.disciplinas_operacionais(
            escola_id=escola_id,
            utilizador=current_user,
        )
        if modo_professor
        else []
    )

    return render_template(
        'academico/nucleo/avaliacoes.html',
        escola=current_user.escola,
        tipos=(
            MotorAvaliacaoEscolar.listar_tipos(
                escola_id=escola_id,
                apenas_ativos=(not pode_gerir_tipos),
            )
        ),
        disciplinas=disciplinas,
        dias_aula=(
            MotorAvaliacaoEscolar.dias_aula_por_disciplina(
                escola_id=escola_id,
                itens=disciplinas,
            )
        ),
        periodos=(
            MotorAvaliacaoEscolar.periodos(
                escola_id=escola_id
            )
        ),
        avaliacoes=(
            MotorAvaliacaoEscolar.listar_avaliacoes(
                escola_id=escola_id,
                utilizador=current_user,
            )
        ),
        modo_professor=modo_professor,
        pode_gerir_tipos=pode_gerir_tipos,
    )


@academico_bp.route(
    '/nucleo/avaliacoes/tipos/criar',
    methods=['POST'],
)
@login_required
@utilizador_escolar_required
def nucleo_criar_tipo_avaliacao():
    resultado = MotorAvaliacaoEscolar.criar_tipo(
        escola_id=current_user.escola_id,
        dados=request.form,
        utilizador=current_user,
    )

    _flash_resultado(resultado)
    return redirect(
        url_for('academico.nucleo_avaliacoes')
    )


@academico_bp.route(
    '/nucleo/avaliacoes/tipos/<int:tipo_id>/editar',
    methods=['POST'],
)
@login_required
@utilizador_escolar_required
def nucleo_editar_tipo_avaliacao(tipo_id):
    resultado = MotorAvaliacaoEscolar.atualizar_tipo(
        escola_id=current_user.escola_id,
        tipo_id=tipo_id,
        dados=request.form,
        utilizador=current_user,
    )

    _flash_resultado(resultado)
    return redirect(
        url_for('academico.nucleo_avaliacoes')
    )


@academico_bp.route(
    '/nucleo/avaliacoes/tipos/<int:tipo_id>/estado',
    methods=['POST'],
)
@login_required
@utilizador_escolar_required
def nucleo_alterar_estado_tipo_avaliacao(tipo_id):
    resultado = MotorAvaliacaoEscolar.alterar_estado_tipo(
        escola_id=current_user.escola_id,
        tipo_id=tipo_id,
        utilizador=current_user,
    )

    _flash_resultado(resultado)
    return redirect(
        url_for('academico.nucleo_avaliacoes')
    )


@academico_bp.route(
    '/nucleo/avaliacoes/criar',
    methods=['POST'],
)
@login_required
@utilizador_escolar_required
def nucleo_criar_avaliacao():
    resultado = MotorAvaliacaoEscolar.criar_avaliacao(
        escola_id=current_user.escola_id,
        dados=request.form,
        utilizador=current_user,
    )

    _flash_resultado(resultado)

    if resultado['sucesso']:
        return redirect(
            url_for(
                'academico.nucleo_lancar_notas',
                avaliacao_id=resultado['objeto'].id,
            )
        )

    return redirect(
        url_for('academico.nucleo_avaliacoes')
    )


@academico_bp.route(
    '/nucleo/avaliacoes/<int:avaliacao_id>/notas',
    methods=['GET', 'POST'],
)
@login_required
@utilizador_escolar_required
def nucleo_lancar_notas(avaliacao_id):
    from app.models import Avaliacao

    avaliacao = db.session.get(Avaliacao, avaliacao_id)

    if (
        avaliacao is None
        or avaliacao.escola_id != current_user.escola_id
    ):
        abort(404)

    pode_editar_notas = (
        MotorAvaliacaoEscolar.pode_operar_avaliacao(
            escola_id=current_user.escola_id,
            avaliacao=avaliacao,
            utilizador=current_user,
        )
    )

    pode_consultar = (
        pode_editar_notas
        or (
            not MotorAvaliacaoEscolar.e_professor(current_user)
            and current_user.possui_permissao('ACADEMICO_VER')
        )
    )

    if not pode_consultar:
        abort(403)

    if request.method == 'POST':
        if not pode_editar_notas:
            abort(403)

        resultado = MotorAvaliacaoEscolar.lancar_notas(
            escola_id=current_user.escola_id,
            avaliacao_id=avaliacao.id,
            dados=request.form,
            utilizador=current_user,
        )

        _flash_resultado(resultado)

        return redirect(
            url_for(
                'academico.nucleo_lancar_notas',
                avaliacao_id=avaliacao.id,
            )
        )

    matriculas = MotorAvaliacaoEscolar.alunos_da_avaliacao(
        escola_id=current_user.escola_id,
        avaliacao=avaliacao,
    )

    notas = {
        nota.matricula_id: nota
        for nota in avaliacao.notas
    }

    return render_template(
        'academico/nucleo/notas_avaliacao.html',
        escola=current_user.escola,
        avaliacao=avaliacao,
        matriculas=matriculas,
        notas=notas,
        fechado=(
            MotorAvaliacaoEscolar.periodo_fechado(
                avaliacao=avaliacao
            )
        ),
        pode_editar_notas=pode_editar_notas,
        resultados_periodo=(
            MotorMediasEscolares.listar(
                escola_id=current_user.escola_id,
                periodo_id=avaliacao.periodo_letivo_id,
                oferta_disciplina_id=avaliacao.oferta_turma_disciplina_id,
                utilizador=current_user,
            )
        ),
    )


@academico_bp.route(
    '/nucleo/avaliacoes/<int:avaliacao_id>/publicar',
    methods=['POST'],
)
@login_required
@utilizador_escolar_required
def nucleo_publicar_avaliacao(avaliacao_id):
    resultado = MotorAvaliacaoEscolar.publicar_avaliacao(
        escola_id=current_user.escola_id,
        avaliacao_id=avaliacao_id,
        utilizador=current_user,
    )

    _flash_resultado(resultado)

    return redirect(
        url_for(
            'academico.nucleo_lancar_notas',
            avaliacao_id=avaliacao_id,
        )
    )


@academico_bp.route(
    '/nucleo/avaliacoes/<int:avaliacao_id>/fechar-periodo',
    methods=['POST'],
)
@login_required
@utilizador_escolar_required
def nucleo_fechar_notas_periodo(avaliacao_id):
    resultado = MotorAvaliacaoEscolar.fechar_periodo(
        escola_id=current_user.escola_id,
        avaliacao_id=avaliacao_id,
        utilizador=current_user,
    )

    _flash_resultado(resultado)

    return redirect(
        url_for(
            'academico.nucleo_lancar_notas',
            avaliacao_id=avaliacao_id,
        )
    )


@academico_bp.route('/nucleo/resultados-periodo')
@login_required
@utilizador_escolar_required
def nucleo_resultados_periodo():
    escola_id = current_user.escola_id

    if not MotorAvaliacaoEscolar.pode_monitorar(current_user):
        abort(403)

    periodo_id = request.args.get('periodo_letivo_id', type=int)
    oferta_disciplina_id = request.args.get(
        'oferta_turma_disciplina_id', type=int
    )

    disciplinas = MotorAvaliacaoEscolar.disciplinas_operacionais(
        escola_id=escola_id,
        utilizador=current_user if MotorAvaliacaoEscolar.e_professor(current_user) else None,
    )

    resultados = MotorMediasEscolares.listar(
        escola_id=escola_id,
        periodo_id=periodo_id,
        oferta_disciplina_id=oferta_disciplina_id,
        utilizador=current_user,
    )

    return render_template(
        'academico/nucleo/resultados_periodo.html',
        escola=current_user.escola,
        periodos=MotorAvaliacaoEscolar.periodos(escola_id=escola_id),
        disciplinas=disciplinas,
        resultados=resultados,
        filtros={
            'periodo_letivo_id': periodo_id,
            'oferta_turma_disciplina_id': oferta_disciplina_id,
        },
        modo_professor=MotorAvaliacaoEscolar.e_professor(current_user),
    )


@academico_bp.route('/nucleo/medias')
@login_required
@utilizador_escolar_required
def nucleo_medias():
    escola_id = current_user.escola_id

    if not MotorAvaliacaoEscolar.pode_monitorar(current_user):
        abort(403)

    periodo_id = request.args.get(
        'periodo_letivo_id',
        type=int,
    )
    oferta_disciplina_id = request.args.get(
        'oferta_turma_disciplina_id',
        type=int,
    )

    disciplinas = MotorAvaliacaoEscolar.disciplinas_operacionais(
        escola_id=escola_id,
        utilizador=current_user if MotorAvaliacaoEscolar.e_professor(current_user) else None,
    )

    return render_template(
        'academico/nucleo/medias.html',
        escola=current_user.escola,
        periodos=MotorAvaliacaoEscolar.periodos(
            escola_id=escola_id
        ),
        disciplinas=disciplinas,
        medias=MotorMediasEscolares.listar(
            escola_id=escola_id,
            periodo_id=periodo_id,
            oferta_disciplina_id=oferta_disciplina_id,
            utilizador=current_user,
        ),
        filtros={
            'periodo_letivo_id': periodo_id,
            'oferta_turma_disciplina_id': oferta_disciplina_id,
        },
        modo_professor=MotorAvaliacaoEscolar.e_professor(current_user),
    )


@academico_bp.route(
    '/nucleo/medias/recalcular',
    methods=['POST'],
)
@login_required
@utilizador_escolar_required
def nucleo_recalcular_medias():
    periodo_id = request.form.get(
        'periodo_letivo_id',
        type=int,
    )
    oferta_disciplina_id = request.form.get(
        'oferta_turma_disciplina_id',
        type=int,
    )

    if not periodo_id or not oferta_disciplina_id:
        flash(
            'Selecione o período e a disciplina da turma.',
            'warning',
        )
        return redirect(
            url_for('academico.nucleo_medias')
        )

    resultado = (
        MotorMediasEscolares.calcular_turma_disciplina(
            escola_id=current_user.escola_id,
            periodo_id=periodo_id,
            oferta_disciplina_id=oferta_disciplina_id,
            utilizador=current_user,
        )
    )

    _flash_resultado(resultado)

    return redirect(
        url_for(
            'academico.nucleo_medias',
            periodo_letivo_id=periodo_id,
            oferta_turma_disciplina_id=oferta_disciplina_id,
        )
    )

@academico_bp.route('/nucleo/pauta-trimestral')
@login_required
@utilizador_escolar_required
def nucleo_pauta_trimestral():
    escola_id = current_user.escola_id

    if MotorAvaliacaoEscolar.e_professor(current_user):
        abort(403)

    if not MotorAvaliacaoEscolar.pode_monitorar(current_user):
        abort(403)

    periodo_id = request.args.get(
        'periodo_letivo_id',
        type=int,
    )
    oferta_turma_id = request.args.get(
        'oferta_turma_id',
        type=int,
    )

    pauta = None

    if periodo_id and oferta_turma_id:
        pauta = MotorMediasEscolares.montar_pauta_trimestral(
            escola_id=escola_id,
            periodo_id=periodo_id,
            oferta_turma_id=oferta_turma_id,
            utilizador=current_user,
        )

        if not pauta['sucesso']:
            flash(pauta['mensagem'], 'danger')
            pauta = None

    return render_template(
        'academico/nucleo/pauta_trimestral.html',
        escola=current_user.escola,
        periodos=MotorAvaliacaoEscolar.periodos(
            escola_id=escola_id
        ),
        turmas=MotorMediasEscolares.turmas_para_pauta(
            escola_id=escola_id
        ),
        pauta=pauta,
        filtros={
            'periodo_letivo_id': periodo_id,
            'oferta_turma_id': oferta_turma_id,
        },
    )


@academico_bp.route('/nucleo/boletim-trimestral/<int:matricula_id>')
@login_required
@utilizador_escolar_required
def nucleo_boletim_trimestral(matricula_id):
    if MotorAvaliacaoEscolar.e_professor(current_user):
        abort(403)
    periodo_id = request.args.get('periodo_letivo_id', type=int)
    if not periodo_id:
        flash('Selecione o período letivo.', 'warning')
        return redirect(url_for('academico.nucleo_pauta_trimestral'))
    boletim = MotorMediasEscolares.montar_boletim_trimestral(
        escola_id=current_user.escola_id, periodo_id=periodo_id,
        matricula_id=matricula_id, utilizador=current_user,
    )
    if not boletim['sucesso']:
        flash(boletim['mensagem'], 'danger')
        return redirect(url_for('academico.nucleo_pauta_trimestral'))
    bloqueio_financeiro = (
        MotorRegularidadeFinanceira
        .verificar_documento(
            escola_id=current_user.escola_id,
            aluno_id=(
                boletim["matricula"].aluno_id
            ),
            tipo_documento="boletim",
        )
    )
    return render_template('academico/nucleo/boletim_trimestral.html', escola=current_user.escola, boletim=boletim, bloqueio_financeiro=bloqueio_financeiro)

@academico_bp.route('/nucleo/pauta-anual')
@login_required
@utilizador_escolar_required
def nucleo_pauta_anual():
    if MotorAvaliacaoEscolar.e_professor(current_user):
        abort(403)
    if not MotorAvaliacaoEscolar.pode_monitorar(current_user):
        abort(403)
    oferta_turma_id = request.args.get('oferta_turma_id', type=int)
    pauta = None
    if oferta_turma_id:
        pauta = MotorMediasEscolares.montar_pauta_anual(
            escola_id=current_user.escola_id, oferta_turma_id=oferta_turma_id,
            utilizador=current_user,
        )
        if not pauta['sucesso']:
            flash(pauta['mensagem'], 'danger')
            pauta = None
    return render_template(
        'academico/nucleo/pauta_anual.html', escola=current_user.escola,
        turmas=MotorMediasEscolares.turmas_para_pauta(escola_id=current_user.escola_id),
        pauta=pauta, filtros={'oferta_turma_id': oferta_turma_id},
    )


# =========================================================
# PRESENÇAS E FALTAS
# =========================================================

@academico_bp.route('/nucleo/frequencia')
@login_required
@utilizador_escolar_required
def nucleo_frequencia():
    if not MotorFrequenciaEscolar.pode_monitorar(current_user):
        abort(403)

    data_texto = request.args.get('data')
    if not data_texto:
        from datetime import date
        data_texto = date.today().isoformat()

    from datetime import datetime
    try:
        data_aula = datetime.strptime(data_texto, '%Y-%m-%d').date()
    except ValueError:
        data_aula = datetime.today().date()
        data_texto = data_aula.isoformat()

    periodo_id = request.args.get('periodo_letivo_id', type=int)

    return render_template(
        'academico/nucleo/frequencia.html',
        escola=current_user.escola,
        data_aula=data_aula,
        data_texto=data_texto,
        horarios=MotorFrequenciaEscolar.horarios_do_dia(
            escola_id=current_user.escola_id,
            data_aula=data_aula,
            utilizador=current_user,
        ),
        data_em_ano_letivo=MotorFrequenciaEscolar.data_em_ano_letivo(
            escola_id=current_user.escola_id,
            data_aula=data_aula,
        ),
        aulas=MotorFrequenciaEscolar.listar_aulas(
            escola_id=current_user.escola_id,
            utilizador=current_user,
        ),
        resumo=MotorFrequenciaEscolar.resumo(
            escola_id=current_user.escola_id,
            utilizador=current_user,
            periodo_id=periodo_id,
        ),
        periodos=MotorAvaliacaoEscolar.periodos(
            escola_id=current_user.escola_id
        ),
        periodo_id=periodo_id,
        modo_professor=MotorFrequenciaEscolar.e_professor(current_user),
    )


@academico_bp.route('/nucleo/frequencia/abrir', methods=['POST'])
@login_required
@utilizador_escolar_required
def nucleo_abrir_chamada():
    resultado = MotorFrequenciaEscolar.abrir_aula(
        escola_id=current_user.escola_id,
        horario_id=request.form.get('horario_id', type=int),
        data_aula=request.form.get('data_aula'),
        utilizador=current_user,
    )
    _flash_resultado(resultado)
    if resultado['sucesso'] and resultado.get('objeto'):
        return redirect(url_for(
            'academico.nucleo_chamada',
            aula_id=resultado['objeto'].id,
        ))
    return redirect(url_for('academico.nucleo_frequencia'))


@academico_bp.route('/nucleo/frequencia/aulas/<int:aula_id>', methods=['GET', 'POST'])
@login_required
@utilizador_escolar_required
def nucleo_chamada(aula_id):
    aula = MotorFrequenciaEscolar.obter_aula(
        escola_id=current_user.escola_id,
        aula_id=aula_id,
    )
    if aula is None:
        abort(404)

    pode_editar = MotorFrequenciaEscolar.pode_operar_aula(
        escola_id=current_user.escola_id,
        aula=aula,
        utilizador=current_user,
    )
    pode_consultar = pode_editar or (
        not MotorFrequenciaEscolar.e_professor(current_user)
        and current_user.possui_permissao('ACADEMICO_VER')
    )
    if not pode_consultar:
        abort(403)

    if request.method == 'POST':
        if not pode_editar:
            abort(403)
        resultado = MotorFrequenciaEscolar.guardar_frequencia(
            escola_id=current_user.escola_id,
            aula_id=aula.id,
            dados=request.form,
            utilizador=current_user,
        )
        _flash_resultado(resultado)
        return redirect(url_for('academico.nucleo_chamada', aula_id=aula.id))

    return render_template(
        'academico/nucleo/chamada.html',
        escola=current_user.escola,
        aula=aula,
        pode_editar=pode_editar and aula.estado != 'fechada',
        pode_justificar=MotorFrequenciaEscolar.pode_justificar(current_user),
    )


@academico_bp.route('/nucleo/frequencia/aulas/<int:aula_id>/fechar', methods=['POST'])
@login_required
@utilizador_escolar_required
def nucleo_fechar_chamada(aula_id):
    resultado = MotorFrequenciaEscolar.fechar_aula(
        escola_id=current_user.escola_id,
        aula_id=aula_id,
        utilizador=current_user,
    )
    _flash_resultado(resultado)
    return redirect(url_for('academico.nucleo_chamada', aula_id=aula_id))


@academico_bp.route('/nucleo/frequencia/registos/<int:frequencia_id>/justificar', methods=['POST'])
@login_required
@utilizador_escolar_required
def nucleo_justificar_falta(frequencia_id):
    resultado = MotorFrequenciaEscolar.justificar_falta(
        escola_id=current_user.escola_id, frequencia_id=frequencia_id,
        dados=request.form, utilizador=current_user,
    )
    _flash_resultado(resultado)
    aula_id=request.form.get('aula_id', type=int)
    return redirect(url_for('academico.nucleo_chamada', aula_id=aula_id))


@academico_bp.route('/nucleo/frequencia/registos/<int:frequencia_id>/reverter-justificacao', methods=['POST'])
@login_required
@utilizador_escolar_required
def nucleo_reverter_justificacao(frequencia_id):
    resultado = MotorFrequenciaEscolar.reverter_justificacao(
        escola_id=current_user.escola_id, frequencia_id=frequencia_id, utilizador=current_user,
    )
    _flash_resultado(resultado)
    aula_id=request.form.get('aula_id', type=int)
    return redirect(url_for('academico.nucleo_chamada', aula_id=aula_id))

@academico_bp.route('/nucleo/frequencia/relatorio')
@login_required
@utilizador_escolar_required
def nucleo_relatorio_frequencia():
    if not MotorFrequenciaEscolar.pode_monitorar(current_user):
        abort(403)
    periodo_id = request.args.get('periodo_letivo_id', type=int)
    turma_id = request.args.get('turma_id', type=int)
    disciplina_id = request.args.get('disciplina_id', type=int)
    aluno_id = request.args.get('aluno_id', type=int)
    mes = request.args.get('mes') or None
    relatorio = MotorFrequenciaEscolar.relatorio_assiduidade(
        escola_id=current_user.escola_id, utilizador=current_user,
        periodo_id=periodo_id, mes=mes, turma_id=turma_id,
        disciplina_id=disciplina_id, aluno_id=aluno_id,
    )
    opcoes = MotorFrequenciaEscolar.filtros_relatorio(
        escola_id=current_user.escola_id, utilizador=current_user
    )
    return render_template(
        'academico/nucleo/relatorio_frequencia.html',
        escola=current_user.escola, relatorio=relatorio, opcoes=opcoes,
        periodos=MotorAvaliacaoEscolar.periodos(escola_id=current_user.escola_id),
        filtros={
            'periodo_letivo_id':periodo_id, 'turma_id':turma_id,
            'disciplina_id':disciplina_id, 'aluno_id':aluno_id, 'mes':mes,
        },
        modo_professor=MotorFrequenciaEscolar.e_professor(current_user),
    )


@academico_bp.route('/nucleo/frequencia/aulas/<int:aula_id>/reabrir', methods=['POST'])
@login_required
@utilizador_escolar_required
def nucleo_reabrir_chamada(aula_id):
    resultado = MotorFrequenciaEscolar.reabrir_aula(
        escola_id=current_user.escola_id, aula_id=aula_id,
        motivo=request.form.get('motivo'), utilizador=current_user,
    )
    _flash_resultado(resultado)
    return redirect(url_for('academico.nucleo_chamada', aula_id=aula_id))

@academico_bp.route(
    "/nucleo/encerramento-academico"
)
@login_required
@utilizador_escolar_required
@permissao_required("ACADEMICO_GERIR")
def nucleo_encerramento_academico():
    from app.models import Matricula

    escola_id = current_user.escola_id

    matricula_id = request.args.get(
        "matricula_id",
        type=int,
    )

    matriculas = (
        db.session.execute(
            db.select(
                Matricula
            ).where(
                Matricula.escola_id
                == escola_id,
                Matricula.estado
                == "ativa",
            ).order_by(
                Matricula.ano_letivo_id.desc(),
                Matricula.classe_id.asc(),
                Matricula.aluno_id.asc(),
            )
        )
        .scalars()
        .all()
    )

    matricula_selecionada = None
    analise = None
    recursos = None

    if matricula_id:
        matricula_selecionada = db.session.get(
            Matricula,
            matricula_id,
        )

        if (
            matricula_selecionada is None
            or matricula_selecionada.escola_id
            != escola_id
        ):
            abort(404)

        analise = (
            MotorEncerramentoAcademico
            .analisar(
                escola_id=escola_id,
                matricula_id=matricula_id,
                utilizador=current_user,
            )
        )

        if (
            analise.get("sucesso")
            and not analise.get("ja_encerrado")
            and analise.get("resultado_final") == "recurso"
        ):
            recursos = MotorEncerramentoAcademico.recursos_da_matricula(
                escola_id=escola_id,
                matricula_id=matricula_id,
                utilizador=current_user,
            )

    return render_template(
        "academico/nucleo/encerramento_academico.html",
        escola=current_user.escola,
        matriculas=matriculas,
        matricula_selecionada=matricula_selecionada,
        analise=analise,
        recursos=recursos,
    )


@academico_bp.route(
    "/nucleo/encerramento-academico/"
    "<int:matricula_id>/encerrar",
    methods=["POST"],
)
@login_required
@utilizador_escolar_required
@permissao_required("ACADEMICO_GERIR")
def nucleo_encerrar_matricula_academica(
    matricula_id,
):
    resultado = (
        MotorEncerramentoAcademico
        .encerrar(
            escola_id=current_user.escola_id,
            matricula_id=matricula_id,
            utilizador=current_user,
            observacoes=request.form.get(
                "observacoes"
            ),
            preparar_proxima_matricula=(
                request.form.get(
                    "preparar_proxima_matricula"
                )
                == "1"
            ),
            turma_id=request.form.get(
                "turma_id"
            ),
        )
    )

    _flash_resultado(
        resultado
    )

    return redirect(
        url_for(
            "academico.nucleo_encerramento_academico",
            matricula_id=matricula_id,
        )
    )

@academico_bp.route(
    "/nucleo/encerramento-academico/"
    "<int:matricula_id>/recurso/"
    "<int:oferta_disciplina_id>",
    methods=["POST"],
)
@login_required
@utilizador_escolar_required
@permissao_required("ACADEMICO_GERIR")
def nucleo_lancar_resultado_recurso(
    matricula_id,
    oferta_disciplina_id,
):
    resultado = MotorEncerramentoAcademico.lancar_resultado_recurso(
        escola_id=current_user.escola_id,
        matricula_id=matricula_id,
        oferta_turma_disciplina_id=oferta_disciplina_id,
        nota=request.form.get("nota"),
        utilizador=current_user,
        observacoes=request.form.get("observacoes"),
    )

    _flash_resultado(resultado)

    return redirect(
        url_for(
            "academico.nucleo_encerramento_academico",
            matricula_id=matricula_id,
        )
    )

@academico_bp.route(
    "/nucleo/historico-academico"
)
@login_required
@utilizador_escolar_required
@permissao_required("ACADEMICO_VER")
def nucleo_historico_academico():

    aluno_id = request.args.get(
        "aluno_id",
        type=int,
    )

    historico = None

    if aluno_id:
        historico = (
            MotorHistoricoAcademico
            .obter(
                escola_id=current_user.escola_id,
                aluno_id=aluno_id,
            )
        )

    return render_template(
        "academico/nucleo/historico_academico.html",
        escola=current_user.escola,
        alunos=(
            MotorHistoricoAcademico
            .listar_alunos_com_historico(
                escola_id=current_user.escola_id
            )
        ),
        aluno_id=aluno_id,
        historico=historico,
    )


