from __future__ import annotations

import csv
import hashlib
import json
import os
import re
import unicodedata
from collections import Counter, defaultdict
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation, getcontext
from pathlib import Path


getcontext().prec = 50


BASE = Path(os.environ["ANP_BASE_DIR"]).expanduser().resolve()

DATASET_DIR = (
    BASE
    / "30_datasets_tratados"
    / "anp_anuario_estatistico"
)

CATALOGO_DIR = DATASET_DIR / "catalogo"

CURADO_DIR = (
    DATASET_DIR
    / "01_tratado_kaggle"
    / "_curado_secao_01"
)

APP_DIR = (
    BASE
    / "10_apps_publicaveis"
    / "app_anp_anuario_pipeline"
)

LOG_DIR = APP_DIR / "logs"

ARQ_HISTORICO = (
    CATALOGO_DIR
    / "anp_anuario_historico_harmonizado_segmentado_piloto_secao_01.csv"
)

ARQ_DICIONARIO = (
    CATALOGO_DIR
    / "anp_anuario_dicionario_semantico_secao_01.csv"
)

ARQ_HISTORICO_FINAL = (
    CATALOGO_DIR
    / "anp_anuario_historico_identidade_final_secao_01.csv"
)

ARQ_CURADORIA_MASTER = (
    CATALOGO_DIR
    / "anp_anuario_curadoria_edicao_mais_recente_secao_01.csv"
)

ARQ_MANIFEST = (
    CATALOGO_DIR
    / "anp_anuario_manifest_curado_secao_01.csv"
)

ARQ_RESUMO = (
    CATALOGO_DIR
    / "anp_anuario_resumo_curadoria_final_secao_01.csv"
)

ARQ_COLISOES = (
    CATALOGO_DIR
    / "anp_anuario_colisoes_identidade_final_secao_01.csv"
)

ARQ_QA = (
    CATALOGO_DIR
    / "anp_anuario_qa_curadoria_final_secao_01.md"
)

ARQ_LOG = (
    LOG_DIR
    / "bloco_02g_a_materializacao_curada_secao_01.log"
)

csv.field_size_limit(
    100 * 1024 * 1024
)

VALORES_GENERICOS = {
    "",
    "outro",
    "outros",
    "total",
    "totais",
    "mundo",
    "total mundial",
    "uniao europeia",
    "ocde",
    "opep",
    "nao opep",
    "comunidade dos estados independentes",
}

AUSENTE = "__AUSENTE__"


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

    valor = str(valor).replace(
        "\xa0",
        " ",
    )

    valor = re.sub(
        r"\s+",
        " ",
        valor,
    )

    return valor.strip()


def inteiro(
    valor: str | None,
) -> int:
    texto = limpar(valor)

    return int(texto) if texto.isdigit() else 0


def ler_csv_catalogo(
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
    delimiter: str,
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
            delimiter=delimiter,
            extrasaction="ignore",
            lineterminator="\n",
        )

        writer.writeheader()
        writer.writerows(registros)

    temporario.replace(caminho)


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


def normalizar(
    valor: str | None,
) -> str:
    texto = limpar(valor)
    texto = sem_acentos(texto)
    texto = texto.casefold()

    texto = re.sub(
        r"\s*\(\s*\d+\s*\)\s*$",
        "",
        texto,
    )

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


def ler_json(
    valor: str | None,
) -> dict[str, str]:
    texto = limpar(valor)

    if texto == "":
        return {}

    try:
        objeto = json.loads(texto)

    except Exception:
        return {}

    if not isinstance(objeto, dict):
        return {}

    return {
        limpar(chave): limpar(valor)
        for chave, valor in objeto.items()
    }


def json_estavel(
    valores: dict[str, str],
) -> str:
    return json.dumps(
        valores,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )


def hash_identidade(
    codigo_recurso: str,
    identidade_json: str,
) -> str:
    texto = (
        f"{codigo_recurso}|"
        f"{identidade_json}"
    )

    return hashlib.sha256(
        texto.encode("utf-8")
    ).hexdigest()[:24]


def hash_arquivo(
    caminho: Path,
) -> str:
    sha = hashlib.sha256()

    with caminho.open("rb") as arquivo:
        while True:
            bloco = arquivo.read(
                1024 * 1024
            )

            if not bloco:
                break

            sha.update(bloco)

    return sha.hexdigest()


def decimal_ou_none(
    valor: str | None,
) -> Decimal | None:
    texto = limpar(valor)

    if texto in {
        "",
        AUSENTE,
    }:
        return None

    try:
        return Decimal(texto)

    except InvalidOperation:
        return None


def formatar_decimal(
    valor: Decimal | None,
) -> str:
    if valor is None:
        return ""

    texto = format(
        valor,
        "f",
    )

    if "." in texto:
        texto = texto.rstrip(
            "0"
        ).rstrip(".")

    if texto in {
        "",
        "-0",
        "+0",
    }:
        return "0"

    return texto


def diferenca_relativa(
    valor_a: Decimal,
    valor_b: Decimal,
) -> Decimal:
    diferenca = abs(
        valor_a - valor_b
    )

    denominador = max(
        abs(valor_a),
        abs(valor_b),
        Decimal("1E-30"),
    )

    return diferenca / denominador


