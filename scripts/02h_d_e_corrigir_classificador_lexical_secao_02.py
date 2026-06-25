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

ARQ_FRONTEIRAS = (
    CATALOGO_DIR
    / "anp_anuario_fronteiras_semanticas_revisao_manual_secao_02.csv"
)

ARQ_TRIAGEM_V1 = (
    CATALOGO_DIR
    / "anp_anuario_triagem_fronteiras_semanticas_secao_02.csv"
)

ARQ_TRIAGEM_V2 = (
    CATALOGO_DIR
    / "anp_anuario_triagem_fronteiras_semanticas_secao_02_v2.csv"
)

ARQ_CONTINUIDADES_V2 = (
    CATALOGO_DIR
    / "anp_anuario_fronteiras_continuidade_sugerida_secao_02_v2.csv"
)

ARQ_QUEBRAS_V2 = (
    CATALOGO_DIR
    / "anp_anuario_fronteiras_quebra_sugerida_secao_02_v2.csv"
)

ARQ_REVISAO_V2 = (
    CATALOGO_DIR
    / "anp_anuario_fronteiras_revisao_humana_secao_02_v2.csv"
)

ARQ_COMPARACAO = (
    CATALOGO_DIR
    / "anp_anuario_comparacao_triagem_fronteiras_v1_v2_secao_02.csv"
)

ARQ_RESUMO = (
    CATALOGO_DIR
    / "anp_anuario_resumo_triagem_fronteiras_secao_02_v2.csv"
)

ARQ_QA = (
    CATALOGO_DIR
    / "anp_anuario_qa_triagem_fronteiras_semanticas_secao_02_v2.md"
)

ARQ_LOG = (
    LOG_DIR
    / "bloco_02h_d_e_correcao_classificador_lexical_secao_02.log"
)

csv.field_size_limit(
    100 * 1024 * 1024
)

STOPWORDS = {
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
    "valor",
    "valores",
    "quantidade",
    "numero",
    "total",
    "tipo",
    "variavel",
    "unidade",
    "mil",
    "milhao",
    "m3",
    "kg",
    "litro",
    "barril",
    "dia",
    "usd",
    "r",
}

TEMAS_GENERICOS = {
    "nao_identificado",
    "generico_variavel_valor",
    "generico_operacao_especificacao_valor",
    "generico_preco_regional",
    "importacao_produtos_generica",
    "exportacao_produtos_generica",
}

