from __future__ import annotations

import csv
import json
import os
import re
import unicodedata
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


BASE = Path(os.environ["ANP_BASE_DIR"]).expanduser().resolve()

DATASET_DIR = (
    BASE
    / "30_datasets_tratados"
    / "anp_anuario_estatistico"
)

CATALOGO_DIR = DATASET_DIR / "catalogo"

APP_DIR = (
    BASE
    / "10_apps_publicaveis"
    / "app_anp_anuario_pipeline"
)

LOG_DIR = APP_DIR / "logs"

ARQ_TRANSICOES = (
    CATALOGO_DIR
    / "anp_anuario_transicoes_semanticas_calibradas_secao_02.csv"
)

ARQ_FRONTEIRAS = (
    CATALOGO_DIR
    / "anp_anuario_fronteiras_semanticas_revisao_manual_secao_02.csv"
)

ARQ_TRIAGEM = (
    CATALOGO_DIR
    / "anp_anuario_triagem_fronteiras_semanticas_secao_02.csv"
)

ARQ_CONTINUIDADES = (
    CATALOGO_DIR
    / "anp_anuario_fronteiras_continuidade_sugerida_secao_02.csv"
)

ARQ_QUEBRAS = (
    CATALOGO_DIR
    / "anp_anuario_fronteiras_quebra_sugerida_secao_02.csv"
)

ARQ_REVISAO = (
    CATALOGO_DIR
    / "anp_anuario_fronteiras_revisao_humana_secao_02.csv"
)

ARQ_RESUMO = (
    CATALOGO_DIR
    / "anp_anuario_resumo_triagem_fronteiras_secao_02.csv"
)

ARQ_QA = (
    CATALOGO_DIR
    / "anp_anuario_qa_triagem_fronteiras_semanticas_secao_02.md"
)

ARQ_LOG = (
    LOG_DIR
    / "bloco_02h_d_d_triagem_fronteiras_semanticas_secao_02.log"
)

csv.field_size_limit(
    100 * 1024 * 1024
)

STOPWORDS_ANCORAS = {
    "a",
    "ao",
    "aos",
    "as",
    "com",
    "da",
    "das",
    "de",
    "do",
    "dos",
    "e",
    "em",
    "na",
    "nas",
    "no",
    "nos",
    "o",
    "os",
    "para",
    "por",
    "sobre",
    "ano",
    "anos",
    "valor",
    "valores",
    "quantidade",
    "numero",
    "total",
    "tipo",
    "tipos",
    "produto",
    "produtos",
    "variavel",
    "variaveis",
    "unidade",
    "unidades",
    "regiao",
    "regioes",
    "pais",
    "paises",
    "uf",
    "estado",
    "municipio",
    "grandes",
    "medio",
    "media",
    "medios",
    "medias",
    "mil",
    "milhao",
    "milhoes",
    "m3",
    "kg",
    "litro",
    "litros",
    "barril",
    "barris",
    "dia",
    "dias",
    "usd",
    "r",
}

TEMAS_GENERICOS = {
    "generico_variavel_valor",
    "generico_preco_regional",
    "nao_identificado",
}


def agora_utc() -> str:
    return (
        datetime.now(timezone.utc)
        .replace(microsecond=0)
        .isoformat()
    )


def limpar(
    valor: str | None,
) -> str:
    if valor is None:
        return ""

    texto = str(valor).replace(
        "\xa0",
        " ",
    )

    texto = re.sub(
        r"\s+",
        " ",
        texto,
    )

    return texto.strip()


def sem_acentos(
    valor: str,
) -> str:
    texto = unicodedata.normalize(
        "NFKD",
        valor,
    )

    return "".join(
        caractere
        for caractere in texto
        if not unicodedata.combining(
            caractere
        )
    )


def separar_camel_case(
    valor: str,
) -> str:
    return re.sub(
        r"(?<=[a-záéíóúç])(?=[A-ZÁÉÍÓÚÇ])",
        " ",
        valor,
    )


