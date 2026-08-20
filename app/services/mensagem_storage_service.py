import os
import uuid
from pathlib import Path

from flask import current_app
from werkzeug.utils import secure_filename


class MensagemStorageService:
    EXTENSOES_PERMITIDAS = {
        ".pdf",
        ".png",
        ".jpg",
        ".jpeg",
        ".webp",
        ".doc",
        ".docx",
        ".xls",
        ".xlsx",
        ".ppt",
        ".pptx",
        ".mp3",
        ".m4a",
        ".wav",
        ".ogg",
        ".webm",
    }

    @staticmethod
    def pasta_base():
        pasta = current_app.config.get(
            "MENSAGENS_UPLOAD_FOLDER"
        )

        if not pasta:
            pasta = os.path.join(
                current_app.instance_path,
                "mensagens_uploads",
            )

        Path(pasta).mkdir(
            parents=True,
            exist_ok=True,
        )

        return Path(pasta)

    @staticmethod
    def guardar(file_storage):
        if (
            file_storage is None
            or not getattr(file_storage, "filename", None)
        ):
            return {
                "sucesso": False,
                "mensagem": "Nenhum ficheiro recebido.",
            }

        nome_original = secure_filename(
            file_storage.filename
        )

        extensao = Path(
            nome_original
        ).suffix.lower()

        if extensao not in MensagemStorageService.EXTENSOES_PERMITIDAS:
            return {
                "sucesso": False,
                "mensagem": "Tipo de ficheiro não permitido.",
            }

        nome_guardado = (
            f"{uuid.uuid4().hex}{extensao}"
        )

        destino = (
            MensagemStorageService.pasta_base()
            / nome_guardado
        )

        file_storage.save(destino)

        tamanho = destino.stat().st_size

        limite = int(
            current_app.config.get(
                "MENSAGENS_UPLOAD_MAX_BYTES",
                20 * 1024 * 1024,
            )
        )

        if tamanho > limite:
            try:
                destino.unlink()
            except OSError:
                pass

            return {
                "sucesso": False,
                "mensagem": "O ficheiro ultrapassa o limite permitido.",
            }

        mime_type = getattr(
            file_storage,
            "mimetype",
            None,
        )

        tipo = "arquivo"

        if mime_type:
            if mime_type.startswith("image/"):
                tipo = "imagem"
            elif mime_type.startswith("audio/"):
                tipo = "audio"

        return {
            "sucesso": True,
            "nome_original": nome_original,
            "nome_guardado": nome_guardado,
            "caminho": str(destino),
            "mime_type": mime_type,
            "tamanho_bytes": tamanho,
            "tipo": tipo,
        }