ALIASES_TOKEN = {
    "anos": "ano",
    "campos": "campo",
    "blocos": "bloco",
    "contratos": "contrato",
    "rodadas": "rodada",
    "refinarias": "refinaria",
    "polos": "polo",
    "produtos": "produto",
    "derivados": "derivado",
    "terminais": "terminal",
    "dutos": "duto",
    "incidentes": "incidente",
    "precos": "preco",
    "investimentos": "investimento",
    "importacoes": "importacao",
    "importado": "importacao",
    "importada": "importacao",
    "importados": "importacao",
    "importadas": "importacao",
    "exportacoes": "exportacao",
    "exportado": "exportacao",
    "exportada": "exportacao",
    "exportados": "exportacao",
    "exportadas": "exportacao",
    "beneficiarios": "beneficiario",
    "proprietarios": "proprietario",
    "produtores": "produtor",
    "importadores": "importador",
    "regioes": "regiao",
    "paises": "pais",
    "municipios": "municipio",
    "unidades": "unidade",
    "milhoes": "milhao",
    "barris": "barril",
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


def tokenizar(
    valor: str | None,
) -> list[str]:
    resultado = []

    for token in normalizar(
        valor
    ).split():
        resultado.append(
            ALIASES_TOKEN.get(
                token,
                token,
            )
        )

    return resultado


def texto_canonico(
    valor: str | None,
) -> str:
    return " ".join(
        tokenizar(valor)
    )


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


def headers_texto(
    header_json: str | None,
) -> str:
    headers = ler_json_lista(
        header_json
    )

    return " ".join(
        limpar(item)
        for item in headers
    )


def possui_palavra(
    tokens: set[str],
    *palavras: str,
) -> bool:
    return all(
        palavra in tokens
        for palavra in palavras
    )


def possui_alguma(
    tokens: set[str],
    palavras: set[str],
) -> bool:
    return bool(
        tokens
        & palavras
    )


def possui_frase(
    texto: str,
    frase: str,
) -> bool:
    return (
        f" {frase} "
        in f" {texto} "
    )


def possui_alguma_frase(
    texto: str,
    frases: set[str],
) -> bool:
    return any(
        possui_frase(
            texto,
            frase,
        )
        for frase in frases
    )


def classificar_tema(
    header_json: str | None,
) -> tuple[str, str]:
    original = headers_texto(
        header_json
    )

    texto = texto_canonico(
        original
    )

    tokens = set(
        texto.split()
    )

    tem_importacao = (
        "importacao" in tokens
    )

    tem_exportacao = (
        "exportacao" in tokens
    )

    tem_derivado = (
        "derivado" in tokens
    )

    tem_petroleo = (
        "petroleo" in tokens
    )

    tem_gas_natural = (
        possui_frase(
            texto,
            "gas natural",
        )
    )

    tem_gnl = (
        "gnl" in tokens
        or possui_frase(
            texto,
            "gas natural liquefeito",
        )
    )

    # Participações governamentais e contratos
    if "royalties" in tokens:
        return (
            "distribuicao_royalties",
            "alta",
        )

    if possui_frase(
        texto,
        "participacao especial",
    ):
        return (
            "distribuicao_participacao_especial",
            "alta",
        )

    if possui_alguma(
        tokens,
        {
            "gravidade",
            "incidente",
        },
    ):
        return (
            "incidentes_exploracao_producao",
            "alta",
        )

    if (
        "proprietario" in tokens
        and "pagamento" in tokens
    ):
        return (
            "pagamento_proprietarios_terra",
            "alta",
        )

    if (
        "etapa" in tokens
        and "pagamento" in tokens
        and possui_alguma(
            tokens,
            {
                "campo",
                "bloco",
            },
        )
    ):
        return (
            "pagamento_etapas_campos_blocos",
            "alta",
        )

    if (
        "obrigacao" in tokens
        and "investimento" in tokens
    ):
        return (
            "obrigacao_investimentos_pdi",
            "alta",
        )

    if (
        possui_frase(
            texto,
            "prh anp",
        )
        or (
            possui_frase(
                texto,
                "origem dos recursos",
            )
            and possui_frase(
                texto,
                "destino dos recursos",
            )
        )
    ):
        return (
            "investimentos_prh_anp",
            "alta",
        )

    # Preços de referência.
    # Unidades em barril permitem reconhecer cabeçalhos abreviados.
    if (
        "preco" in tokens
        and "referencia" in tokens
        and tem_gas_natural
    ):
        return (
            "preco_referencia_gas_natural",
            "alta",
        )

    if (
        (
            "preco" in tokens
            and "referencia" in tokens
            and tem_petroleo
        )
        or (
            "barril" in tokens
            and possui_alguma(
                tokens,
                {
                    "usd",
                    "r",
                },
            )
            and possui_alguma(
                tokens,
                {
                    "uf",
                    "federacao",
                },
            )
        )
    ):
        return (
            "preco_referencia_petroleo",
            "alta",
        )

    if (
        (
            "preco" in tokens
            and "referencia" in tokens
            and tem_gas_natural
        )
        or (
            possui_alguma(
                tokens,
                {
                    "btu",
                    "m3",
                },
            )
            and possui_alguma(
                tokens,
                {
                    "usd",
                    "r",
                },
            )
            and possui_alguma(
                tokens,
                {
                    "uf",
                    "federacao",
                },
            )
        )
    ):
        return (
            "preco_referencia_gas_natural",
            "alta",
        )

    # Refino
    if (
        "refinaria" in tokens
        and "inicio" in tokens
        and possui_frase(
            texto,
            "capacidade nominal",
        )
    ):
        return (
            "cadastro_refinarias",
            "alta",
        )

    if possui_frase(
        texto,
        "capacidade de refino",
    ):
        return (
            "capacidade_refino",
            "alta",
        )

    if possui_frase(
        texto,
        "carga processada",
    ):
        return (
            "carga_processada_refinarias",
            "alta",
        )

    if (
        "refinaria" in tokens
        and "armazenamento" in tokens
    ):
        return (
            "armazenamento_refinarias",
            "alta",
        )

    # Processamento de gás
    if (
        "polo" in tokens
        and "inicio" in tokens
        and possui_frase(
            texto,
            "capacidade nominal",
        )
    ):
        return (
            "cadastro_polos_processamento",
            "alta",
        )

    if (
        "polo" in tokens
        and possui_frase(
            texto,
            "capacidade de processamento",
        )
    ):
        return (
            "capacidade_processamento_gas",
            "alta",
        )

    if (
        possui_frase(
            texto,
            "gas natural processado",
        )
        and possui_frase(
            texto,
            "produto obtido",
        )
    ):
        return (
            "processamento_gas_produtos_obtidos",
            "alta",
        )

    if possui_frase(
        texto,
        "producao em polo",
    ):
        return (
            "producao_polos_processamento",
            "alta",
        )

    # Produção de derivados
    if (
        possui_alguma_frase(
            texto,
            {
                "central petroquimica",
                "centrais petroquimicas",
            },
        )
    ):
        return (
            "producao_derivados_centrais_petroquimicas",
            "alta",
        )

    if (
        tem_derivado
        and "producao" in tokens
        and "refinaria" in tokens
    ):
        return (
            "producao_derivados_por_refinaria",
            "alta",
        )

    if (
        tem_derivado
        and "producao" in tokens
    ):
        return (
            "producao_derivados",
            "media",
        )

    # Preços de produtores e importadores
    if possui_frase(
        texto,
        "preco medio ponderado",
    ):
        if "gasolina" in tokens:
            return (
                "preco_produtores_importadores_gasolina",
                "alta",
            )

        if (
            "diesel" in tokens
            or possui_frase(
                texto,
                "oleo diesel",
            )
        ):
            return (
                "preco_produtores_importadores_diesel",
                "alta",
            )

        if (
            "querosene" in tokens
            or "aviacao" in tokens
        ):
            return (
                "preco_produtores_importadores_qav",
                "alta",
            )

        if "glp" in tokens:
            return (
                "preco_produtores_importadores_glp",
                "alta",
            )

        if possui_frase(
            texto,
            "oleo combustivel a1",
        ):
            return (
                "preco_oleo_combustivel_a1",
                "alta",
            )

        if possui_frase(
            texto,
            "oleo combustivel a2",
        ):
            return (
                "preco_oleo_combustivel_a2",
                "alta",
            )

        if possui_frase(
            texto,
            "oleo combustivel b1",
        ):
            return (
                "preco_oleo_combustivel_b1",
                "alta",
            )

    if (
        "preco" in tokens
        and "regiao" in tokens
    ):
        return (
            "generico_preco_regional",
            "baixa",
        )

    # Xisto
    if (
        "xisto" in tokens
        and possui_frase(
            texto,
            "produto obtido",
        )
    ):
        return (
            "processamento_xisto",
            "alta",
        )

    # Infraestrutura.
    # Somente palavras completas duto/dutos são aceitas.
    if (
        "duto" in tokens
        or (
            possui_frase(
                texto,
                "produto movimentado",
            )
            and "extensao" in tokens
        )
    ):
        return (
            "infraestrutura_dutos",
            "alta",
        )

    if (
        "terminal" in tokens
        and "capacidade" in tokens
    ):
        return (
            "terminais_armazenamento",
            "alta",
        )

    # Comércio exterior.
    # Derivados devem vir antes de petróleo bruto.
    if (
        tem_importacao
        and tem_exportacao
        and tem_derivado
    ):
        return (
            "balanca_comercial_derivados",
            "alta",
        )

    if (
        tem_exportacao
        and tem_derivado
    ):
        return (
            "exportacao_derivados",
            "alta",
        )

    if (
        tem_importacao
        and tem_derivado
    ):
        return (
            "importacao_derivados",
            "alta",
        )

    if (
        "dispendio" in tokens
        and tem_importacao
        and tem_gas_natural
    ):
        return (
            "dispendio_importacao_gas_natural",
            "alta",
        )

    if (
        tem_exportacao
        and tem_gnl
    ):
        return (
            "exportacao_gnl",
            "alta",
        )

    if (
        tem_importacao
        and tem_gas_natural
    ):
        return (
            "importacao_gas_natural",
            "alta",
        )

    if (
        tem_importacao
        and tem_exportacao
        and tem_petroleo
    ):
        return (
            "balanca_comercial_petroleo",
            "alta",
        )

    if (
        tem_importacao
        and tem_petroleo
    ):
        return (
            "importacao_petroleo",
            "alta",
        )

    if (
        tem_exportacao
        and tem_petroleo
    ):
        return (
            "exportacao_petroleo",
            "alta",
        )

    if (
        "superavit" in tokens
        and tem_petroleo
    ):
        return (
            "superavit_externo_petroleo_derivados",
            "alta",
        )

    # Direção conhecida, produto genérico.
    if tem_importacao:
        return (
            "importacao_produtos_generica",
            "baixa",
        )

    if tem_exportacao:
        return (
            "exportacao_produtos_generica",
            "baixa",
        )

    if (
        "operacao" in tokens
        and "especificacao" in tokens
        and "valor" in tokens
    ):
        return (
            "generico_operacao_especificacao_valor",
            "baixa",
        )

    if (
        "variavel" in tokens
        and "valor" in tokens
    ):
        return (
            "generico_variavel_valor",
            "baixa",
        )

    return (
        "nao_identificado",
        "insuficiente",
    )


def ancoras(
    header_json: str | None,
) -> set[str]:
    tokens = tokenizar(
        headers_texto(
            header_json
        )
    )

    return {
        token
        for token in tokens
        if (
            token not in STOPWORDS
            and len(token) > 2
        )
    }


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


def eh_temporal(
    nome: str | None,
) -> bool:
    return "ano" in set(
        tokenizar(nome)
    )


def resumir_mapa(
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
            eh_temporal(origem)
            or eh_temporal(destino)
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

    quantidade = len(
        nao_temporais
    )

    if quantidade:
        media_score = sum(
            row["score"]
            for row in nao_temporais
        ) / quantidade

        media_valor = sum(
            row["valor"]
            for row in nao_temporais
        ) / quantidade

        media_header = sum(
            row["header"]
            for row in nao_temporais
        ) / quantidade

    else:
        media_score = 0.0
        media_valor = 0.0
        media_header = 0.0

    return {
        "quantidade": quantidade,
        "fortes": sum(
            1
            for row in nao_temporais
            if row["score"] >= 0.65
        ),
        "moderados": sum(
            1
            for row in nao_temporais
            if row["score"] >= 0.45
        ),
        "media_score": media_score,
        "media_valor": media_valor,
        "media_header": media_header,
        "json": json.dumps(
            nao_temporais,
            ensure_ascii=False,
        ),
    }


def direcao_comercial(
    tema: str,
) -> str:
    if tema.startswith(
        "importacao_"
    ):
        return "importacao"

    if tema.startswith(
        "exportacao_"
    ):
        return "exportacao"

    if tema.startswith(
        "balanca_comercial_"
    ):
        return "balanca"

    return ""


def classificar_fronteira(
    tema_anterior: str,
    confianca_anterior: str,
    tema_atual: str,
    confianca_atual: str,
    similaridade_ancoras: float,
    mapa: dict[str, Any],
    sobreposicao_linhas: float,
) -> tuple[str, str, str]:
    anterior_generico = (
        tema_anterior
        in TEMAS_GENERICOS
    )

    atual_generico = (
        tema_atual
        in TEMAS_GENERICOS
    )

    direcao_anterior = (
        direcao_comercial(
            tema_anterior
        )
    )

    direcao_atual = (
        direcao_comercial(
            tema_atual
        )
    )

    if (
        tema_anterior
        == tema_atual
        and not anterior_generico
    ):
        confianca = (
            "alta"
            if (
                confianca_anterior
                == "alta"
                and confianca_atual
                == "alta"
            )
            else "media"
        )

        return (
            "sugerir_continuidade",
            confianca,
            "mesmo_tema_semantico_especifico",
        )

    if (
        not anterior_generico
        and not atual_generico
        and tema_anterior
        != tema_atual
    ):
        confianca = (
            "alta"
            if (
                confianca_anterior
                == "alta"
                and confianca_atual
                == "alta"
            )
            else "media"
        )

        return (
            "sugerir_quebra",
            confianca,
            "temas_semanticos_especificos_diferentes",
        )

    # Importação e exportação são identidades diferentes,
    # mesmo quando o produto está genérico.
    if (
        direcao_anterior
        and direcao_atual
        and direcao_anterior
        != direcao_atual
    ):
        return (
            "sugerir_quebra",
            "media",
            "direcao_comercial_diferente",
        )

    # Tema genérico e específico, mas com mesma direção
    # e forte suporte de conteúdo.
    if (
        direcao_anterior
        and direcao_anterior
        == direcao_atual
        and (
            anterior_generico
            or atual_generico
        )
        and (
            sobreposicao_linhas
            >= 0.45
            or (
                mapa["media_score"]
                >= 0.50
                and mapa["media_valor"]
                >= 0.40
            )
        )
    ):
        return (
            "sugerir_continuidade",
            "media",
            "mesma_direcao_comercial_com_suporte_de_conteudo",
        )

    if (
        sobreposicao_linhas
        >= 0.60
        and not (
            not anterior_generico
            and not atual_generico
            and tema_anterior
            != tema_atual
        )
    ):
        return (
            "sugerir_continuidade",
            "alta",
            "forte_sobreposicao_de_linhas",
        )

    if (
        mapa["fortes"] >= 2
        and mapa["media_score"] >= 0.65
        and similaridade_ancoras >= 0.35
    ):
        return (
            "sugerir_continuidade",
            "media",
            "mapeamentos_nao_temporais_fortes",
        )

    if (
        anterior_generico
        != atual_generico
        and mapa["fortes"] == 0
        and mapa["media_valor"] <= 0.08
        and similaridade_ancoras <= 0.20
    ):
        return (
            "sugerir_quebra",
            "media",
            "tema_especifico_contra_schema_generico_sem_suporte",
        )

    if (
        mapa["fortes"] == 0
        and mapa["media_valor"] <= 0.03
        and mapa["media_header"] <= 0.15
        and similaridade_ancoras <= 0.15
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


def chave(
    row: dict[str, str],
) -> tuple[str, str, str]:
    return (
        limpar(
            row.get(
                "codigo_recurso_refinado"
            )
        ),
        limpar(
            row.get("ano_anterior")
        ),
        limpar(
            row.get("ano_atual")
        ),
    )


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
        ARQ_FRONTEIRAS,
        ARQ_TRIAGEM_V1,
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

    fronteiras = ler_csv(
        ARQ_FRONTEIRAS
    )

    triagem_v1 = ler_csv(
        ARQ_TRIAGEM_V1
    )

    v1_por_chave = {
        chave(row): row
        for row in triagem_v1
    }

    erros = []
    triagem_v2 = []

    for row in fronteiras:
        tema_anterior, conf_anterior = (
            classificar_tema(
                row.get(
                    "header_anterior_json"
                )
            )
        )

        tema_atual, conf_atual = (
            classificar_tema(
                row.get(
                    "header_atual_json"
                )
            )
        )

        ancoras_anterior = ancoras(
            row.get(
                "header_anterior_json"
            )
        )

        ancoras_atual = ancoras(
            row.get(
                "header_atual_json"
            )
        )

        similaridade_ancoras = (
            jaccard(
                ancoras_anterior,
                ancoras_atual,
            )
        )

        mapa = resumir_mapa(
            row.get(
                "mapa_colunas_json"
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
            conf_anterior,
            tema_atual,
            conf_atual,
            similaridade_ancoras,
            mapa,
            sobreposicao_linhas,
        )

        triagem_v2.append({
            "codigo_recurso_refinado": limpar(
                row.get(
                    "codigo_recurso_refinado"
                )
            ),
            "ano_anterior": limpar(
                row.get("ano_anterior")
            ),
            "ano_atual": limpar(
                row.get("ano_atual")
            ),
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
                conf_anterior
            ),
            "tema_atual": (
                tema_atual
            ),
            "confianca_tema_atual": (
                conf_atual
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
            "score_conteudo_original": limpar(
                row.get(
                    "score_conteudo"
                )
            ),
            "qtd_mapeamentos_nao_temporais": str(
                mapa["quantidade"]
            ),
            "qtd_mapeamentos_nao_temporais_fortes": str(
                mapa["fortes"]
            ),
            "qtd_mapeamentos_nao_temporais_moderados": str(
                mapa["moderados"]
            ),
            "media_score_nao_temporal": (
                fmt(
                    mapa["media_score"]
                )
            ),
            "media_valor_nao_temporal": (
                fmt(
                    mapa["media_valor"]
                )
            ),
            "media_header_nao_temporal": (
                fmt(
                    mapa["media_header"]
                )
            ),
            "mapa_nao_temporal_json": (
                mapa["json"]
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
        for row in triagem_v2
        if row[
            "sugestao_triagem"
        ]
        == "sugerir_continuidade"
    ]

    quebras = [
        row
        for row in triagem_v2
        if row[
            "sugestao_triagem"
        ]
        == "sugerir_quebra"
    ]

    revisao = [
        row
        for row in triagem_v2
        if row[
            "sugestao_triagem"
        ]
        == "revisao_humana"
    ]

    comparacao = []

    for row_v2 in triagem_v2:
        row_v1 = v1_por_chave.get(
            chave(row_v2),
            {},
        )

        tema_mudou = (
            limpar(
                row_v1.get(
                    "tema_anterior"
                )
            )
            != row_v2[
                "tema_anterior"
            ]
            or limpar(
                row_v1.get(
                    "tema_atual"
                )
            )
            != row_v2[
                "tema_atual"
            ]
        )

        sugestao_mudou = (
            limpar(
                row_v1.get(
                    "sugestao_triagem"
                )
            )
            != row_v2[
                "sugestao_triagem"
            ]
        )

        comparacao.append({
            "codigo_recurso_refinado": (
                row_v2[
                    "codigo_recurso_refinado"
                ]
            ),
            "ano_anterior": (
                row_v2[
                    "ano_anterior"
                ]
            ),
            "ano_atual": (
                row_v2[
                    "ano_atual"
                ]
            ),
            "tema_anterior_v1": limpar(
                row_v1.get(
                    "tema_anterior"
                )
            ),
            "tema_anterior_v2": (
                row_v2[
                    "tema_anterior"
                ]
            ),
            "tema_atual_v1": limpar(
                row_v1.get(
                    "tema_atual"
                )
            ),
            "tema_atual_v2": (
                row_v2[
                    "tema_atual"
                ]
            ),
            "sugestao_v1": limpar(
                row_v1.get(
                    "sugestao_triagem"
                )
            ),
            "sugestao_v2": (
                row_v2[
                    "sugestao_triagem"
                ]
            ),
            "fl_tema_mudou": (
                "1"
                if tema_mudou
                else "0"
            ),
            "fl_sugestao_mudou": (
                "1"
                if sugestao_mudou
                else "0"
            ),
        })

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

    campos_comparacao = [
        "codigo_recurso_refinado",
        "ano_anterior",
        "ano_atual",
        "tema_anterior_v1",
        "tema_anterior_v2",
        "tema_atual_v1",
        "tema_atual_v2",
        "sugestao_v1",
        "sugestao_v2",
        "fl_tema_mudou",
        "fl_sugestao_mudou",
    ]

    escrever_csv_atomico(
        ARQ_TRIAGEM_V2,
        triagem_v2,
        campos,
    )

    escrever_csv_atomico(
        ARQ_CONTINUIDADES_V2,
        continuidades,
        campos,
    )

    escrever_csv_atomico(
        ARQ_QUEBRAS_V2,
        quebras,
        campos,
    )

    escrever_csv_atomico(
        ARQ_REVISAO_V2,
        revisao,
        campos,
    )

    escrever_csv_atomico(
        ARQ_COMPARACAO,
        comparacao,
        campos_comparacao,
    )

    temas_infra_invalidos = []

    for row in triagem_v2:
        for lado in (
            "anterior",
            "atual",
        ):
            tema = row[
                f"tema_{lado}"
            ]

            if tema != "infraestrutura_dutos":
                continue

            header = row[
                f"header_{lado}_json"
            ]

            texto = texto_canonico(
                headers_texto(header)
            )

            tokens = set(
                texto.split()
            )

            valido = (
                "duto" in tokens
                or (
                    possui_frase(
                        texto,
                        "produto movimentado",
                    )
                    and "extensao" in tokens
                )
            )

            if not valido:
                temas_infra_invalidos.append(
                    (
                        row[
                            "codigo_recurso_refinado"
                        ],
                        lado,
                        header,
                    )
                )

    def buscar(
        codigo: str,
        ano_anterior: str,
        ano_atual: str,
    ) -> dict[str, str] | None:
        return next(
            (
                row
                for row in triagem_v2
                if (
                    row[
                        "codigo_recurso_refinado"
                    ]
                    == codigo
                    and row[
                        "ano_anterior"
                    ]
                    == ano_anterior
                    and row[
                        "ano_atual"
                    ]
                    == ano_atual
                )
            ),
            None,
        )

    t253 = buscar(
        "Tabela 2.53",
        "2020",
        "2021",
    )

    t257 = buscar(
        "Tabela 2.57",
        "2024",
        "2025",
    )

    t259 = buscar(
        "Tabela 2.59",
        "2020",
        "2021",
    )

    t260 = buscar(
        "Tabela 2.60",
        "2021",
        "2022",
    )

    t261 = buscar(
        "Tabela 2.61",
        "2023",
        "2024",
    )

    temas_mudaram = sum(
        1
        for row in comparacao
        if row["fl_tema_mudou"]
        == "1"
    )

    sugestoes_mudaram = sum(
        1
        for row in comparacao
        if row[
            "fl_sugestao_mudou"
        ]
        == "1"
    )

    contagem_motivos = Counter(
        row["motivo_sugestao"]
        for row in triagem_v2
    )

    criterios = {
        "60_fronteiras_retriadas": (
            len(triagem_v2) == 60
        ),
        "particao_fecha_60": (
            len(continuidades)
            + len(quebras)
            + len(revisao)
            == 60
        ),
        "zero_infraestrutura_dutos_por_substring_produto": (
            len(
                temas_infra_invalidos
            )
            == 0
        ),
        "tabela_2_53_nao_classificada_como_dutos": (
            t253 is not None
            and t253["tema_anterior"]
            != "infraestrutura_dutos"
            and t253["tema_atual"]
            != "infraestrutura_dutos"
        ),
        "tabela_2_57_2025_classificada_como_derivados": (
            t257 is not None
            and t257["tema_atual"]
            == "balanca_comercial_derivados"
        ),
        "tabela_2_59_2020_classificada_como_exportacao_gnl": (
            t259 is not None
            and t259[
                "tema_anterior"
            ]
            == "exportacao_gnl"
        ),
        "tabela_2_60_sem_falso_duto": (
            t260 is not None
            and t260["tema_anterior"]
            != "infraestrutura_dutos"
            and t260["tema_atual"]
            != "infraestrutura_dutos"
        ),
        "tabela_2_61_sem_falso_duto": (
            t261 is not None
            and t261["tema_anterior"]
            != "infraestrutura_dutos"
            and t261["tema_atual"]
            != "infraestrutura_dutos"
        ),
        "nenhuma_decisao_aprovada_automaticamente": (
            all(
                row[
                    "status_decisao"
                ]
                == "candidato_nao_aprovado"
                for row in triagem_v2
            )
        ),
        "nenhum_erro": (
            len(erros) == 0
        ),
    }

    status = (
        "APROVADO_CLASSIFICADOR_LEXICAL_V2_PARA_REVISAO"
        if all(
            criterios.values()
        )
        else "REVISAR_CLASSIFICADOR_LEXICAL_V2"
    )

    resumo = [{
        "qtd_fronteiras_avaliadas": str(
            len(triagem_v2)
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
        "qtd_temas_alterados_v1_v2": str(
            temas_mudaram
        ),
        "qtd_sugestoes_alteradas_v1_v2": str(
            sugestoes_mudaram
        ),
        "qtd_infraestrutura_dutos_invalidos": str(
            len(
                temas_infra_invalidos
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
        "# Retriagem Lexical V2 — Seção 2"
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
        f"{len(triagem_v2)}"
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
        f"- Temas alterados entre V1 e V2: "
        f"{temas_mudaram}"
    )
    linhas.append(
        f"- Sugestões alteradas entre V1 e V2: "
        f"{sugestoes_mudaram}"
    )
    linhas.append(
        f"- Classificações inválidas como dutos: "
        f"{len(temas_infra_invalidos)}"
    )
    linhas.append(
        f"- Erros: {len(erros)}"
    )
    linhas.append("")
    linhas.append("## Correções aplicadas")
    linhas.append("")
    linhas.append(
        "- `duto` passou a ser reconhecido somente "
        "como palavra completa."
    )
    linhas.append(
        "- `produto` não pode mais acionar a família "
        "`infraestrutura_dutos`."
    )
    linhas.append(
        "- Comércio de derivados é avaliado antes de "
        "comércio de petróleo bruto."
    )
    linhas.append(
        "- `importado`, `exportado` e variações foram "
        "normalizados para importação e exportação."
    )
    linhas.append(
        "- GNL, barril, m³ e BTU passaram a auxiliar "
        "na identificação semântica."
    )
    linhas.append(
        "- Nenhuma sugestão foi aprovada automaticamente."
    )
    linhas.append("")
    linhas.append("## Motivos das sugestões V2")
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

    if temas_infra_invalidos:
        linhas.append("")
        linhas.append(
            "## Classificações inválidas como dutos"
        )
        linhas.append("")

        for item in temas_infra_invalidos:
            linhas.append(
                f"- {item}"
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
            f"fronteiras={len(triagem_v2)} | "
            f"continuidades={len(continuidades)} | "
            f"quebras={len(quebras)} | "
            f"revisao={len(revisao)} | "
            f"temas_mudaram={temas_mudaram} | "
            f"sugestoes_mudaram={sugestoes_mudaram} | "
            f"dutos_invalidos="
            f"{len(temas_infra_invalidos)} | "
            f"erros={len(erros)} | "
            f"status={status}\n"
        )

    print()
    print(
        "[OK] Retriagem lexical V2 concluida."
    )
    print(
        f"[OK] Fronteiras: "
        f"{len(triagem_v2)}"
    )
    print(
        f"[OK] Continuidades: "
        f"{len(continuidades)}"
    )
    print(
        f"[OK] Quebras: "
        f"{len(quebras)}"
    )
    print(
        f"[OK] Revisao humana: "
        f"{len(revisao)}"
    )
    print(
        f"[OK] Temas alterados V1/V2: "
        f"{temas_mudaram}"
    )
    print(
        f"[OK] Sugestoes alteradas V1/V2: "
        f"{sugestoes_mudaram}"
    )
    print(
        f"[OK] Dutos invalidos: "
        f"{len(temas_infra_invalidos)}"
    )
    print(
        f"[OK] Erros: {len(erros)}"
    )
    print(f"[OK] Status: {status}")
    print(
        f"[OK] Triagem V2: "
        f"{ARQ_TRIAGEM_V2}"
    )
    print(
        f"[OK] Comparacao V1/V2: "
        f"{ARQ_COMPARACAO}"
    )
    print(
        f"[OK] Resumo: {ARQ_RESUMO}"
    )
    print(f"[OK] QA: {ARQ_QA}")
    print(f"[OK] Log: {ARQ_LOG}")


if __name__ == "__main__":
    main()