def classificar_revisao(
    registros: list[dict[str, str]],
) -> tuple[str, str, str]:
    if len(registros) == 1:
        return (
            "observacao_unica",
            "1",
            "",
        )

    valores_textuais = [
        limpar(
            row.get(
                "valor_medida_comparacao"
            )
        )
        for row in registros
    ]

    valores_distintos_textuais = sorted(
        set(valores_textuais)
    )

    valores_decimais = [
        decimal_ou_none(valor)
        for valor in valores_textuais
    ]

    if any(
        valor is None
        for valor in valores_decimais
    ):
        if len(
            valores_distintos_textuais
        ) == 1:
            return (
                "repetida_sem_revisao",
                "1",
                "",
            )

        return (
            "revisao_valor_nao_numerico_ou_ausente",
            str(
                len(
                    valores_distintos_textuais
                )
            ),
            "",
        )

    numeros = [
        valor
        for valor in valores_decimais
        if valor is not None
    ]

    minimo = min(numeros)
    maximo = max(numeros)

    amplitude = diferenca_relativa(
        minimo,
        maximo,
    )

    if amplitude == 0:
        classificacao = (
            "repetida_sem_revisao"
        )

    elif amplitude <= Decimal(
        "0.000000000001"
    ):
        classificacao = (
            "equivalente_precisao_computacional"
        )

    elif amplitude <= Decimal(
        "0.0001"
    ):
        classificacao = (
            "equivalente_arredondamento"
        )

    elif amplitude <= Decimal(
        "0.001"
    ):
        classificacao = (
            "revisao_muito_pequena"
        )

    elif amplitude <= Decimal(
        "0.01"
    ):
        classificacao = (
            "revisao_pequena"
        )

    elif amplitude <= Decimal(
        "0.05"
    ):
        classificacao = (
            "revisao_moderada"
        )

    else:
        classificacao = (
            "revisao_material"
        )

    return (
        classificacao,
        str(
            len(
                set(numeros)
            )
        ),
        formatar_decimal(amplitude),
    )


def slug_codigo(
    codigo: str,
) -> str:
    slug = normalizar(codigo)
    slug = slug.replace(" ", "_")

    return slug


def construir_identidade(
    codigo: str,
    dimensoes_norm: dict[str, str],
    ano: str,
    regioes: set[str],
) -> tuple[str, str, str]:
    pais = dimensoes_norm.get(
        "pais",
        "",
    )

    tipo_petroleo = (
        dimensoes_norm.get(
            "tipo_petroleo",
            "",
        )
    )

    if tipo_petroleo:
        tipo = "tipo_petroleo_ano"

        identidade = {
            "tipo_petroleo": tipo_petroleo,
            "ano": ano,
        }

    elif pais and pais in regioes:
        tipo = "agregado_regional_ano"

        identidade = {
            "regiao_agregada": pais,
            "ano": ano,
        }

    elif (
        pais
        and pais not in VALORES_GENERICOS
        and pais not in regioes
    ):
        tipo = "pais_ano"

        identidade = {
            "pais": pais,
            "ano": ano,
        }

    else:
        tipo = "agregado_contextual"

        identidade = dict(
            dimensoes_norm
        )

        identidade["ano"] = ano

    identidade_json = json_estavel(
        identidade
    )

    return (
        tipo,
        identidade_json,
        hash_identidade(
            codigo,
            identidade_json,
        ),
    )


