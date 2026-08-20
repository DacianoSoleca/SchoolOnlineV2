import html
import re
import unicodedata
from html.parser import HTMLParser
from urllib.request import Request, urlopen

from flask import current_app
from sqlalchemy.exc import SQLAlchemyError

from app.extensions import db
from app.models import (
    Municipio,
    Provincia,
)


class _ExtratorTextoHTML(HTMLParser):

    def __init__(self):
        super().__init__()

        self.partes = []

    def handle_data(self, data):

        texto = str(data or "").strip()

        if texto:
            self.partes.append(texto)

    def obter_texto(self):

        return "\n".join(
            self.partes
        )


class LocalizacaoSyncService:
    """
    Sincronizador da Divisão Político-Administrativa
    de Angola.

    Regras de segurança:
    - nunca substitui o catálogo por dados incompletos;
    - exige 21 províncias;
    - exige exatamente 326 municípios;
    - faz upsert em vez de criar duplicados;
    - utiliza códigos estáveis;
    - toda a operação termina num único commit.
    """

    URL_LEI_DPA = (
        "https://www.angolex.com/paginas/leis/"
        "lei-da-divisao-politico-administrativa-14a-24a.html"
    )

    TOTAL_PROVINCIAS_ESPERADO = 21
    TOTAL_MUNICIPIOS_ESPERADO = 326

    # Códigos internos que já utilizámos no sistema.
    CODIGOS_PROVINCIAS = {
        "bengo": "BGO",
        "benguela": "BGU",
        "bie": "BIE",
        "cabinda": "CAB",
        "cuando": "CCU",
        "cubango": "CUB",
        "cuanza norte": "CNN",
        "cuanza sul": "CUS",
        "cunene": "CNO",
        "huambo": "HUA",
        "huila": "HUI",
        "icolo e bengo": "IBE",
        "luanda": "LUA",
        "lunda norte": "LNO",
        "lunda sul": "LSU",
        "malanje": "MAL",
        "moxico": "MOX",
        "moxico leste": "MLE",
        "namibe": "NAM",
        "uige": "UIG",
        "zaire": "ZAI",
    }

    # =========================================================
    # NORMALIZAÇÃO
    # =========================================================

    @staticmethod
    def normalizar_texto(valor):

        valor = str(
            valor or ""
        ).strip()

        valor = unicodedata.normalize(
            "NFKD",
            valor,
        )

        valor = "".join(
            caractere
            for caractere in valor
            if not unicodedata.combining(
                caractere
            )
        )

        valor = valor.lower()

        valor = valor.replace(
            "-",
            " ",
        )

        valor = re.sub(
            r"\s+",
            " ",
            valor,
        )

        return valor.strip()

    @staticmethod
    def slug_codigo(valor):

        valor = (
            LocalizacaoSyncService
            .normalizar_texto(
                valor
            )
        )

        valor = re.sub(
            r"[^a-z0-9]+",
            "_",
            valor,
        )

        return (
            valor
            .strip("_")
            .upper()
        )

    @staticmethod
    def limpar_nome_municipio(nome):

        nome = html.unescape(
            str(nome or "")
        )

        nome = re.sub(
            r"\s+",
            " ",
            nome,
        ).strip()

        # Remove artigo apenas quando aparece
        # como parte da redação:
        # Município do Cazengo -> Cazengo
        # Município da Banga -> Banga
        # Município de Malanje -> Malanje
        for prefixo in (
            "do ",
            "da ",
            "dos ",
            "das ",
            "de ",
        ):

            if nome.lower().startswith(
                prefixo
            ):
                nome = nome[
                    len(prefixo):
                ].strip()

                break

        return nome

    # =========================================================
    # DOWNLOAD
    # =========================================================

    @staticmethod
    def obter_html_fonte():

        requisicao = Request(
            LocalizacaoSyncService.URL_LEI_DPA,
            headers={
                "User-Agent": (
                    "GestaoEscolarV2/"
                    "LocalizacaoSync"
                ),
                "Accept": (
                    "text/html,"
                    "application/xhtml+xml"
                ),
            },
        )

        with urlopen(
            requisicao,
            timeout=30,
        ) as resposta:

            conteudo = resposta.read()

        return conteudo.decode(
            "utf-8",
            errors="replace",
        )

    # =========================================================
    # EXTRAÇÃO
    # =========================================================

    @staticmethod
    def extrair_catalogo(html_documento):
        """
        Extrai capítulos provinciais e municípios
        presentes na Lei.

        Retorno:

        {
            "Cabinda": [
                "Cabinda",
                ...
            ],
            ...
        }
        """

        parser = _ExtratorTextoHTML()

        parser.feed(
            html_documento
        )

        texto = parser.obter_texto()

        linhas = [
            linha.strip()
            for linha in texto.splitlines()
            if linha.strip()
        ]

        catalogo = {}

        provincia_atual = None

        padrao_provincia = re.compile(
            (
                r"CAP[IÍ]TULO\s+"
                r"[IVXLCDM]+\s*-\s*"
                r"Prov[ií]ncia\s+"
                r"(?:de|do|da)\s+(.+)$"
            ),
            re.IGNORECASE,
        )

        padrao_municipio = re.compile(
            (
                r"Artigo\s+\d+\.?[º°]?\s*-\s*"
                r"Munic[ií]pio\s+(.+)$"
            ),
            re.IGNORECASE,
        )

        for linha in linhas:

            correspondencia_provincia = (
                padrao_provincia.search(
                    linha
                )
            )

            if correspondencia_provincia:

                nome_provincia = (
                    correspondencia_provincia
                    .group(1)
                    .strip()
                )

                chave = (
                    LocalizacaoSyncService
                    .normalizar_texto(
                        nome_provincia
                    )
                )

                if (
                    chave
                    in LocalizacaoSyncService
                    .CODIGOS_PROVINCIAS
                ):

                    provincia_atual = chave

                    catalogo.setdefault(
                        chave,
                        [],
                    )

                else:
                    provincia_atual = None

                continue

            if provincia_atual is None:
                continue

            correspondencia_municipio = (
                padrao_municipio.search(
                    linha
                )
            )

            if not correspondencia_municipio:
                continue

            nome = (
                LocalizacaoSyncService
                .limpar_nome_municipio(
                    correspondencia_municipio
                    .group(1)
                )
            )

            if not nome:
                continue

            # A tabela de conteúdos e o corpo da Lei
            # podem repetir o mesmo município.
            nomes_existentes = {
                LocalizacaoSyncService
                .normalizar_texto(
                    item
                )
                for item in catalogo[
                    provincia_atual
                ]
            }

            if (
                LocalizacaoSyncService
                .normalizar_texto(
                    nome
                )
                not in nomes_existentes
            ):
                catalogo[
                    provincia_atual
                ].append(
                    nome
                )

        return catalogo

    # =========================================================
    # VALIDAÇÃO
    # =========================================================

    @staticmethod
    def validar_catalogo(
        catalogo,
    ):

        provincias_encontradas = (
            len(catalogo)
        )

        total_municipios = sum(
            len(municipios)
            for municipios
            in catalogo.values()
        )

        provincias_faltando = sorted(
            set(
                LocalizacaoSyncService
                .CODIGOS_PROVINCIAS
                .keys()
            )
            - set(
                catalogo.keys()
            )
        )

        if (
            provincias_encontradas
            != LocalizacaoSyncService
            .TOTAL_PROVINCIAS_ESPERADO
        ):
            return {
                "sucesso": False,
                "mensagem": (
                    "A fonte não retornou todas "
                    "as 21 províncias."
                ),
                "provincias": (
                    provincias_encontradas
                ),
                "municipios": (
                    total_municipios
                ),
                "provincias_faltando": (
                    provincias_faltando
                ),
            }

        if (
            total_municipios
            != LocalizacaoSyncService
            .TOTAL_MUNICIPIOS_ESPERADO
        ):
            return {
                "sucesso": False,
                "mensagem": (
                    "A fonte não retornou os "
                    "326 municípios esperados. "
                    "Nenhuma alteração será "
                    "gravada."
                ),
                "provincias": (
                    provincias_encontradas
                ),
                "municipios": (
                    total_municipios
                ),
                "provincias_faltando": (
                    provincias_faltando
                ),
            }

        return {
            "sucesso": True,
            "provincias": (
                provincias_encontradas
            ),
            "municipios": (
                total_municipios
            ),
            "provincias_faltando": [],
        }

    # =========================================================
    # SINCRONIZAÇÃO
    # =========================================================

    @staticmethod
    def sincronizar():

        try:

            html_documento = (
                LocalizacaoSyncService
                .obter_html_fonte()
            )

            catalogo = (
                LocalizacaoSyncService
                .extrair_catalogo(
                    html_documento
                )
            )

            validacao = (
                LocalizacaoSyncService
                .validar_catalogo(
                    catalogo
                )
            )

            if not validacao[
                "sucesso"
            ]:

                return validacao

            provincias_criadas = 0
            provincias_atualizadas = 0

            municipios_criados = 0
            municipios_atualizados = 0

            # ---------------------------------------------
            # PROVÍNCIAS
            # ---------------------------------------------

            provincias_por_chave = {}

            for ordem, chave in enumerate(
                LocalizacaoSyncService
                .CODIGOS_PROVINCIAS
                .keys(),
                start=1,
            ):

                codigo = (
                    LocalizacaoSyncService
                    .CODIGOS_PROVINCIAS[
                        chave
                    ]
                )

                provincia = (
                    db.session.execute(
                        db.select(
                            Provincia
                        ).where(
                            Provincia.codigo
                            == codigo
                        )
                    )
                    .scalar_one_or_none()
                )

                # Recuperamos o nome conforme já
                # existente no banco quando possível.
                nome_padrao = (
                    chave.title()
                )

                nomes_especiais = {
                    "bie": "Bié",
                    "cuanza norte": (
                        "Cuanza Norte"
                    ),
                    "cuanza sul": (
                        "Cuanza Sul"
                    ),
                    "huila": "Huíla",
                    "icolo e bengo": (
                        "Icolo e Bengo"
                    ),
                    "lunda norte": (
                        "Lunda Norte"
                    ),
                    "lunda sul": (
                        "Lunda Sul"
                    ),
                    "moxico leste": (
                        "Moxico Leste"
                    ),
                    "uige": "Uíge",
                }

                nome_padrao = (
                    nomes_especiais.get(
                        chave,
                        nome_padrao,
                    )
                )

                if provincia is None:

                    provincia = Provincia(
                        codigo=codigo,
                        nome=nome_padrao,
                        estado="ativo",
                        ordem=ordem,
                    )

                    db.session.add(
                        provincia
                    )

                    db.session.flush()

                    provincias_criadas += 1

                else:

                    provincia.nome = (
                        nome_padrao
                    )

                    provincia.estado = (
                        "ativo"
                    )

                    provincia.ordem = ordem

                    provincias_atualizadas += 1

                provincias_por_chave[
                    chave
                ] = provincia

            # ---------------------------------------------
            # MUNICÍPIOS
            # ---------------------------------------------

            for chave_provincia, nomes in (
                catalogo.items()
            ):

                provincia = (
                    provincias_por_chave[
                        chave_provincia
                    ]
                )

                codigo_provincia = (
                    provincia.codigo
                )

                for ordem, nome in enumerate(
                    nomes,
                    start=1,
                ):

                    slug = (
                        LocalizacaoSyncService
                        .slug_codigo(
                            nome
                        )
                    )

                    codigo_municipio = (
                        f"{codigo_provincia}-"
                        f"{slug}"
                    )

                    municipio = (
                        db.session.execute(
                            db.select(
                                Municipio
                            ).where(
                                Municipio.codigo
                                == codigo_municipio
                            )
                        )
                        .scalar_one_or_none()
                    )

                    if municipio is None:

                        municipio = Municipio(
                            provincia_id=(
                                provincia.id
                            ),
                            codigo=(
                                codigo_municipio
                            ),
                            nome=nome,
                            estado="ativo",
                            ordem=ordem,
                        )

                        db.session.add(
                            municipio
                        )

                        municipios_criados += 1

                    else:

                        municipio.provincia_id = (
                            provincia.id
                        )

                        municipio.nome = nome

                        municipio.estado = (
                            "ativo"
                        )

                        municipio.ordem = ordem

                        municipios_atualizados += 1

            db.session.flush()

            # ---------------------------------------------
            # VALIDAÇÃO FINAL NO BANCO
            # ---------------------------------------------

            total_provincias_banco = (
                db.session.scalar(
                    db.select(
                        db.func.count(
                            Provincia.id
                        )
                    ).where(
                        Provincia.estado
                        == "ativo"
                    )
                )
                or 0
            )

            total_municipios_banco = (
                db.session.scalar(
                    db.select(
                        db.func.count(
                            Municipio.id
                        )
                    ).where(
                        Municipio.estado
                        == "ativo"
                    )
                )
                or 0
            )

            if (
                total_provincias_banco != 21
                or total_municipios_banco
                != 326
            ):

                db.session.rollback()

                return {
                    "sucesso": False,
                    "mensagem": (
                        "A validação final do "
                        "catálogo falhou. "
                        "Nenhuma alteração foi "
                        "confirmada."
                    ),
                    "provincias": (
                        total_provincias_banco
                    ),
                    "municipios": (
                        total_municipios_banco
                    ),
                }

            db.session.commit()

            return {
                "sucesso": True,
                "mensagem": (
                    "Catálogo territorial de "
                    "Angola sincronizado "
                    "com sucesso."
                ),
                "provincias": 21,
                "municipios": 326,
                "provincias_criadas": (
                    provincias_criadas
                ),
                "provincias_atualizadas": (
                    provincias_atualizadas
                ),
                "municipios_criados": (
                    municipios_criados
                ),
                "municipios_atualizados": (
                    municipios_atualizados
                ),
            }

        except SQLAlchemyError as erro:

            db.session.rollback()

            current_app.logger.exception(
                (
                    "Erro de base de dados na "
                    "sincronização territorial: %s"
                ),
                erro,
            )

            return {
                "sucesso": False,
                "mensagem": (
                    "Erro de base de dados durante "
                    "a sincronização."
                ),
            }

        except Exception as erro:

            db.session.rollback()

            current_app.logger.exception(
                (
                    "Erro na sincronização "
                    "territorial de Angola: %s"
                ),
                erro,
            )

            return {
                "sucesso": False,
                "mensagem": (
                    "Não foi possível obter ou "
                    "processar o catálogo "
                    "territorial."
                ),
                "erro": str(erro),
            }