def normalizar(
    valor: str | None,
) -> str:
    texto = separar_camel_case(
        limpar(valor)
    )

    texto = sem_acentos(
        texto
    ).casefold()

    texto = re.sub(
        r"[^a-z0-9]+",
        " ",
        texto,
    )

    texto = re.sub(
        r"\s+",
        " ",
        texto,
    )

    return texto.strip()


def float_seguro(
    valor: str | None,
) -> float:
    texto = limpar(valor)

    try:
        return float(texto)

    except Exception:
        return 0.0


def ler_csv(
    caminho: Path,
) -> list[dict[str, str]]:
    with caminho.open(
        "r",
        encoding="utf-8-sig",
        newline="",
    ) as arquivo:
        return list(
            csv.DictReader(
                arquivo,
                delimiter=";",
            )
        )


def escrever_csv_atomico(
    caminho: Path,
    registros: list[dict[str, str]],
    campos: list[str],
) -> None:
    caminho.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    temporario = caminho.with_suffix(
        caminho.suffix + ".tmp"
    )

    with temporario.open(
        "w",
        encoding="utf-8-sig",
        newline="",
    ) as arquivo:
        writer = csv.DictWriter(
            arquivo,
            fieldnames=campos,
            delimiter=";",
            extrasaction="ignore",
            lineterminator="\n",
        )

        writer.writeheader()
        writer.writerows(
            registros
        )

    temporario.replace(
        caminho
    )


def escrever_texto_lf(
    caminho: Path,
    conteudo: str,
) -> None:
    caminho.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    temporario = caminho.with_suffix(
        caminho.suffix + ".tmp"
    )

    temporario.write_bytes(
        conteudo.encode("utf-8")
    )

    temporario.replace(
        caminho
    )


def ler_json_lista(
    valor: str | None,
) -> list[Any]:
    texto = limpar(valor)

    if not texto:
        return []

    try:
        objeto = json.loads(
            texto
        )

    except Exception:
        return []

    if isinstance(
        objeto,
        list,
    ):
        return objeto

    return []


def eh_coluna_temporal(
    nome: str | None,
) -> bool:
    texto = normalizar(
        nome
    )

    tokens = set(
        texto.split()
    )

    return (
        texto == "ano"
        or "ano" in tokens
        or "anos" in tokens
    )


def texto_headers(
    header_json: str | None,
) -> str:
    headers = ler_json_lista(
        header_json
    )

    return " | ".join(
        limpar(item)
        for item in headers
    )


def contem(
    texto: str,
    *termos: str,
) -> bool:
    return all(
        termo in texto
        for termo in termos
    )