def main() -> None:
    CATALOGO_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    CURADO_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    LOG_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    print(f"[INFO] BASE: {BASE}")

    entradas = [
        ARQ_HISTORICO,
        ARQ_DICIONARIO,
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

    historico = ler_csv_catalogo(
        ARQ_HISTORICO
    )

    dicionario = ler_csv_catalogo(
        ARQ_DICIONARIO
    )

    erros = []

    dicionario_por_serie: dict[
        str,
        list[dict[str, str]],
    ] = defaultdict(list)

    for row in dicionario:
        codigo = limpar(
            row.get("codigo_recurso")
        )

        dicionario_por_serie[
            codigo
        ].append(row)

    for grupo in (
        dicionario_por_serie.values()
    ):
        grupo.sort(
            key=lambda row: inteiro(
                row.get("ordem_canonica")
            )
        )

    regioes_por_serie: dict[
        str,
        set[str],
    ] = defaultdict(set)

    for row in historico:
        codigo = limpar(
            row.get("codigo_recurso")
        )

        regiao = normalizar(
            row.get(
                "regiao_geografica_comparacao"
            )
        )

        if regiao:
            regioes_por_serie[
                codigo
            ].add(regiao)

    anos_por_serie_edicao: dict[
        str,
        dict[str, set[str]],
    ] = defaultdict(
        lambda: defaultdict(set)
    )

    preparados = []

    for row in historico:
        codigo = limpar(
            row.get("codigo_recurso")
        )

        edicao = limpar(
            row.get("ano_anuario")
        )

        ano = limpar(
            row.get("ano_observacao")
        )

        dimensoes_comparacao = ler_json(
            row.get(
                "dimensoes_comparacao_json"
            )
        )

        dimensoes_harmonizadas = ler_json(
            row.get(
                "dimensoes_harmonizadas_json"
            )
        )

        dimensoes_originais = ler_json(
            row.get(
                "dimensoes_originais_json"
            )
        )

        if not dimensoes_comparacao:
            erros.append(
                "dimensoes_comparacao_invalidas:"
                + limpar(
                    row.get("id_registro")
                )
            )
            continue

        dimensoes_norm = {
            nome: (
                limpar(valor)
                if nome == "ano"
                else normalizar(valor)
            )
            for nome, valor
            in dimensoes_comparacao.items()
        }

        (
            tipo_identidade,
            identidade_json,
            id_identidade,
        ) = construir_identidade(
            codigo,
            dimensoes_norm,
            ano,
            regioes_por_serie[
                codigo
            ],
        )

        preparado = {
            **row,
            "tipo_identidade_final": (
                tipo_identidade
            ),
            "identidade_final_json": (
                identidade_json
            ),
            "id_identidade_final": (
                id_identidade
            ),
            "_dimensoes_harmonizadas": (
                dimensoes_harmonizadas
            ),
            "_dimensoes_originais": (
                dimensoes_originais
            ),
        }

        preparados.append(
            preparado
        )

        anos_por_serie_edicao[
            codigo
        ][edicao].add(ano)

    grupos_edicao: dict[
        tuple[str, str, str],
        list[dict[str, str]],
    ] = defaultdict(list)

    grupos_identidade: dict[
        tuple[str, str],
        list[dict[str, str]],
    ] = defaultdict(list)

    for row in preparados:
        codigo = row[
            "codigo_recurso"
        ]

        edicao = row[
            "ano_anuario"
        ]

        identidade = row[
            "id_identidade_final"
        ]

        grupos_edicao[
            (
                codigo,
                edicao,
                identidade,
            )
        ].append(row)

        grupos_identidade[
            (
                codigo,
                identidade,
            )
        ].append(row)

    colisoes = []

    for (
        codigo,
        edicao,
        identidade,
    ), registros in sorted(
        grupos_edicao.items()
    ):
        if len(registros) <= 1:
            continue

        colisoes.append({
            "codigo_recurso": codigo,
            "ano_anuario": edicao,
            "id_identidade_final": (
                identidade
            ),
            "tipo_identidade_final": (
                registros[0][
                    "tipo_identidade_final"
                ]
            ),
            "identidade_final_json": (
                registros[0][
                    "identidade_final_json"
                ]
            ),
            "qtd_registros": str(
                len(registros)
            ),
            "ids_registro_json": (
                json.dumps(
                    [
                        row["id_registro"]
                        for row in registros
                    ],
                    ensure_ascii=False,
                )
            ),
            "valores_json": (
                json.dumps(
                    [
                        row[
                            "valor_medida_comparacao"
                        ]
                        for row in registros
                    ],
                    ensure_ascii=False,
                )
            ),
            "status": (
                "identidade_final_nao_univoca"
            ),
        })

    campos_colisoes = [
        "codigo_recurso",
        "ano_anuario",
        "id_identidade_final",
        "tipo_identidade_final",
        "identidade_final_json",
        "qtd_registros",
        "ids_registro_json",
        "valores_json",
        "status",
    ]

    escrever_csv_atomico(
        ARQ_COLISOES,
        colisoes,
        campos_colisoes,
        ";",
    )

    if colisoes:
        print(
            "[ATENCAO] Foram encontradas "
            "colisoes na identidade final."
        )
        print(
            "[ATENCAO] A camada curada "
            "nao sera materializada."
        )
        print(
            f"[ATENCAO] Consulte: "
            f"{ARQ_COLISOES}"
        )
        return

    selecionados = []
    historico_final = []
    curados_por_serie: dict[
        str,
        list[dict[str, str]],
    ] = defaultdict(list)

    resumo_por_serie: dict[
        str,
        Counter,
    ] = defaultdict(Counter)

    for (
        codigo,
        identidade,
    ), registros in sorted(
        grupos_identidade.items()
    ):
        registros.sort(
            key=lambda row: (
                inteiro(
                    row.get(
                        "ano_anuario"
                    )
                ),
                limpar(
                    row.get("id_registro")
                ),
            )
        )

        selecionado = registros[-1]

        primeira_edicao = limpar(
            registros[0].get(
                "ano_anuario"
            )
        )

        ultima_edicao = limpar(
            selecionado.get(
                "ano_anuario"
            )
        )

        edicoes = sorted({
            limpar(
                row.get("ano_anuario")
            )
            for row in registros
        }, key=inteiro)

        presente_2024 = any(
            limpar(
                row.get("ano_anuario")
            )
            == "2024"
            for row in registros
        )

        presente_2025 = any(
            limpar(
                row.get("ano_anuario")
            )
            == "2025"
            for row in registros
        )

        ano_observacao = limpar(
            selecionado.get(
                "ano_observacao"
            )
        )

        anos_2024 = (
            anos_por_serie_edicao[
                codigo
            ].get("2024", set())
        )

        anos_2025 = (
            anos_por_serie_edicao[
                codigo
            ].get("2025", set())
        )

        ano_comum_2024_2025 = (
            ano_observacao in anos_2024
            and ano_observacao in anos_2025
        )

        if presente_2024 and presente_2025:
            status_cobertura = (
                "presente_2024_e_2025"
            )

        elif (
            not presente_2024
            and presente_2025
            and ano_comum_2024_2025
        ):
            status_cobertura = (
                "entrada_cobertura_edicao_2025"
            )

        elif (
            not presente_2024
            and presente_2025
        ):
            status_cobertura = (
                "entrada_janela_temporal_2025"
            )

        elif (
            presente_2024
            and not presente_2025
            and ano_observacao
            in anos_2025
        ):
            status_cobertura = (
                "saida_cobertura_edicao_2025"
            )

        elif (
            presente_2024
            and not presente_2025
        ):
            status_cobertura = (
                "saida_janela_temporal_2025"
            )

        elif (
            not presente_2025
            and ano_observacao
            in anos_2025
        ):
            status_cobertura = (
                "ausente_antes_da_edicao_2024"
            )

        else:
            status_cobertura = (
                "historico_fora_da_janela_atual"
            )

        (
            classificacao_revisao,
            qtd_valores_distintos,
            amplitude_relativa,
        ) = classificar_revisao(
            registros
        )

        anterior = (
            registros[-2]
            if len(registros) > 1
            else None
        )

        valor_selecionado_decimal = (
            decimal_ou_none(
                selecionado.get(
                    "valor_medida_comparacao"
                )
            )
        )

        valor_anterior_decimal = (
            decimal_ou_none(
                anterior.get(
                    "valor_medida_comparacao"
                )
            )
            if anterior
            else None
        )

        diferenca_ultima_revisao = ""

        if (
            valor_selecionado_decimal
            is not None
            and valor_anterior_decimal
            is not None
        ):
            diferenca_ultima_revisao = (
                formatar_decimal(
                    diferenca_relativa(
                        valor_anterior_decimal,
                        valor_selecionado_decimal,
                    )
                )
            )

        dimensoes_curadas = dict(
            selecionado[
                "_dimensoes_harmonizadas"
            ]
        )

        regiao_comparacao = limpar(
            selecionado.get(
                "regiao_geografica_comparacao"
            )
        )

        if regiao_comparacao:
            dimensoes_curadas[
                "regiao_geografica"
            ] = regiao_comparacao

        if (
            selecionado[
                "tipo_identidade_final"
            ]
            == "agregado_regional_ano"
        ):
            regiao_agregada = limpar(
                selecionado[
                    "_dimensoes_harmonizadas"
                ].get("pais")
            )

            if regiao_agregada:
                dimensoes_curadas[
                    "regiao_geografica"
                ] = regiao_agregada

            dimensoes_curadas[
                "pais"
            ] = ""

        tipo_identidade = selecionado[
            "tipo_identidade_final"
        ]

        if tipo_identidade == "pais_ano":
            entidade = limpar(
                dimensoes_curadas.get(
                    "pais"
                )
            )

            nivel = "pais"

        elif (
            tipo_identidade
            == "agregado_regional_ano"
        ):
            entidade = limpar(
                dimensoes_curadas.get(
                    "regiao_geografica"
                )
            )

            nivel = "regiao_agregada"

        elif (
            tipo_identidade
            == "tipo_petroleo_ano"
        ):
            entidade = limpar(
                dimensoes_curadas.get(
                    "tipo_petroleo"
                )
            )

            nivel = "tipo_petroleo"

        else:
            entidade = (
                limpar(
                    dimensoes_curadas.get(
                        "pais"
                    )
                )
                or limpar(
                    dimensoes_curadas.get(
                        "regiao_geografica"
                    )
                )
                or limpar(
                    dimensoes_curadas.get(
                        "bloco"
                    )
                )
                or "agregado_contextual"
            )

            nivel = "agregado_contextual"

        schema = (
            dicionario_por_serie[
                codigo
            ]
        )

        dimensoes_schema = [
            limpar(
                row.get("nome_canonico")
            )
            for row in schema
            if limpar(
                row.get("papel_canonico")
            )
            == "dimensao"
        ]

        medidas_schema = [
            limpar(
                row.get("nome_canonico")
            )
            for row in schema
            if limpar(
                row.get("papel_canonico")
            )
            == "medida"
        ]

        medida = (
            medidas_schema[0]
            if len(medidas_schema) == 1
            else limpar(
                selecionado.get(
                    "nome_medida"
                )
            )
        )

        row_curado = {
            "id_identidade_observacao": (
                identidade
            ),
            "tipo_identidade": (
                tipo_identidade
            ),
            "nivel_observacao": nivel,
            "entidade_observacao": (
                entidade
            ),
            "ano": ano_observacao,
        }

        for dimensao in dimensoes_schema:
            row_curado[dimensao] = limpar(
                dimensoes_curadas.get(
                    dimensao
                )
            )

        row_curado[medida] = limpar(
            selecionado.get(
                "valor_medida"
            )
        )

        row_curado.update({
            "ano_anuario_selecionado": (
                ultima_edicao
            ),
            "ano_anuario_anterior": (
                limpar(
                    anterior.get(
                        "ano_anuario"
                    )
                )
                if anterior
                else ""
            ),
            "valor_edicao_anterior": (
                limpar(
                    anterior.get(
                        "valor_medida"
                    )
                )
                if anterior
                else ""
            ),
            "primeira_edicao_historica": (
                primeira_edicao
            ),
            "ultima_edicao_historica": (
                ultima_edicao
            ),
            "qtd_edicoes_historicas": str(
                len(edicoes)
            ),
            "edicoes_historicas": (
                "|".join(edicoes)
            ),
            "classificacao_revisao_historica": (
                classificacao_revisao
            ),
            "qtd_valores_distintos_historicos": (
                qtd_valores_distintos
            ),
            "amplitude_relativa_historica": (
                amplitude_relativa
            ),
            "diferenca_relativa_ultima_revisao": (
                diferenca_ultima_revisao
            ),
            "status_cobertura_edicao_2025": (
                status_cobertura
            ),
            "fl_presente_edicao_2024": (
                "1"
                if presente_2024
                else "0"
            ),
            "fl_presente_edicao_2025": (
                "1"
                if presente_2025
                else "0"
            ),
            "motivo_selecao": (
                "maior_ano_anuario_"
                "disponivel_por_identidade"
            ),
            "id_registro_selecionado": (
                limpar(
                    selecionado.get(
                        "id_registro"
                    )
                )
            ),
            "id_recurso_selecionado": (
                limpar(
                    selecionado.get(
                        "id_recurso"
                    )
                )
            ),
            "arquivo_origem_selecionado": (
                limpar(
                    selecionado.get(
                        "arquivo_origem"
                    )
                )
            ),
            "registro_logico_origem": (
                limpar(
                    selecionado.get(
                        "registro_logico_origem"
                    )
                )
            ),
            "dimensoes_fonte_selecionada_json": (
                json_estavel(
                    selecionado[
                        "_dimensoes_originais"
                    ]
                )
            ),
            "dimensoes_harmonizadas_selecionada_json": (
                json_estavel(
                    selecionado[
                        "_dimensoes_harmonizadas"
                    ]
                )
            ),
            "dimensoes_curadas_json": (
                json_estavel(
                    dimensoes_curadas
                )
            ),
            "identidade_final_json": (
                selecionado[
                    "identidade_final_json"
                ]
            ),
        })

        curados_por_serie[
            codigo
        ].append(row_curado)

        selecionados.append({
            "codigo_recurso": codigo,
            "id_identidade_observacao": (
                identidade
            ),
            "tipo_identidade": (
                tipo_identidade
            ),
            "nivel_observacao": nivel,
            "entidade_observacao": (
                entidade
            ),
            "ano_observacao": (
                ano_observacao
            ),
            "nome_medida": medida,
            "valor_selecionado": limpar(
                selecionado.get(
                    "valor_medida"
                )
            ),
            "ano_anuario_selecionado": (
                ultima_edicao
            ),
            "ano_anuario_anterior": (
                limpar(
                    anterior.get(
                        "ano_anuario"
                    )
                )
                if anterior
                else ""
            ),
            "valor_edicao_anterior": (
                limpar(
                    anterior.get(
                        "valor_medida"
                    )
                )
                if anterior
                else ""
            ),
            "primeira_edicao_historica": (
                primeira_edicao
            ),
            "ultima_edicao_historica": (
                ultima_edicao
            ),
            "qtd_edicoes_historicas": str(
                len(edicoes)
            ),
            "edicoes_historicas": (
                "|".join(edicoes)
            ),
            "classificacao_revisao_historica": (
                classificacao_revisao
            ),
            "qtd_valores_distintos_historicos": (
                qtd_valores_distintos
            ),
            "amplitude_relativa_historica": (
                amplitude_relativa
            ),
            "status_cobertura_edicao_2025": (
                status_cobertura
            ),
            "dimensoes_curadas_json": (
                json_estavel(
                    dimensoes_curadas
                )
            ),
            "identidade_final_json": (
                selecionado[
                    "identidade_final_json"
                ]
            ),
            "id_registro_selecionado": (
                limpar(
                    selecionado.get(
                        "id_registro"
                    )
                )
            ),
            "arquivo_origem_selecionado": (
                limpar(
                    selecionado.get(
                        "arquivo_origem"
                    )
                )
            ),
            "registro_logico_origem": (
                limpar(
                    selecionado.get(
                        "registro_logico_origem"
                    )
                )
            ),
            "motivo_selecao": (
                "maior_ano_anuario_"
                "disponivel_por_identidade"
            ),
        })

        resumo_por_serie[
            codigo
        ]["identidades"] += 1

        resumo_por_serie[
            codigo
        ][tipo_identidade] += 1

        resumo_por_serie[
            codigo
        ][classificacao_revisao] += 1

        resumo_por_serie[
            codigo
        ][status_cobertura] += 1

        for row in registros:
            selecionado_flag = (
                limpar(
                    row.get("id_registro")
                )
                == limpar(
                    selecionado.get(
                        "id_registro"
                    )
                )
            )

            historico_final.append({
                "codigo_recurso": codigo,
                "id_identidade_observacao": (
                    identidade
                ),
                "tipo_identidade": (
                    tipo_identidade
                ),
                "identidade_final_json": (
                    row[
                        "identidade_final_json"
                    ]
                ),
                "ano_observacao": limpar(
                    row.get(
                        "ano_observacao"
                    )
                ),
                "ano_anuario": limpar(
                    row.get(
                        "ano_anuario"
                    )
                ),
                "nome_medida": limpar(
                    row.get(
                        "nome_medida"
                    )
                ),
                "valor_medida": limpar(
                    row.get(
                        "valor_medida"
                    )
                ),
                "valor_medida_comparacao": (
                    limpar(
                        row.get(
                            "valor_medida_comparacao"
                        )
                    )
                ),
                "fl_selecionado_curadoria": (
                    "1"
                    if selecionado_flag
                    else "0"
                ),
                "ano_anuario_selecionado": (
                    ultima_edicao
                ),
                "classificacao_revisao_historica": (
                    classificacao_revisao
                ),
                "status_cobertura_edicao_2025": (
                    status_cobertura
                ),
                "id_registro": limpar(
                    row.get("id_registro")
                ),
                "id_recurso": limpar(
                    row.get("id_recurso")
                ),
                "arquivo_origem": limpar(
                    row.get(
                        "arquivo_origem"
                    )
                ),
                "registro_logico_origem": (
                    limpar(
                        row.get(
                            "registro_logico_origem"
                        )
                    )
                ),
                "dimensoes_originais_json": (
                    limpar(
                        row.get(
                            "dimensoes_originais_json"
                        )
                    )
                ),
                "dimensoes_harmonizadas_json": (
                    limpar(
                        row.get(
                            "dimensoes_harmonizadas_json"
                        )
                    )
                ),
                "dimensoes_comparacao_json": (
                    limpar(
                        row.get(
                            "dimensoes_comparacao_json"
                        )
                    )
                ),
                "motivo_selecao": (
                    "maior_ano_anuario_"
                    "disponivel_por_identidade"
                ),
            })

    manifest = []

    for codigo in sorted(
        curados_por_serie
    ):
        registros = curados_por_serie[
            codigo
        ]

        registros.sort(
            key=lambda row: (
                inteiro(row.get("ano")),
                normalizar(
                    row.get(
                        "entidade_observacao"
                    )
                ),
                row[
                    "id_identidade_observacao"
                ],
            )
        )

        schema = (
            dicionario_por_serie[
                codigo
            ]
        )

        dimensoes_schema = [
            limpar(
                row.get("nome_canonico")
            )
            for row in schema
            if limpar(
                row.get("papel_canonico")
            )
            == "dimensao"
        ]

        medidas_schema = [
            limpar(
                row.get("nome_canonico")
            )
            for row in schema
            if limpar(
                row.get("papel_canonico")
            )
            == "medida"
        ]

        medida = (
            medidas_schema[0]
            if medidas_schema
            else "valor"
        )

        campos_saida = [
            "id_identidade_observacao",
            "tipo_identidade",
            "nivel_observacao",
            "entidade_observacao",
            *[
                campo
                for campo in dimensoes_schema
                if campo != "ano"
            ],
            "ano",
            medida,
            "ano_anuario_selecionado",
            "ano_anuario_anterior",
            "valor_edicao_anterior",
            "primeira_edicao_historica",
            "ultima_edicao_historica",
            "qtd_edicoes_historicas",
            "edicoes_historicas",
            "classificacao_revisao_historica",
            "qtd_valores_distintos_historicos",
            "amplitude_relativa_historica",
            "diferenca_relativa_ultima_revisao",
            "status_cobertura_edicao_2025",
            "fl_presente_edicao_2024",
            "fl_presente_edicao_2025",
            "motivo_selecao",
            "id_registro_selecionado",
            "id_recurso_selecionado",
            "arquivo_origem_selecionado",
            "registro_logico_origem",
            "dimensoes_fonte_selecionada_json",
            "dimensoes_harmonizadas_selecionada_json",
            "dimensoes_curadas_json",
            "identidade_final_json",
        ]

        nome_arquivo = (
            "anp_anuario_curado_secao_01_"
            f"{slug_codigo(codigo)}.csv"
        )

        caminho_saida = (
            CURADO_DIR
            / nome_arquivo
        )

        escrever_csv_atomico(
            caminho_saida,
            registros,
            campos_saida,
            ",",
        )

        manifest.append({
            "codigo_recurso": codigo,
            "arquivo_saida": str(
                caminho_saida.relative_to(
                    DATASET_DIR
                )
            ).replace("\\", "/"),
            "qtd_linhas": str(
                len(registros)
            ),
            "qtd_colunas": str(
                len(campos_saida)
            ),
            "colunas_json": json.dumps(
                campos_saida,
                ensure_ascii=False,
            ),
            "sha256": hash_arquivo(
                caminho_saida
            ),
            "status": (
                "curado_edicao_mais_"
                "recente_por_identidade"
            ),
        })

    campos_historico = [
        "codigo_recurso",
        "id_identidade_observacao",
        "tipo_identidade",
        "identidade_final_json",
        "ano_observacao",
        "ano_anuario",
        "nome_medida",
        "valor_medida",
        "valor_medida_comparacao",
        "fl_selecionado_curadoria",
        "ano_anuario_selecionado",
        "classificacao_revisao_historica",
        "status_cobertura_edicao_2025",
        "id_registro",
        "id_recurso",
        "arquivo_origem",
        "registro_logico_origem",
        "dimensoes_originais_json",
        "dimensoes_harmonizadas_json",
        "dimensoes_comparacao_json",
        "motivo_selecao",
    ]

    campos_master = [
        "codigo_recurso",
        "id_identidade_observacao",
        "tipo_identidade",
        "nivel_observacao",
        "entidade_observacao",
        "ano_observacao",
        "nome_medida",
        "valor_selecionado",
        "ano_anuario_selecionado",
        "ano_anuario_anterior",
        "valor_edicao_anterior",
        "primeira_edicao_historica",
        "ultima_edicao_historica",
        "qtd_edicoes_historicas",
        "edicoes_historicas",
        "classificacao_revisao_historica",
        "qtd_valores_distintos_historicos",
        "amplitude_relativa_historica",
        "status_cobertura_edicao_2025",
        "dimensoes_curadas_json",
        "identidade_final_json",
        "id_registro_selecionado",
        "arquivo_origem_selecionado",
        "registro_logico_origem",
        "motivo_selecao",
    ]

    campos_manifest = [
        "codigo_recurso",
        "arquivo_saida",
        "qtd_linhas",
        "qtd_colunas",
        "colunas_json",
        "sha256",
        "status",
    ]

    historico_final.sort(
        key=lambda row: (
            row["codigo_recurso"],
            row[
                "id_identidade_observacao"
            ],
            inteiro(
                row["ano_anuario"]
            ),
        )
    )

    selecionados.sort(
        key=lambda row: (
            row["codigo_recurso"],
            inteiro(
                row["ano_observacao"]
            ),
            row[
                "id_identidade_observacao"
            ],
        )
    )

    escrever_csv_atomico(
        ARQ_HISTORICO_FINAL,
        historico_final,
        campos_historico,
        ";",
    )

    escrever_csv_atomico(
        ARQ_CURADORIA_MASTER,
        selecionados,
        campos_master,
        ";",
    )

    escrever_csv_atomico(
        ARQ_MANIFEST,
        manifest,
        campos_manifest,
        ";",
    )

    resumo_saida = []

    for codigo in sorted(
        resumo_por_serie
    ):
        contagem = resumo_por_serie[
            codigo
        ]

        resumo_saida.append({
            "codigo_recurso": codigo,
            "qtd_identidades_curadas": str(
                contagem["identidades"]
            ),
            "qtd_pais_ano": str(
                contagem["pais_ano"]
            ),
            "qtd_agregado_regional_ano": str(
                contagem[
                    "agregado_regional_ano"
                ]
            ),
            "qtd_tipo_petroleo_ano": str(
                contagem[
                    "tipo_petroleo_ano"
                ]
            ),
            "qtd_agregado_contextual": str(
                contagem[
                    "agregado_contextual"
                ]
            ),
            "qtd_observacao_unica": str(
                contagem[
                    "observacao_unica"
                ]
            ),
            "qtd_repetida_sem_revisao": str(
                contagem[
                    "repetida_sem_revisao"
                ]
            ),
            "qtd_equivalente_precisao": str(
                contagem[
                    "equivalente_precisao_computacional"
                ]
            ),
            "qtd_equivalente_arredondamento": str(
                contagem[
                    "equivalente_arredondamento"
                ]
            ),
            "qtd_revisao_muito_pequena": str(
                contagem[
                    "revisao_muito_pequena"
                ]
            ),
            "qtd_revisao_pequena": str(
                contagem[
                    "revisao_pequena"
                ]
            ),
            "qtd_revisao_moderada": str(
                contagem[
                    "revisao_moderada"
                ]
            ),
            "qtd_revisao_material": str(
                contagem[
                    "revisao_material"
                ]
            ),
            "qtd_presente_2024_e_2025": str(
                contagem[
                    "presente_2024_e_2025"
                ]
            ),
            "qtd_entrada_cobertura_2025": str(
                contagem[
                    "entrada_cobertura_edicao_2025"
                ]
            ),
            "qtd_saida_cobertura_2025": str(
                contagem[
                    "saida_cobertura_edicao_2025"
                ]
            ),
            "qtd_entrada_janela_2025": str(
                contagem[
                    "entrada_janela_temporal_2025"
                ]
            ),
            "qtd_saida_janela_2025": str(
                contagem[
                    "saida_janela_temporal_2025"
                ]
            ),
        })

    campos_resumo = [
        "codigo_recurso",
        "qtd_identidades_curadas",
        "qtd_pais_ano",
        "qtd_agregado_regional_ano",
        "qtd_tipo_petroleo_ano",
        "qtd_agregado_contextual",
        "qtd_observacao_unica",
        "qtd_repetida_sem_revisao",
        "qtd_equivalente_precisao",
        "qtd_equivalente_arredondamento",
        "qtd_revisao_muito_pequena",
        "qtd_revisao_pequena",
        "qtd_revisao_moderada",
        "qtd_revisao_material",
        "qtd_presente_2024_e_2025",
        "qtd_entrada_cobertura_2025",
        "qtd_saida_cobertura_2025",
        "qtd_entrada_janela_2025",
        "qtd_saida_janela_2025",
    ]

    escrever_csv_atomico(
        ARQ_RESUMO,
        resumo_saida,
        campos_resumo,
        ";",
    )

    total_identidades = len(
        selecionados
    )

    total_selecionados_historico = sum(
        1
        for row in historico_final
        if row[
            "fl_selecionado_curadoria"
        ]
        == "1"
    )

    total_linhas_manifest = sum(
        inteiro(
            row.get("qtd_linhas")
        )
        for row in manifest
    )

    cobertura = Counter(
        row[
            "status_cobertura_edicao_2025"
        ]
        for row in selecionados
    )

    revisoes = Counter(
        row[
            "classificacao_revisao_historica"
        ]
        for row in selecionados
    )

    criterios = {
        "38299_linhas_historicas": (
            len(historico_final)
            == 38299
        ),
        "oito_series_curadas": (
            len(manifest) == 8
        ),
        "uma_linha_por_identidade": (
            total_identidades
            == total_selecionados_historico
        ),
        "manifest_reconciliado": (
            total_linhas_manifest
            == total_identidades
        ),
        "zero_colisoes": (
            len(colisoes) == 0
        ),
        "nove_entradas_cobertura_2025": (
            cobertura[
                "entrada_cobertura_edicao_2025"
            ]
            == 9
        ),
        "dezoito_saidas_cobertura_2025": (
            cobertura[
                "saida_cobertura_edicao_2025"
            ]
            == 18
        ),
        "nenhum_erro": (
            len(erros) == 0
        ),
    }

    status = (
        "APROVADO_CURADORIA_FINAL_SECAO_01"
        if all(
            criterios.values()
        )
        else "REVISAR_CURADORIA_FINAL"
    )

    linhas = []
    linhas.append(
        "# Curadoria Final — Seção 1"
    )
    linhas.append("")
    linhas.append(
        f"Data da execução UTC: {agora_utc()}"
    )
    linhas.append("")
    linhas.append(
        f"Status: **{status}**"
    )
    linhas.append("")
    linhas.append("## Totais")
    linhas.append("")
    linhas.append(
        f"- Linhas históricas preservadas: "
        f"{len(historico_final)}"
    )
    linhas.append(
        f"- Identidades curadas: "
        f"{total_identidades}"
    )
    linhas.append(
        f"- Arquivos curados: "
        f"{len(manifest)}"
    )
    linhas.append(
        f"- Colisões: {len(colisoes)}"
    )
    linhas.append(
        f"- Erros: {len(erros)}"
    )
    linhas.append("")
    linhas.append(
        "## Cobertura em relação à edição 2025"
    )
    linhas.append("")

    for nome, quantidade in sorted(
        cobertura.items()
    ):
        linhas.append(
            f"- {nome}: {quantidade}"
        )

    linhas.append("")
    linhas.append(
        "## Classificação das revisões"
    )
    linhas.append("")

    for nome, quantidade in sorted(
        revisoes.items()
    ):
        linhas.append(
            f"- {nome}: {quantidade}"
        )

    linhas.append("")
    linhas.append("## Arquivos curados")
    linhas.append("")

    for row in manifest:
        linhas.append(
            f"- {row['codigo_recurso']} | "
            f"linhas: {row['qtd_linhas']} | "
            f"`{row['arquivo_saida']}`"
        )

    linhas.append("")
    linhas.append("## Regras")
    linhas.append("")
    linhas.append(
        "Foi selecionada a edição oficial mais recente "
        "disponível para cada identidade estatística."
    )
    linhas.append(
        "Edições anteriores permanecem preservadas no "
        "catálogo histórico."
    )
    linhas.append(
        "Bloco e região são atributos da edição para "
        "observações de países."
    )
    linhas.append(
        "Agregados regionais foram representados como "
        "região, com o campo país vazio."
    )
    linhas.append(
        "Ausências na edição 2025 foram separadas entre "
        "movimento da janela e mudança de cobertura."
    )
    linhas.append(
        "Nenhum arquivo bruto ou piloto foi alterado."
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

    if erros:
        linhas.append("")
        linhas.append("## Erros")
        linhas.append("")

        for erro in erros:
            linhas.append(
                f"- {erro}"
            )

    linhas.append("")

    ARQ_QA.write_text(
        "\n".join(linhas),
        encoding="utf-8",
    )

    with ARQ_LOG.open(
        "a",
        encoding="utf-8",
    ) as arquivo:
        arquivo.write(
            f"{agora_utc()} | "
            f"historico={len(historico_final)} | "
            f"identidades={total_identidades} | "
            f"arquivos={len(manifest)} | "
            f"entrada_cobertura_2025="
            f"{cobertura['entrada_cobertura_edicao_2025']} | "
            f"saida_cobertura_2025="
            f"{cobertura['saida_cobertura_edicao_2025']} | "
            f"colisoes={len(colisoes)} | "
            f"erros={len(erros)} | "
            f"status={status}\n"
        )

    print()
    print(
        "[OK] Curadoria final materializada."
    )
    print(
        f"[OK] Linhas historicas: "
        f"{len(historico_final)}"
    )
    print(
        f"[OK] Identidades curadas: "
        f"{total_identidades}"
    )
    print(
        f"[OK] Arquivos curados: "
        f"{len(manifest)}"
    )
    print(
        f"[OK] Entradas de cobertura em 2025: "
        f"{cobertura['entrada_cobertura_edicao_2025']}"
    )
    print(
        f"[OK] Saidas de cobertura em 2025: "
        f"{cobertura['saida_cobertura_edicao_2025']}"
    )
    print(
        f"[OK] Colisoes: {len(colisoes)}"
    )
    print(
        f"[OK] Erros: {len(erros)}"
    )
    print(f"[OK] Status: {status}")
    print(f"[OK] Diretorio: {CURADO_DIR}")
    print(
        f"[OK] Historico final: "
        f"{ARQ_HISTORICO_FINAL}"
    )
    print(
        f"[OK] Curadoria master: "
        f"{ARQ_CURADORIA_MASTER}"
    )
    print(
        f"[OK] Manifest: {ARQ_MANIFEST}"
    )
    print(
        f"[OK] Resumo: {ARQ_RESUMO}"
    )
    print(f"[OK] QA: {ARQ_QA}")
    print(f"[OK] Log: {ARQ_LOG}")


if __name__ == "__main__":
    main()
