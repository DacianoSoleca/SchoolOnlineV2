from decimal import Decimal, InvalidOperation
import re

from sqlalchemy import func
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from app.extensions import db
from app.models import Plano, RecursoPlano
from app.services.auditoria_service import AuditoriaService


class PlanoService:
    """
    Serviço central de gestão dos planos comerciais.

    Nenhuma rota deve criar ou alterar diretamente os modelos
    Plano ou RecursoPlano.
    """

    TIPOS_VALOR = {
        "booleano",
        "inteiro",
        "decimal",
        "texto",
    }

    TIPOS_CONTROLE = {
        "funcionalidade",
        "quantidade_atual",
        "consumo_periodico",
        "armazenamento",
    }

    PERIODICIDADES = {
        "nenhuma",
        "diaria",
        "mensal",
        "anual",
        "assinatura",
    }

    @staticmethod
    def validar_superadmin(superadmin):
        if superadmin is None:
            return {
                "sucesso": False,
                "mensagem": "SuperAdmin não informado.",
            }

        if not getattr(
            superadmin,
            "is_authenticated",
            False,
        ):
            return {
                "sucesso": False,
                "mensagem": (
                    "O utilizador responsável não está autenticado."
                ),
            }

        if not superadmin.e_superadmin:
            return {
                "sucesso": False,
                "mensagem": (
                    "Apenas um SuperAdmin pode gerir os planos."
                ),
            }

        if not superadmin.is_active:
            return {
                "sucesso": False,
                "mensagem": (
                    "O SuperAdmin encontra-se inativo ou bloqueado."
                ),
            }

        return {
            "sucesso": True,
        }

    @staticmethod
    def normalizar_texto(valor):
        if valor is None:
            return None

        valor = str(valor).strip()

        return valor or None

    @staticmethod
    def normalizar_codigo(valor):
        valor = PlanoService.normalizar_texto(valor)

        if not valor:
            return None

        valor = valor.upper()

        valor = re.sub(
            r"[^A-Z0-9_-]",
            "_",
            valor,
        )

        valor = re.sub(
            r"_+",
            "_",
            valor,
        )

        return valor.strip("_") or None

    @staticmethod
    def converter_inteiro(
        valor,
        *,
        campo,
        minimo=None,
    ):
        try:
            convertido = int(valor)

        except (TypeError, ValueError):
            raise ValueError(
                f"O campo {campo} deve ser um número inteiro."
            )

        if minimo is not None and convertido < minimo:
            raise ValueError(
                f"O campo {campo} deve ser igual ou superior a {minimo}."
            )

        return convertido

    @staticmethod
    def converter_decimal(
        valor,
        *,
        campo,
        minimo=None,
    ):
        try:
            convertido = Decimal(
                str(valor)
            ).quantize(
                Decimal("0.01")
            )

        except (
            TypeError,
            ValueError,
            InvalidOperation,
        ):
            raise ValueError(
                f"O campo {campo} possui um valor inválido."
            )

        if minimo is not None and convertido < minimo:
            raise ValueError(
                f"O campo {campo} deve ser igual ou superior a {minimo}."
            )

        return convertido

    @staticmethod
    def normalizar_booleano(valor):
        return str(valor).strip().lower() in {
            "1",
            "true",
            "sim",
            "yes",
            "on",
            "ativo",
        }

    @staticmethod
    def validar_dados_plano(dados):
        codigo = PlanoService.normalizar_codigo(
            dados.get("codigo")
        )

        nome = PlanoService.normalizar_texto(
            dados.get("nome")
        )

        descricao = PlanoService.normalizar_texto(
            dados.get("descricao")
        )

        moeda = (
            PlanoService.normalizar_texto(
                dados.get("moeda")
            )
            or "AOA"
        ).upper()

        if not codigo:
            return {
                "sucesso": False,
                "mensagem": "Informe um código válido para o plano.",
            }

        if len(codigo) < 3:
            return {
                "sucesso": False,
                "mensagem": (
                    "O código do plano deve possuir pelo menos "
                    "3 caracteres."
                ),
            }

        if not nome:
            return {
                "sucesso": False,
                "mensagem": "Informe o nome do plano.",
            }

        if len(nome) < 3:
            return {
                "sucesso": False,
                "mensagem": (
                    "O nome do plano deve possuir pelo menos "
                    "3 caracteres."
                ),
            }

        try:
            limite_alunos = PlanoService.converter_inteiro(
                dados.get("limite_alunos"),
                campo="Limite de alunos",
                minimo=1,
            )

            duracao_dias = PlanoService.converter_inteiro(
                dados.get("duracao_dias"),
                campo="Duração",
                minimo=1,
            )

            carencia_dias = PlanoService.converter_inteiro(
                dados.get("carencia_dias", 0),
                campo="Dias de carência",
                minimo=0,
            )

            ordem_exibicao = PlanoService.converter_inteiro(
                dados.get("ordem_exibicao", 0),
                campo="Ordem de exibição",
                minimo=0,
            )

            valor = PlanoService.converter_decimal(
                dados.get("valor"),
                campo="Valor",
                minimo=Decimal("0"),
            )

        except ValueError as erro:
            return {
                "sucesso": False,
                "mensagem": str(erro),
            }

        return {
            "sucesso": True,
            "dados": {
                "codigo": codigo,
                "nome": nome,
                "descricao": descricao,
                "limite_alunos": limite_alunos,
                "duracao_dias": duracao_dias,
                "carencia_dias": carencia_dias,
                "valor": valor,
                "moeda": moeda,
                "destaque": PlanoService.normalizar_booleano(
                    dados.get("destaque")
                ),
                "ordem_exibicao": ordem_exibicao,
            },
        }

    @staticmethod
    def validar_recurso(dados):
        codigo = PlanoService.normalizar_codigo(
            dados.get("codigo")
        )

        nome = PlanoService.normalizar_texto(
            dados.get("nome")
        )

        descricao = PlanoService.normalizar_texto(
            dados.get("descricao")
        )

        tipo_valor = (
            PlanoService.normalizar_texto(
                dados.get("tipo_valor")
            )
            or "booleano"
        ).lower()

        tipo_controle = (
            PlanoService.normalizar_texto(
                dados.get("tipo_controle")
            )
            or "funcionalidade"
        ).lower()

        periodicidade = (
            PlanoService.normalizar_texto(
                dados.get("periodicidade")
            )
            or "nenhuma"
        ).lower()

        unidade = PlanoService.normalizar_texto(
            dados.get("unidade")
        )

        valor = PlanoService.normalizar_texto(
            dados.get("valor")
        )

        if not codigo:
            return {
                "sucesso": False,
                "mensagem": (
                    "Todos os recursos devem possuir um código."
                ),
            }

        if not nome:
            return {
                "sucesso": False,
                "mensagem": (
                    f"Informe o nome do recurso {codigo}."
                ),
            }

        if tipo_valor not in PlanoService.TIPOS_VALOR:
            return {
                "sucesso": False,
                "mensagem": (
                    f"O recurso {codigo} possui um tipo de valor inválido."
                ),
            }

        if tipo_controle not in PlanoService.TIPOS_CONTROLE:
            return {
                "sucesso": False,
                "mensagem": (
                    f"O recurso {codigo} possui um tipo de controlo inválido."
                ),
            }

        if periodicidade not in PlanoService.PERIODICIDADES:
            return {
                "sucesso": False,
                "mensagem": (
                    f"O recurso {codigo} possui uma periodicidade inválida."
                ),
            }

        if valor is None:
            return {
                "sucesso": False,
                "mensagem": (
                    f"Informe o valor do recurso {codigo}."
                ),
            }

        if tipo_valor == "booleano":
            valor_normalizado = (
                "true"
                if PlanoService.normalizar_booleano(valor)
                else "false"
            )

        elif tipo_valor == "inteiro":
            try:
                valor_normalizado = str(
                    PlanoService.converter_inteiro(
                        valor,
                        campo=f"Valor do recurso {codigo}",
                        minimo=0,
                    )
                )

            except ValueError as erro:
                return {
                    "sucesso": False,
                    "mensagem": str(erro),
                }

        elif tipo_valor == "decimal":
            try:
                valor_normalizado = str(
                    PlanoService.converter_decimal(
                        valor,
                        campo=f"Valor do recurso {codigo}",
                        minimo=Decimal("0"),
                    )
                )

            except ValueError as erro:
                return {
                    "sucesso": False,
                    "mensagem": str(erro),
                }

        else:
            valor_normalizado = valor

        valor_excedente = dados.get(
            "valor_excedente"
        )

        if valor_excedente in {
            None,
            "",
        }:
            valor_excedente_normalizado = None

        else:
            try:
                valor_excedente_normalizado = (
                    PlanoService.converter_decimal(
                        valor_excedente,
                        campo=(
                            f"Valor excedente do recurso {codigo}"
                        ),
                        minimo=Decimal("0"),
                    )
                )

            except ValueError as erro:
                return {
                    "sucesso": False,
                    "mensagem": str(erro),
                }

        return {
            "sucesso": True,
            "dados": {
                "codigo": codigo,
                "nome": nome,
                "descricao": descricao,
                "tipo_valor": tipo_valor,
                "tipo_controle": tipo_controle,
                "periodicidade": periodicidade,
                "unidade": unidade,
                "valor": valor_normalizado,
                "permite_excedente": (
                    PlanoService.normalizar_booleano(
                        dados.get("permite_excedente")
                    )
                ),
                "valor_excedente": (
                    valor_excedente_normalizado
                ),
                "estado": "ativo",
            },
        }

    @staticmethod
    def listar_planos(
        *,
        pesquisa=None,
        estado=None,
    ):
        try:
            consulta = db.select(Plano)

            pesquisa = PlanoService.normalizar_texto(
                pesquisa
            )

            estado = PlanoService.normalizar_texto(
                estado
            )

            if pesquisa:
                termo = f"%{pesquisa}%"

                consulta = consulta.where(
                    db.or_(
                        Plano.codigo.ilike(termo),
                        Plano.nome.ilike(termo),
                        Plano.descricao.ilike(termo),
                    )
                )

            if estado:
                consulta = consulta.where(
                    Plano.estado == estado
                )

            consulta = consulta.order_by(
                Plano.ordem_exibicao.asc(),
                Plano.valor.asc(),
                Plano.nome.asc(),
            )

            planos = db.session.execute(
                consulta
            ).scalars().unique().all()

            return {
                "sucesso": True,
                "planos": planos,
                "total": len(planos),
            }

        except SQLAlchemyError:
            db.session.rollback()

            return {
                "sucesso": False,
                "mensagem": (
                    "Não foi possível carregar os planos."
                ),
                "planos": [],
                "total": 0,
            }

    @staticmethod
    def obter_plano(
        plano_id,
    ):
        return db.session.get(
            Plano,
            plano_id,
        )

    @staticmethod
    def criar_plano(
        *,
        superadmin,
        dados_plano,
        recursos=None,
    ):
        validacao_superadmin = (
            PlanoService.validar_superadmin(
                superadmin
            )
        )

        if not validacao_superadmin["sucesso"]:
            return validacao_superadmin

        validacao_plano = (
            PlanoService.validar_dados_plano(
                dados_plano
            )
        )

        if not validacao_plano["sucesso"]:
            return validacao_plano

        recursos = recursos or []
        recursos_normalizados = []
        codigos_encontrados = set()

        for recurso in recursos:
            validacao_recurso = (
                PlanoService.validar_recurso(
                    recurso
                )
            )

            if not validacao_recurso["sucesso"]:
                return validacao_recurso

            recurso_normalizado = (
                validacao_recurso["dados"]
            )

            if (
                recurso_normalizado["codigo"]
                == "LIMITE_ALUNOS"
            ):
                continue

            if (
                recurso_normalizado["codigo"]
                in codigos_encontrados
            ):
                return {
                    "sucesso": False,
                    "mensagem": (
                        "Existem recursos duplicados no plano: "
                        f"{recurso_normalizado['codigo']}."
                    ),
                }

            codigos_encontrados.add(
                recurso_normalizado["codigo"]
            )

            recursos_normalizados.append(
                recurso_normalizado
            )

        dados = validacao_plano["dados"]

        try:
            codigo_existente = db.session.execute(
                db.select(Plano.id).where(
                    func.upper(Plano.codigo)
                    == dados["codigo"].upper()
                )
            ).scalar_one_or_none()

            if codigo_existente is not None:
                return {
                    "sucesso": False,
                    "mensagem": (
                        "Já existe um plano com este código."
                    ),
                }

            plano = Plano(
                codigo=dados["codigo"],
                nome=dados["nome"],
                descricao=dados["descricao"],
                limite_alunos=dados["limite_alunos"],
                duracao_dias=dados["duracao_dias"],
                carencia_dias=dados["carencia_dias"],
                valor=dados["valor"],
                moeda=dados["moeda"],
                destaque=dados["destaque"],
                ordem_exibicao=dados["ordem_exibicao"],
                estado="ativo",
            )

            db.session.add(plano)
            db.session.flush()

            for recurso in recursos_normalizados:
                registo = RecursoPlano(
                    plano_id=plano.id,
                    **recurso,
                )

                db.session.add(registo)

            AuditoriaService.registar(
                utilizador=superadmin,
                escola_id=None,
                acao="CRIAR_PLANO",
                modulo="COMERCIAL_PLATAFORMA",
                entidade="Plano",
                entidade_id=plano.id,
                descricao=(
                    f"Plano '{plano.nome}' criado."
                ),
                dados_novos={
                    "id": plano.id,
                    "codigo": plano.codigo,
                    "nome": plano.nome,
                    "limite_alunos": plano.limite_alunos,
                    "duracao_dias": plano.duracao_dias,
                    "carencia_dias": plano.carencia_dias,
                    "valor": str(plano.valor),
                    "moeda": plano.moeda,
                    "recursos": [
                        recurso["codigo"]
                        for recurso in recursos_normalizados
                    ],
                },
                sucesso=True,
            )

            db.session.commit()

            return {
                "sucesso": True,
                "mensagem": "Plano criado com sucesso.",
                "plano": plano,
                "plano_id": plano.id,
            }

        except IntegrityError:
            db.session.rollback()

            return {
                "sucesso": False,
                "mensagem": (
                    "Não foi possível criar o plano devido "
                    "a dados duplicados ou inconsistentes."
                ),
            }

        except SQLAlchemyError:
            db.session.rollback()

            return {
                "sucesso": False,
                "mensagem": (
                    "Ocorreu um erro de base de dados "
                    "ao criar o plano."
                ),
            }

    @staticmethod
    def atualizar_plano(
        *,
        superadmin,
        plano_id,
        dados_plano,
        recursos=None,
    ):
        validacao_superadmin = (
            PlanoService.validar_superadmin(
                superadmin
            )
        )

        if not validacao_superadmin["sucesso"]:
            return validacao_superadmin

        validacao_plano = (
            PlanoService.validar_dados_plano(
                dados_plano
            )
        )

        if not validacao_plano["sucesso"]:
            return validacao_plano

        recursos = recursos or []
        recursos_normalizados = []
        codigos_encontrados = set()

        for recurso in recursos:
            validacao_recurso = (
                PlanoService.validar_recurso(
                    recurso
                )
            )

            if not validacao_recurso["sucesso"]:
                return validacao_recurso

            recurso_normalizado = (
                validacao_recurso["dados"]
            )

            if (
                recurso_normalizado["codigo"]
                == "LIMITE_ALUNOS"
            ):
                continue

            if (
                recurso_normalizado["codigo"]
                in codigos_encontrados
            ):
                return {
                    "sucesso": False,
                    "mensagem": (
                        "Existem recursos duplicados no plano: "
                        f"{recurso_normalizado['codigo']}."
                    ),
                }

            codigos_encontrados.add(
                recurso_normalizado["codigo"]
            )

            recursos_normalizados.append(
                recurso_normalizado
            )

        dados = validacao_plano["dados"]

        try:
            plano = db.session.execute(
                db.select(Plano)
                .where(
                    Plano.id == plano_id
                )
                .with_for_update()
            ).scalar_one_or_none()

            if plano is None:
                return {
                    "sucesso": False,
                    "mensagem": "Plano não encontrado.",
                }

            codigo_existente = db.session.execute(
                db.select(Plano.id).where(
                    func.upper(Plano.codigo)
                    == dados["codigo"].upper(),
                    Plano.id != plano.id,
                )
            ).scalar_one_or_none()

            if codigo_existente is not None:
                return {
                    "sucesso": False,
                    "mensagem": (
                        "Já existe outro plano com este código."
                    ),
                }

            dados_anteriores = {
                "codigo": plano.codigo,
                "nome": plano.nome,
                "limite_alunos": plano.limite_alunos,
                "duracao_dias": plano.duracao_dias,
                "carencia_dias": plano.carencia_dias,
                "valor": str(plano.valor),
                "moeda": plano.moeda,
                "destaque": plano.destaque,
            }

            plano.codigo = dados["codigo"]
            plano.nome = dados["nome"]
            plano.descricao = dados["descricao"]
            plano.limite_alunos = dados["limite_alunos"]
            plano.duracao_dias = dados["duracao_dias"]
            plano.carencia_dias = dados["carencia_dias"]
            plano.valor = dados["valor"]
            plano.moeda = dados["moeda"]
            plano.destaque = dados["destaque"]
            plano.ordem_exibicao = dados["ordem_exibicao"]

            db.session.execute(
                db.delete(RecursoPlano).where(
                    RecursoPlano.plano_id == plano.id
                )
            )

            for recurso in recursos_normalizados:
                registo = RecursoPlano(
                    plano_id=plano.id,
                    **recurso,
                )

                db.session.add(registo)

            AuditoriaService.registar(
                utilizador=superadmin,
                escola_id=None,
                acao="ATUALIZAR_PLANO",
                modulo="COMERCIAL_PLATAFORMA",
                entidade="Plano",
                entidade_id=plano.id,
                descricao=(
                    f"Plano '{plano.nome}' atualizado."
                ),
                dados_anteriores=dados_anteriores,
                dados_novos={
                    "codigo": plano.codigo,
                    "nome": plano.nome,
                    "limite_alunos": plano.limite_alunos,
                    "duracao_dias": plano.duracao_dias,
                    "carencia_dias": plano.carencia_dias,
                    "valor": str(plano.valor),
                    "moeda": plano.moeda,
                    "destaque": plano.destaque,
                    "recursos": [
                        recurso["codigo"]
                        for recurso in recursos_normalizados
                    ],
                },
                sucesso=True,
            )

            db.session.commit()

            return {
                "sucesso": True,
                "mensagem": "Plano atualizado com sucesso.",
                "plano": plano,
            }

        except IntegrityError:
            db.session.rollback()

            return {
                "sucesso": False,
                "mensagem": (
                    "Não foi possível atualizar o plano devido "
                    "a dados duplicados ou inconsistentes."
                ),
            }

        except SQLAlchemyError:
            db.session.rollback()

            return {
                "sucesso": False,
                "mensagem": (
                    "Ocorreu um erro de base de dados "
                    "ao atualizar o plano."
                ),
            }

    @staticmethod
    def alterar_estado(
        *,
        superadmin,
        plano_id,
        novo_estado,
    ):
        validacao = PlanoService.validar_superadmin(
            superadmin
        )

        if not validacao["sucesso"]:
            return validacao

        novo_estado = (
            PlanoService.normalizar_texto(
                novo_estado
            )
            or ""
        ).lower()

        if novo_estado not in {
            "ativo",
            "inativo",
            "descontinuado",
        }:
            return {
                "sucesso": False,
                "mensagem": "Estado do plano inválido.",
            }

        try:
            plano = db.session.execute(
                db.select(Plano)
                .where(
                    Plano.id == plano_id
                )
                .with_for_update()
            ).scalar_one_or_none()

            if plano is None:
                return {
                    "sucesso": False,
                    "mensagem": "Plano não encontrado.",
                }

            estado_anterior = plano.estado

            if estado_anterior == novo_estado:
                return {
                    "sucesso": True,
                    "mensagem": (
                        "O plano já possui o estado selecionado."
                    ),
                    "plano": plano,
                    "idempotente": True,
                }

            plano.estado = novo_estado

            AuditoriaService.registar(
                utilizador=superadmin,
                escola_id=None,
                acao="ALTERAR_ESTADO_PLANO",
                modulo="COMERCIAL_PLATAFORMA",
                entidade="Plano",
                entidade_id=plano.id,
                descricao=(
                    f"Estado do plano '{plano.nome}' alterado "
                    f"de {estado_anterior} para {novo_estado}."
                ),
                dados_anteriores={
                    "estado": estado_anterior,
                },
                dados_novos={
                    "estado": novo_estado,
                },
                sucesso=True,
            )

            db.session.commit()

            return {
                "sucesso": True,
                "mensagem": (
                    "Estado do plano atualizado com sucesso."
                ),
                "plano": plano,
                "idempotente": False,
            }

        except SQLAlchemyError:
            db.session.rollback()

            return {
                "sucesso": False,
                "mensagem": (
                    "Não foi possível alterar o estado do plano."
                ),
            }