def classificar_tema(
    header_json: str | None,
) -> tuple[str, str]:
    texto = normalizar(
        texto_headers(
            header_json
        )
    )

    # Exploração, contratos e participações governamentais
    if "royalties" in texto:
        return (
            "distribuicao_royalties",
            "alta",
        )

    if (
        "participacao especial"
        in texto
    ):
        return (
            "distribuicao_participacao_especial",
            "alta",
        )

    if (
        "gravidade" in texto
        or "incidente" in texto
        or "incidentes" in texto
    ):
        return (
            "incidentes_exploracao_producao",
            "alta",
        )

    if (
        "proprietarios regularizados"
        in texto
        or (
            "proprietario" in texto
            and "pagamento" in texto
        )
    ):
        return (
            "pagamento_proprietarios_terra",
            "alta",
        )

    if (
        (
            "campo" in texto
            or "bloco" in texto
        )
        and "pagamento" in texto
        and "etapa" in texto
    ):
        return (
            "pagamento_etapas_campos_blocos",
            "alta",
        )

    if (
        "obrigacao" in texto
        and (
            "investimento" in texto
            or "p d i" in texto
        )
    ):
        return (
            "obrigacao_investimentos_pdi",
            "alta",
        )

    if (
        "prh anp" in texto
        or (
            "origem dos recursos"
            in texto
            and "destino dos recursos"
            in texto
        )
    ):
        return (
            "investimentos_prh_anp",
            "alta",
        )

    # Preços de referência
    if (
        "preco" in texto
        and "referencia" in texto
        and "gas natural" in texto
    ):
        return (
            "preco_referencia_gas_natural",
            "alta",
        )

    if (
        "preco" in texto
        and "referencia" in texto
        and "petroleo" in texto
    ):
        return (
            "preco_referencia_petroleo",
            "alta",
        )

    # Refino
    if (
        "refinaria" in texto
        and "inicio" in texto
        and "capacidade nominal" in texto
    ):
        return (
            "cadastro_refinarias",
            "alta",
        )

    if (
        "capacidade de refino"
        in texto
    ):
        return (
            "capacidade_refino",
            "alta",
        )

    if (
        "carga processada"
        in texto
    ):
        return (
            "carga_processada_refinarias",
            "alta",
        )

    if (
        "refinaria" in texto
        and "armazenamento" in texto
    ):
        return (
            "armazenamento_refinarias",
            "alta",
        )

    # Polos de processamento
    if (
        "polo" in texto
        and "inicio" in texto
        and "capacidade nominal" in texto
    ):
        return (
            "cadastro_polos_processamento",
            "alta",
        )

    if (
        "polo" in texto
        and "capacidade de processamento"
        in texto
    ):
        return (
            "capacidade_processamento_gas",
            "alta",
        )

    if (
        "gas natural processado"
        in texto
        and "produto obtido"
        in texto
    ):
        return (
            "processamento_gas_produtos_obtidos",
            "alta",
        )

    if (
        "producao em polos"
        in texto
    ):
        return (
            "producao_polos_processamento",
            "alta",
        )

    # Produção de derivados
    if (
        "central petroquimica"
        in texto
        or "centrais petroquimicas"
        in texto
    ):
        return (
            "producao_derivados_centrais_petroquimicas",
            "alta",
        )

    if (
        "derivado" in texto
        and "producao" in texto
        and "refinaria" in texto
    ):
        return (
            "producao_derivados_por_refinaria",
            "alta",
        )

    if (
        "derivado" in texto
        and "producao" in texto
    ):
        return (
            "producao_derivados",
            "media",
        )

    # Preços de produtores/importadores
    if (
        "preco medio ponderado"
        in texto
        and "gasolina" in texto
    ):
        return (
            "preco_produtores_importadores_gasolina",
            "alta",
        )

    if (
        "preco medio ponderado"
        in texto
        and "oleo diesel" in texto
    ):
        return (
            "preco_produtores_importadores_diesel",
            "alta",
        )

    if (
        "preco medio ponderado"
        in texto
        and (
            "querosene" in texto
            or "aviacao" in texto
        )
    ):
        return (
            "preco_produtores_importadores_qav",
            "alta",
        )

    if (
        "preco medio ponderado"
        in texto
        and "glp" in texto
    ):
        return (
            "preco_produtores_importadores_glp",
            "alta",
        )

    if (
        "preco medio ponderado"
        in texto
        and "oleo combustivel a1"
        in texto
    ):
        return (
            "preco_oleo_combustivel_a1",
            "alta",
        )

    if (
        "preco medio ponderado"
        in texto
        and "oleo combustivel a2"
        in texto
    ):
        return (
            "preco_oleo_combustivel_a2",
            "alta",
        )

    if (
        "preco medio ponderado"
        in texto
        and "oleo combustivel b1"
        in texto
    ):
        return (
            "preco_oleo_combustivel_b1",
            "alta",
        )

    if (
        "preco medio" in texto
        and "regiao" in texto
    ):
        return (
            "generico_preco_regional",
            "baixa",
        )

    # Xisto e infraestrutura
    if (
        "xisto" in texto
        and "produto obtido"
        in texto
    ):
        return (
            "processamento_xisto",
            "alta",
        )

    if (
        "terminal" in texto
        and "capacidade" in texto
    ):
        return (
            "terminais_armazenamento",
            "alta",
        )

    if (
        "duto" in texto
        or "dutos" in texto
        or (
            "produto movimentado" in texto
            and "extensao" in texto
        )
    ):
        return (
            "infraestrutura_dutos",
            "alta",
        )

    # Comércio exterior de petróleo
    if (
        "importacao" in texto
        and "exportacao" in texto
        and "petroleo" in texto
    ):
        return (
            "balanca_comercial_petroleo",
            "alta",
        )

    if (
        "importacao" in texto
        and "petroleo" in texto
    ):
        return (
            "importacao_petroleo",
            "alta",
        )

    if (
        "exportacao" in texto
        and "petroleo" in texto
        and "derivado" not in texto
    ):
        return (
            "exportacao_petroleo",
            "alta",
        )

    # Comércio exterior de derivados
    if (
        "importacao" in texto
        and "exportacao" in texto
        and "derivado" in texto
    ):
        return (
            "balanca_comercial_derivados",
            "alta",
        )

    if (
        "importacao" in texto
        and "derivado" in texto
    ):
        return (
            "importacao_derivados",
            "alta",
        )

    if (
        "exportacao" in texto
        and "derivado" in texto
    ):
        return (
            "exportacao_derivados",
            "alta",
        )

    # Comércio exterior de gás natural
    if (
        "dispendio" in texto
        and "gas natural importado"
        in texto
    ):
        return (
            "dispendio_importacao_gas_natural",
            "alta",
        )

    if (
        "importacao" in texto
        and "gas natural" in texto
    ):
        return (
            "importacao_gas_natural",
            "alta",
        )

    if (
        "exportacao" in texto
        and (
            "gas natural liquefeito"
            in texto
            or "gnl" in texto
        )
    ):
        return (
            "exportacao_gnl",
            "alta",
        )

    if (
        "superavit externo"
        in texto
    ):
        return (
            "superavit_externo_petroleo_derivados",
            "alta",
        )

    if (
        "variavel" in texto
        and "valor" in texto
    ):
        return (
            "generico_variavel_valor",
            "baixa",
        )

    return (
        "nao_identificado",
        "insuficiente",
    )


