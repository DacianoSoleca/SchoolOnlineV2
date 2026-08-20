from pathlib import Path
from flask import abort, flash, redirect, render_template, request, send_file, url_for
from flask_login import current_user, login_required
from app.decorators import utilizador_escolar_required
from app.extensions import db
from app.mural import mural_bp
from app.models import Turma, MuralAnexo
from app.services.mural_service import MuralService
from app.services.mensagem_storage_service import MensagemStorageService


def _perfil():
    return str(getattr(getattr(current_user, "perfil", None), "codigo", "") or "").strip().upper()


def _pode_publicar():
    return _perfil() != "ALUNO"


def _pode_moderar():
    return _perfil() in {"DIRETOR", "DIRECTOR", "SUPERADMIN", "ADMIN", "ADMINISTRADOR"}


@mural_bp.route("/", methods=["GET", "POST"])
@login_required
@utilizador_escolar_required
def feed():
    if request.method == "POST":
        if not _pode_publicar():
            abort(403)
        anexo_dados = None
        arquivo = request.files.get("anexo")
        if arquivo and arquivo.filename:
            anexo_dados = MensagemStorageService.guardar(arquivo)
            if not anexo_dados["sucesso"]:
                flash(anexo_dados["mensagem"], "danger")
                return redirect(url_for("mural.feed"))
        resultado = MuralService.criar(
            escola_id=current_user.escola_id,
            autor_id=current_user.id,
            titulo=request.form.get("titulo"),
            conteudo=request.form.get("conteudo"),
            publico=request.form.get("publico"),
            turma_id=request.form.get("turma_id", type=int),
            anexo_dados=anexo_dados,
        )
        if not resultado["sucesso"] and anexo_dados and anexo_dados.get("caminho"):
            Path(anexo_dados["caminho"]).unlink(missing_ok=True)
        flash(resultado["mensagem"], "success" if resultado["sucesso"] else "danger")
        return redirect(url_for("mural.feed"))

    turmas = db.session.execute(db.select(Turma).where(Turma.escola_id == current_user.escola_id).order_by(Turma.nome.asc())).scalars().all()
    publicacoes = MuralService.listar(current_user.escola_id, current_user.id, _perfil())
    return render_template("mural/feed.html", escola=current_user.escola, publicacoes=publicacoes, turmas=turmas, pode_publicar=_pode_publicar(), pode_moderar=_pode_moderar())


@mural_bp.route("/<int:publicacao_id>/comentar", methods=["POST"])
@login_required
@utilizador_escolar_required
def comentar(publicacao_id):
    resultado = MuralService.comentar(current_user.escola_id, publicacao_id, current_user.id, request.form.get("conteudo"))
    flash(resultado["mensagem"], "success" if resultado["sucesso"] else "danger")
    return redirect(url_for("mural.feed") + f"#publicacao-{publicacao_id}")


@mural_bp.route("/<int:publicacao_id>/reagir", methods=["POST"])
@login_required
@utilizador_escolar_required
def reagir(publicacao_id):
    MuralService.reagir(current_user.escola_id, publicacao_id, current_user.id, request.form.get("emoji"))
    return redirect(url_for("mural.feed") + f"#publicacao-{publicacao_id}")


@mural_bp.route("/<int:publicacao_id>/remover", methods=["POST"])
@login_required
@utilizador_escolar_required
def remover(publicacao_id):
    resultado = MuralService.remover(current_user.escola_id, publicacao_id, current_user.id, _pode_moderar())
    flash(resultado["mensagem"], "success" if resultado["sucesso"] else "danger")
    return redirect(url_for("mural.feed"))


@mural_bp.route("/anexo/<int:anexo_id>")
@login_required
@utilizador_escolar_required
def anexo(anexo_id):
    item = db.session.execute(db.select(MuralAnexo).join(MuralAnexo.publicacao).where(MuralAnexo.id == anexo_id)).scalar_one_or_none()
    if item is None or item.publicacao.escola_id != current_user.escola_id or item.publicacao.estado != "ativo":
        abort(404)
    return send_file(item.caminho, mimetype=item.mime_type, download_name=item.nome_original, as_attachment=item.tipo != "imagem")