def ancoras_header(
    header_json: str | None,
) -> set[str]:
    texto = normalizar(
        texto_headers(
            header_json
        )
    )

    aliases = {
        "investimentos": "investimento",
        "royalty": "royalties",
        "campos": "campo",
        "blocos": "bloco",
        "refinarias": "refinaria",
        "derivados": "derivado",
        "importacoes": "importacao",
        "exportacoes": "exportacao",
        "incidentes": "incidente",
        "precos": "preco",
        "produtores": "produtor",
        "importadores": "importador",
        "terminais": "terminal",
        "dutos": "duto",
        "polos": "polo",
    }

    resultado = set()

    for token in texto.split():
        token = aliases.get(
            token,
            token,
        )

        if token in STOPWORDS_ANCORAS:
            continue

        if len(token) <= 2:
            continue

        resultado.add(
            token
        )

    return resultado


def jaccard(
    conjunto_a: set[str],
    conjunto_b: set[str],
) -> float:
    uniao = (
        conjunto_a
        | conjunto_b
    )

    if not uniao:
        return 1.0

    return len(
        conjunto_a
        & conjunto_b
    ) / len(uniao)


def resumir_mapeamentos(
    mapa_json: str | None,
) -> dict[str, Any]:
    mapa = ler_json_lista(
        mapa_json
    )

    nao_temporais = []

    for item in mapa:
        if not isinstance(
            item,
            dict,
        ):
            continue

        origem = limpar(
            item.get("origem")
        )

        destino = limpar(
            item.get("destino")
        )

        if (
            eh_coluna_temporal(
                origem
            )
            or eh_coluna_temporal(
                destino
            )
        ):
            continue

        nao_temporais.append({
            "origem": origem,
            "destino": destino,
            "score": float_seguro(
                str(
                    item.get(
                        "score",
                        0,
                    )
                )
            ),
            "valor": float_seguro(
                str(
                    item.get(
                        "valor",
                        0,
                    )
                )
            ),
            "header": float_seguro(
                str(
                    item.get(
                        "header",
                        0,
                    )
                )
            ),
        })

    if nao_temporais:
        media_score = sum(
            item["score"]
            for item in nao_temporais
        ) / len(
            nao_temporais
        )

        media_valor = sum(
            item["valor"]
            for item in nao_temporais
        ) / len(
            nao_temporais
        )

        media_header = sum(
            item["header"]
            for item in nao_temporais
        ) / len(
            nao_temporais
        )

    else:
        media_score = 0.0
        media_valor = 0.0
        media_header = 0.0

    fortes = sum(
        1
        for item in nao_temporais
        if item["score"] >= 0.65
    )

    moderados = sum(
        1
        for item in nao_temporais
        if item["score"] >= 0.45
    )

    return {
        "qtd_nao_temporais": len(
            nao_temporais
        ),
        "qtd_fortes": fortes,
        "qtd_moderados": moderados,
        "media_score": media_score,
        "media_valor": media_valor,
        "media_header": media_header,
        "mapa_nao_temporal_json": json.dumps(
            nao_temporais,
            ensure_ascii=False,
        ),
    }


def classificar_fronteira(
    tema_anterior: str,
    confianca_anterior: str,
    tema_atual: str,
    confianca_atual: str,
    similaridade_ancoras: float,
    mapeamentos: dict[str, Any],
    sobreposicao_linhas: float,
) -> tuple[str, str, str]:
    tema_anterior_especifico = (
        tema_anterior
        not in TEMAS_GENERICOS
    )

    tema_atual_especifico = (
        tema_atual
        not in TEMAS_GENERICOS
    )

    # Mesmo tema específico.
    if (
        tema_anterior
        == tema_atual
        and tema_anterior_especifico
    ):
        return (
            "sugerir_continuidade",
            "alta",
            "mesmo_tema_semantico_especifico",
        )

    # Temas específicos e incompatíveis.
    if (
        tema_anterior_especifico
        and tema_atual_especifico
        and tema_anterior
        != tema_atual
    ):
        return (
            "sugerir_quebra",
            "alta",
            "temas_semanticos_especificos_diferentes",
        )

    # Forte sobreposição de linhas.
    if sobreposicao_linhas >= 0.50:
        return (
            "sugerir_continuidade",
            "alta",
            "forte_sobreposicao_de_linhas",
        )

    # Evidência não temporal consistente.
    if (
        mapeamentos[
            "qtd_fortes"
        ]
        >= 2
        and mapeamentos[
            "media_score"
        ]
        >= 0.65
    ):
        return (
            "sugerir_continuidade",
            "media",
            "mapeamentos_nao_temporais_fortes",
        )

    if (
        mapeamentos[
            "qtd_moderados"
        ]
        >= 2
        and mapeamentos[
            "media_valor"
        ]
        >= 0.40
        and similaridade_ancoras
        >= 0.35
    ):
        return (
            "sugerir_continuidade",
            "media",
            "valores_e_ancoras_nao_temporais_compativeis",
        )

    # Um lado específico e outro genérico,
    # sem suporte nas colunas não temporais.
    if (
        tema_anterior_especifico
        != tema_atual_especifico
        and mapeamentos[
            "qtd_fortes"
        ]
        == 0
        and mapeamentos[
            "media_valor"
        ]
        <= 0.08
        and similaridade_ancoras
        <= 0.20
    ):
        return (
            "sugerir_quebra",
            "media",
            "tema_especifico_contra_schema_generico_sem_suporte",
        )

    # Quase nenhuma compatibilidade fora do ano.
    if (
        mapeamentos[
            "qtd_fortes"
        ]
        == 0
        and mapeamentos[
            "media_valor"
        ]
        <= 0.03
        and mapeamentos[
            "media_header"
        ]
        <= 0.15
        and similaridade_ancoras
        <= 0.15
    ):
        return (
            "sugerir_quebra",
            "media",
            "incompatibilidade_nao_temporal_generalizada",
        )

    return (
        "revisao_humana",
        "indefinida",
        "evidencia_insuficiente_ou_mista",
    )


def fmt(
    valor: float,
) -> str:
    return f"{valor:.6f}"


def main() -> None:
    CATALOGO_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    LOG_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    entradas = [
        ARQ_TRANSICOES,
        ARQ_FRONTEIRAS,
    ]

    ausentes = [
        caminho
        for caminho in entradas
        if not caminho.exists()
    ]

    if ausentes:
        for caminho in ausentes:
            print(
                f"[ERRO] Entrada ausente: "
                f"{caminho}"
            )
        return

    transicoes = ler_csv(
        ARQ_TRANSICOES
    )

    fronteiras = ler_csv(
        ARQ_FRONTEIRAS
    )

    erros = []
    triagem = []

    for row in fronteiras:
        codigo = limpar(
            row.get(
                "codigo_recurso_refinado"
            )
        )

        ano_anterior = limpar(
            row.get(
                "ano_anterior"
            )
        )

        ano_atual = limpar(
            row.get(
                "ano_atual"
            )
        )

        tema_anterior, confianca_anterior = (
            classificar_tema(
                row.get(
                    "header_anterior_json"
                )
            )
        )

        tema_atual, confianca_atual = (
            classificar_tema(
                row.get(
                    "header_atual_json"
                )
            )
        )

        ancoras_anterior = (
            ancoras_header(
                row.get(
                    "header_anterior_json"
                )
            )
        )

        ancoras_atual = (
            ancoras_header(
                row.get(
                    "header_atual_json"
                )
            )
        )

        similaridade_ancoras = (
            jaccard(
                ancoras_anterior,
                ancoras_atual,
            )
        )

        mapeamentos = (
            resumir_mapeamentos(
                row.get(
                    "mapa_colunas_json"
                )
            )
        )

        sobreposicao_linhas = (
            float_seguro(
                row.get(
                    "sobreposicao_linhas"
                )
            )
        )

        (
            sugestao,
            confianca_sugestao,
            motivo,
        ) = classificar_fronteira(
            tema_anterior,
            confianca_anterior,
            tema_atual,
            confianca_atual,
            similaridade_ancoras,
            mapeamentos,
            sobreposicao_linhas,
        )

        triagem.append({
            "codigo_recurso_refinado": (
                codigo
            ),
            "ano_anterior": (
                ano_anterior
            ),
            "ano_atual": ano_atual,
            "header_anterior_json": limpar(
                row.get(
                    "header_anterior_json"
                )
            ),
            "header_atual_json": limpar(
                row.get(
                    "header_atual_json"
                )
            ),
            "tema_anterior": (
                tema_anterior
            ),
            "confianca_tema_anterior": (
                confianca_anterior
            ),
            "tema_atual": (
                tema_atual
            ),
            "confianca_tema_atual": (
                confianca_atual
            ),
            "ancoras_anterior": "|".join(
                sorted(
                    ancoras_anterior
                )
            ),
            "ancoras_atual": "|".join(
                sorted(
                    ancoras_atual
                )
            ),
            "similaridade_ancoras": (
                fmt(
                    similaridade_ancoras
                )
            ),
            "sobreposicao_linhas": (
                fmt(
                    sobreposicao_linhas
                )
            ),
            "score_conteudo_original": (
                limpar(
                    row.get(
                        "score_conteudo"
                    )
                )
            ),
            "qtd_mapeamentos_nao_temporais": str(
                mapeamentos[
                    "qtd_nao_temporais"
                ]
            ),
            "qtd_mapeamentos_nao_temporais_fortes": str(
                mapeamentos[
                    "qtd_fortes"
                ]
            ),
            "qtd_mapeamentos_nao_temporais_moderados": str(
                mapeamentos[
                    "qtd_moderados"
                ]
            ),
            "media_score_nao_temporal": (
                fmt(
                    mapeamentos[
                        "media_score"
                    ]
                )
            ),
            "media_valor_nao_temporal": (
                fmt(
                    mapeamentos[
                        "media_valor"
                    ]
                )
            ),
            "media_header_nao_temporal": (
                fmt(
                    mapeamentos[
                        "media_header"
                    ]
                )
            ),
            "mapa_nao_temporal_json": (
                mapeamentos[
                    "mapa_nao_temporal_json"
                ]
            ),
            "sugestao_triagem": (
                sugestao
            ),
            "confianca_sugestao": (
                confianca_sugestao
            ),
            "motivo_sugestao": (
                motivo
            ),
            "status_decisao": (
                "candidato_nao_aprovado"
            ),
        })

    continuidades = [
        row
        for row in triagem
        if row[
            "sugestao_triagem"
        ]
        == "sugerir_continuidade"
    ]

    quebras = [
        row
        for row in triagem
        if row[
            "sugestao_triagem"
        ]
        == "sugerir_quebra"
    ]

    revisao = [
        row
        for row in triagem
        if row[
            "sugestao_triagem"
        ]
        == "revisao_humana"
    ]

    contagem_motivos = Counter(
        row["motivo_sugestao"]
        for row in triagem
    )

    criterios = {
        "60_fronteiras_avaliadas": (
            len(triagem) == 60
        ),
        "particao_fecha_60": (
            len(continuidades)
            + len(quebras)
            + len(revisao)
            == 60
        ),
        "nenhuma_decisao_aprovada_automaticamente": (
            all(
                row[
                    "status_decisao"
                ]
                == "candidato_nao_aprovado"
                for row in triagem
            )
        ),
        "nenhum_erro": (
            len(erros) == 0
        ),
    }

    status = (
        "APROVADO_PARA_REVISAO_DAS_SUGESTOES_DE_FRONTEIRA_SECAO_02"
        if all(
            criterios.values()
        )
        else "REVISAR_TRIAGEM_DAS_FRONTEIRAS_SECAO_02"
    )

    campos = [
        "codigo_recurso_refinado",
        "ano_anterior",
        "ano_atual",
        "header_anterior_json",
        "header_atual_json",
        "tema_anterior",
        "confianca_tema_anterior",
        "tema_atual",
        "confianca_tema_atual",
        "ancoras_anterior",
        "ancoras_atual",
        "similaridade_ancoras",
        "sobreposicao_linhas",
        "score_conteudo_original",
        "qtd_mapeamentos_nao_temporais",
        "qtd_mapeamentos_nao_temporais_fortes",
        "qtd_mapeamentos_nao_temporais_moderados",
        "media_score_nao_temporal",
        "media_valor_nao_temporal",
        "media_header_nao_temporal",
        "mapa_nao_temporal_json",
        "sugestao_triagem",
        "confianca_sugestao",
        "motivo_sugestao",
        "status_decisao",
    ]

    escrever_csv_atomico(
        ARQ_TRIAGEM,
        triagem,
        campos,
    )

    escrever_csv_atomico(
        ARQ_CONTINUIDADES,
        continuidades,
        campos,
    )

    escrever_csv_atomico(
        ARQ_QUEBRAS,
        quebras,
        campos,
    )

    escrever_csv_atomico(
        ARQ_REVISAO,
        revisao,
        campos,
    )

    resumo = [{
        "qtd_fronteiras_avaliadas": str(
            len(triagem)
        ),
        "qtd_continuidades_sugeridas": str(
            len(continuidades)
        ),
        "qtd_quebras_sugeridas": str(
            len(quebras)
        ),
        "qtd_revisao_humana": str(
            len(revisao)
        ),
        "qtd_sugestoes_alta_confianca": str(
            sum(
                1
                for row in triagem
                if row[
                    "confianca_sugestao"
                ]
                == "alta"
            )
        ),
        "qtd_sugestoes_media_confianca": str(
            sum(
                1
                for row in triagem
                if row[
                    "confianca_sugestao"
                ]
                == "media"
            )
        ),
        "qtd_erros": str(
            len(erros)
        ),
        "motivos_json": json.dumps(
            dict(
                sorted(
                    contagem_motivos.items()
                )
            ),
            ensure_ascii=False,
        ),
    }]

    escrever_csv_atomico(
        ARQ_RESUMO,
        resumo,
        list(
            resumo[0].keys()
        ),
    )

    linhas = []
    linhas.append(
        "# Triagem das Fronteiras Semânticas — Seção 2"
    )
    linhas.append("")
    linhas.append(
        f"Data UTC: {agora_utc()}"
    )
    linhas.append("")
    linhas.append(
        f"Status: **{status}**"
    )
    linhas.append("")
    linhas.append("## Resultado")
    linhas.append("")
    linhas.append(
        f"- Fronteiras avaliadas: "
        f"{len(triagem)}"
    )
    linhas.append(
        f"- Continuidades sugeridas: "
        f"{len(continuidades)}"
    )
    linhas.append(
        f"- Quebras sugeridas: "
        f"{len(quebras)}"
    )
    linhas.append(
        f"- Revisão humana: "
        f"{len(revisao)}"
    )
    linhas.append(
        f"- Erros: {len(erros)}"
    )
    linhas.append("")
    linhas.append(
        "## Regras metodológicas"
    )
    linhas.append("")
    linhas.append(
        "- A dimensão temporal `ano` foi excluída "
        "dos mapeamentos principais."
    )
    linhas.append(
        "- Temas específicos iguais favorecem continuidade."
    )
    linhas.append(
        "- Temas específicos incompatíveis favorecem quebra."
    )
    linhas.append(
        "- Cabeçalhos genéricos permanecem conservadoramente "
        "em revisão quando a evidência é insuficiente."
    )
    linhas.append(
        "- As sugestões não alteram os segmentos calibrados."
    )
    linhas.append(
        "- Nenhuma decisão foi aprovada automaticamente."
    )
    linhas.append("")
    linhas.append("## Motivos das sugestões")
    linhas.append("")

    for motivo, quantidade in sorted(
        contagem_motivos.items()
    ):
        linhas.append(
            f"- {motivo}: "
            f"{quantidade}"
        )

    linhas.append("")
    linhas.append("## Critérios")
    linhas.append("")

    for criterio, aprovado in (
        criterios.items()
    ):
        linhas.append(
            f"- {criterio}: "
            f"{'OK' if aprovado else 'REVISAR'}"
        )

    linhas.append("")

    escrever_texto_lf(
        ARQ_QA,
        "\n".join(linhas),
    )

    with ARQ_LOG.open(
        "a",
        encoding="utf-8",
        newline="\n",
    ) as arquivo:
        arquivo.write(
            f"{agora_utc()} | "
            f"fronteiras={len(triagem)} | "
            f"continuidades={len(continuidades)} | "
            f"quebras={len(quebras)} | "
            f"revisao={len(revisao)} | "
            f"erros={len(erros)} | "
            f"status={status}\n"
        )

    print()
    print(
        "[OK] Triagem semantica concluida."
    )
    print(
        f"[OK] Fronteiras avaliadas: "
        f"{len(triagem)}"
    )
    print(
        f"[OK] Continuidades sugeridas: "
        f"{len(continuidades)}"
    )
    print(
        f"[OK] Quebras sugeridas: "
        f"{len(quebras)}"
    )
    print(
        f"[OK] Revisao humana: "
        f"{len(revisao)}"
    )
    print(
        f"[OK] Erros: {len(erros)}"
    )
    print(f"[OK] Status: {status}")
    print(
        f"[OK] Triagem: {ARQ_TRIAGEM}"
    )
    print(
        f"[OK] Continuidades: "
        f"{ARQ_CONTINUIDADES}"
    )
    print(
        f"[OK] Quebras: {ARQ_QUEBRAS}"
    )
    print(
        f"[OK] Revisao humana: "
        f"{ARQ_REVISAO}"
    )
    print(
        f"[OK] Resumo: {ARQ_RESUMO}"
    )
    print(f"[OK] QA: {ARQ_QA}")
    print(f"[OK] Log: {ARQ_LOG}")


if __name__ == "__main__":
    main()
