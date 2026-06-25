from __future__ import annotations

import csv
import hashlib
import json
import os
import re
import unicodedata
from collections import Counter, defaultdict
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any


BASE = Path(os.environ["ANP_BASE_DIR"]).expanduser().resolve()

VERSAO = "piloto_secao_02_v0.1.0"

DATASET_DIR = (
    BASE
    / "30_datasets_tratados"
    / "anp_anuario_estatistico"
)

CATALOGO_DIR = DATASET_DIR / "catalogo"

DOCS_DIR = (
    DATASET_DIR
    / "docs"
    / "decisoes"
    / "secao_02"
)

MATERIALIZADO_DIR = (
    DATASET_DIR
    / "materializados"
    / "pilotos"
    / "secao_02"
    / VERSAO
)

APP_DIR = (
    BASE
    / "10_apps_publicaveis"
    / "app_anp_anuario_pipeline"
)

OUTPUT_DIR = (
    APP_DIR
    / "outputs"
    / "diagnosticos"
)

LOG_DIR = APP_DIR / "logs"

ARQ_RESUMO_ESPECIFICACOES = (
    CATALOGO_DIR
    / "anp_anuario_resumo_aprovacao_especificacoes_pilotos_secao_02.csv"
)

ARQ_ESPECIFICACOES = (
    CATALOGO_DIR
    / "anp_anuario_especificacoes_finais_pilotos_secao_02.csv"
)

ARQ_DOSSIE_COLUNAS = (
    CATALOGO_DIR
    / "anp_anuario_dossie_colunas_pilotos_secao_02.csv"
)

ARQ_INVENTARIO = (
    CATALOGO_DIR
    / "anp_anuario_inventario_fisico_edicoes_secao_02.csv"
)

ARQ_OBSERVACOES_HISTORICO = (
    MATERIALIZADO_DIR
    / "observacoes_versionadas_piloto.csv"
)

ARQ_OBSERVACOES_CORRENTE = (
    MATERIALIZADO_DIR
    / "observacoes_correntes_piloto.csv"
)

ARQ_SNAPSHOTS_HISTORICO = (
    MATERIALIZADO_DIR
    / "snapshots_versionados_piloto.csv"
)

ARQ_SNAPSHOTS_CORRENTE = (
    MATERIALIZADO_DIR
    / "snapshots_correntes_piloto.csv"
)

ARQ_CADASTROS_HISTORICO = (
    MATERIALIZADO_DIR
    / "cadastros_versionados_piloto.csv"
)

ARQ_CADASTROS_CORRENTE = (
    MATERIALIZADO_DIR
    / "cadastros_correntes_piloto.csv"
)

ARQ_MANIFESTO_CSV = (
    MATERIALIZADO_DIR
    / "manifesto_materializacao_piloto.csv"
)

ARQ_MANIFESTO_JSON = (
    MATERIALIZADO_DIR
    / "manifesto_materializacao_piloto.json"
)

ARQ_HASHES = (
    MATERIALIZADO_DIR
    / "SHA256SUMS.txt"
)

ARQ_RESUMO = (
    CATALOGO_DIR
    / "anp_anuario_resumo_materializacao_controlada_pilotos_secao_02.csv"
)

ARQ_QA = (
    CATALOGO_DIR
    / "anp_anuario_qa_materializacao_controlada_pilotos_secao_02.md"
)

ARQ_DECISAO = (
    DOCS_DIR
    / "materializacao_controlada_pilotos_secao_02.md"
)

ARQ_RELATORIO = (
    OUTPUT_DIR
    / "02h_f_f_materializacao_controlada_pilotos_secao_02.txt"
)

ARQ_LOG = (
    LOG_DIR
    / "bloco_02h_f_f_materializacao_controlada_pilotos_secao_02.log"
)

STATUS_ESPECIFICACOES_ESPERADO = (
    "APROVADO_ESPECIFICACOES_DOS_PILOTOS_"
    "PARA_MATERIALIZACAO_CONTROLADA_SECAO_02"
)

VERSAO_TRANSFORMACAO = (
    "secao_02_pilotos_transformacao_v0.1.0"
)

SERIE_086 = "serie_semantica_secao_02_086"
SERIE_099 = "serie_semantica_secao_02_099"
SERIE_090 = "serie_semantica_secao_02_090"
SERIE_002 = "serie_semantica_secao_02_002"

SERIES_PILOTO = {
    SERIE_086,
    SERIE_099,
    SERIE_090,
    SERIE_002,
}

ALIASES_EMPRESA = {
    "concessionario",
    "concessionarios",
    "contratados",
}

ALIASES_BACIA = {
    "bacia_sedimentar",
    "bacias_sedimentares",
    "baciasedimentar",
}

ALIASES_LOCALIZACAO = {
    "terra_mar",
    "localizaca",
    "localizacao",
}

ALIASES_UNIDADE = {
    "unidade_medida",
}

CONTAGENS_ESPERADAS = {
    SERIE_086: 1580,
    SERIE_099: 400,
    SERIE_090: 210,
    SERIE_002: 658,
}

csv.field_size_limit(
    100 * 1024 * 1024
)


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

    return re.sub(
        r"\s+",
        " ",
        str(valor).replace(
            "\xa0",
            " ",
        ),
    ).strip()


def inteiro(
    valor: str | None,
) -> int:
    try:
        return int(
            limpar(valor)
        )

    except Exception:
        return 0


def sem_acentos(
    valor: str,
) -> str:
    normalizado = unicodedata.normalize(
        "NFKD",
        valor,
    )

    return "".join(
        caractere
        for caractere in normalizado
        if not unicodedata.combining(
            caractere
        )
    )


def normalizar_texto(
    valor: str | None,
) -> str:
    texto = sem_acentos(
        limpar(valor)
    ).casefold()

    texto = re.sub(
        r"[^a-z0-9]+",
        " ",
        texto,
    )

    return re.sub(
        r"\s+",
        " ",
        texto,
    ).strip()


def decimal_ou_none(
    valor: str | None,
) -> Decimal | None:
    texto = limpar(valor)

    if not texto:
        return None

    if re.search(
        r"[A-Za-zÀ-ÿ]",
        texto,
    ):
        return None

    texto = (
        texto.replace("%", "")
        .replace("R$", "")
        .replace("US$", "")
        .replace("USD", "")
        .replace(" ", "")
    )

    if "," in texto and "." in texto:
        texto = (
            texto.replace(".", "")
            .replace(",", ".")
        )

    elif "," in texto:
        texto = texto.replace(
            ",",
            ".",
        )

    try:
        return Decimal(texto)

    except InvalidOperation:
        return None


def numero_normalizado(
    valor: str | None,
) -> str:
    numero = decimal_ou_none(valor)

    if numero is None:
        return ""

    return format(
        numero.normalize(),
        "f",
    )


def normalizar_valor_chave(
    valor: str | None,
) -> str:
    numero = decimal_ou_none(valor)

    if numero is not None:
        return format(
            numero.normalize(),
            "f",
        )

    return normalizar_texto(valor)


def normalizar_empresa_chave(
    valor: str | None,
) -> str:
    texto = limpar(valor)

    texto = re.sub(
        r"(?:\s*[¹1])+$",
        "",
        texto,
    ).strip()

    return normalizar_texto(texto)


def unidade_canonica(
    valor: str | None,
) -> str:
    texto = normalizar_texto(valor)

    mapa = {
        "m3": "m3",
        "m 3": "m3",
        "metro cubico": "m3",
        "metros cubicos": "m3",
        "t": "t",
        "tonelada": "t",
        "toneladas": "t",
        "percentual": "percentual",
    }

    return mapa.get(
        texto,
        texto,
    )


def hash_texto(
    valor: str,
) -> str:
    return hashlib.sha256(
        valor.encode("utf-8")
    ).hexdigest()


def hash_arquivo(
    caminho: Path,
) -> str:
    digest = hashlib.sha256()

    with caminho.open("rb") as arquivo:
        for bloco in iter(
            lambda: arquivo.read(
                1024 * 1024
            ),
            b"",
        ):
            digest.update(bloco)

    return digest.hexdigest()


def delimitador_real(
    valor: str | None,
) -> str:
    texto = limpar(valor)

    if texto == r"\t":
        return "\t"

    return texto or ";"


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
        writer.writerows(registros)

    temporario.replace(caminho)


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

    temporario.replace(caminho)


def ler_fonte(
    row_inventario: dict[str, str],
) -> tuple[
    Path,
    list[str],
    list[list[str]],
]:
    caminho = (
        DATASET_DIR
        / limpar(
            row_inventario.get(
                "arquivo_relativo"
            )
        )
    )

    encoding = (
        limpar(
            row_inventario.get(
                "encoding"
            )
        )
        or "utf-8-sig"
    )

    delimitador = delimitador_real(
        row_inventario.get(
            "delimitador"
        )
    )

    with caminho.open(
        "r",
        encoding=encoding,
        newline="",
    ) as arquivo:
        reader = csv.reader(
            arquivo,
            delimiter=delimitador,
        )

        header: list[str] = []
        rows: list[list[str]] = []

        for row in reader:
            if not any(
                limpar(valor)
                for valor in row
            ):
                continue

            if not header:
                header = [
                    limpar(valor)
                    for valor in row
                ]

                continue

            rows.append([
                str(valor)
                for valor in row
            ])

    return caminho, header, rows


def valor_indice(
    row: list[str],
    indice: int | None,
) -> str:
    if (
        indice is None
        or indice < 0
        or indice >= len(row)
    ):
        return ""

    return limpar(row[indice])


def posicao_canonica(
    metadados: list[dict[str, str]],
    nome: str,
) -> int | None:
    encontrados = [
        inteiro(
            row.get(
                "posicao_coluna"
            )
        )
        - 1
        for row in metadados
        if limpar(
            row.get(
                "nome_canonico_candidato"
            )
        )
        == nome
    ]

    if len(encontrados) != 1:
        return None

    return encontrados[0]


def posicao_alias(
    metadados: list[dict[str, str]],
    aliases: set[str],
) -> tuple[int | None, str]:
    encontrados = [
        (
            inteiro(
                row.get(
                    "posicao_coluna"
                )
            )
            - 1,
            limpar(
                row.get(
                    "nome_coluna_normalizado"
                )
            ),
        )
        for row in metadados
        if limpar(
            row.get(
                "nome_coluna_normalizado"
            )
        )
        in aliases
    ]

    if len(encontrados) != 1:
        return None, ""

    return encontrados[0]


def metadado_posicao(
    metadados: list[dict[str, str]],
    posicao: int,
) -> dict[str, str]:
    for row in metadados:
        if (
            inteiro(
                row.get(
                    "posicao_coluna"
                )
            )
            - 1
            == posicao
        ):
            return row

    return {}


def unidade_coluna(
    metadados: list[dict[str, str]],
    posicao: int,
) -> str:
    row = metadado_posicao(
        metadados,
        posicao,
    )

    unidade = limpar(
        row.get(
            "unidade_candidata"
        )
    )

    if unidade in {
        "",
        "unidade_nao_identificada",
    }:
        return ""

    return unidade


def marcar_correntes(
    registros: list[dict[str, str]],
) -> list[dict[str, str]]:
    maior_ano = {}

    for row in registros:
        chave = (
            row["id_serie_semantica"],
            row["chave_negocio_hash"],
        )

        ano = inteiro(
            row["ano_edicao"]
        )

        maior_ano[chave] = max(
            maior_ano.get(
                chave,
                ano,
            ),
            ano,
        )

    correntes = []

    for row in registros:
        chave = (
            row["id_serie_semantica"],
            row["chave_negocio_hash"],
        )

        fl_corrente = (
            inteiro(
                row["ano_edicao"]
            )
            == maior_ano[chave]
        )

        row[
            "fl_versao_corrente"
        ] = (
            "1"
            if fl_corrente
            else "0"
        )

        if fl_corrente:
            correntes.append(
                dict(row)
            )

    return correntes


def quantidade_duplicada(
    valores: list[str],
) -> int:
    contador = Counter(valores)

    return sum(
        quantidade - 1
        for quantidade in contador.values()
        if quantidade > 1
    )


def main() -> None:
    MATERIALIZADO_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    CATALOGO_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    DOCS_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    LOG_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    entradas_catalogo = [
        ARQ_RESUMO_ESPECIFICACOES,
        ARQ_ESPECIFICACOES,
        ARQ_DOSSIE_COLUNAS,
        ARQ_INVENTARIO,
    ]

    ausentes = [
        caminho
        for caminho in entradas_catalogo
        if not caminho.exists()
    ]

    if ausentes:
        for caminho in ausentes:
            print(
                f"[ERRO] Entrada ausente: "
                f"{caminho}"
            )

        return

    resumo_especificacoes = (
        ler_csv_catalogo(
            ARQ_RESUMO_ESPECIFICACOES
        )
    )

    especificacoes = ler_csv_catalogo(
        ARQ_ESPECIFICACOES
    )

    dossie_colunas = ler_csv_catalogo(
        ARQ_DOSSIE_COLUNAS
    )

    inventario = ler_csv_catalogo(
        ARQ_INVENTARIO
    )

    erros: list[str] = []

    status_especificacoes = (
        limpar(
            resumo_especificacoes[0].get(
                "status"
            )
        )
        if resumo_especificacoes
        else ""
    )

    if (
        status_especificacoes
        != STATUS_ESPECIFICACOES_ESPERADO
    ):
        erros.append(
            "especificacoes_nao_aprovadas:"
            + status_especificacoes
        )

    especificacoes_aprovadas = [
        row
        for row in especificacoes
        if limpar(
            row.get(
                "status_especificacao"
            )
        )
        == "aprovada_para_materializacao_piloto"
    ]

    if len(especificacoes_aprovadas) != 4:
        erros.append(
            "quantidade_especificacoes_aprovadas:"
            + str(
                len(especificacoes_aprovadas)
            )
        )

    colunas_por_edicao: dict[
        tuple[str, str, str],
        list[dict[str, str]],
    ] = defaultdict(list)

    for row in dossie_colunas:
        chave = (
            limpar(
                row.get(
                    "id_serie_semantica"
                )
            ),
            limpar(
                row.get(
                    "codigo_recurso_refinado"
                )
            ),
            limpar(
                row.get(
                    "ano_edicao"
                )
            ),
        )

        colunas_por_edicao[
            chave
        ].append(row)

    for rows in colunas_por_edicao.values():
        rows.sort(
            key=lambda row: inteiro(
                row.get(
                    "posicao_coluna"
                )
            )
        )

    edicoes = sorted(
        [
            row
            for row in inventario
            if limpar(
                row.get(
                    "id_serie_semantica"
                )
            )
            in SERIES_PILOTO
        ],
        key=lambda row: (
            limpar(
                row.get(
                    "id_serie_semantica"
                )
            ),
            inteiro(
                row.get(
                    "ano_anuario"
                )
            ),
        ),
    )

    if len(edicoes) != 20:
        erros.append(
            "quantidade_edicoes_piloto:"
            + str(len(edicoes))
        )

    hashes_entrada_antes = {}
    entradas_manifesto = []

    for edicao in edicoes:
        caminho = (
            DATASET_DIR
            / limpar(
                edicao.get(
                    "arquivo_relativo"
                )
            )
        )

        if not caminho.exists():
            erros.append(
                "arquivo_origem_ausente:"
                + str(caminho)
            )

            continue

        sha = hash_arquivo(caminho)

        hashes_entrada_antes[
            str(caminho)
        ] = sha

        entradas_manifesto.append({
            "tipo_artefato": "entrada",
            "id_serie_semantica": limpar(
                edicao.get(
                    "id_serie_semantica"
                )
            ),
            "codigo_recurso_refinado": limpar(
                edicao.get(
                    "codigo_recurso_refinado"
                )
            ),
            "ano_edicao": limpar(
                edicao.get(
                    "ano_anuario"
                )
            ),
            "arquivo": limpar(
                edicao.get(
                    "arquivo_relativo"
                )
            ),
            "qtd_registros": limpar(
                edicao.get(
                    "qtd_linhas_dados"
                )
            ),
            "sha256": sha,
        })

    observacoes = []
    snapshots = []
    cadastros = []

    marcadores_empresa_removidos = 0

    for numero_edicao, edicao in enumerate(
        edicoes,
        start=1,
    ):
        serie = limpar(
            edicao.get(
                "id_serie_semantica"
            )
        )

        codigo = limpar(
            edicao.get(
                "codigo_recurso_refinado"
            )
        )

        ano_edicao = limpar(
            edicao.get(
                "ano_anuario"
            )
        )

        id_episodio = limpar(
            edicao.get(
                "id_episodio_final"
            )
        )

        arquivo_relativo = limpar(
            edicao.get(
                "arquivo_relativo"
            )
        )

        chave_edicao = (
            serie,
            codigo,
            ano_edicao,
        )

        metadados = (
            colunas_por_edicao.get(
                chave_edicao,
                [],
            )
        )

        if not metadados:
            erros.append(
                "metadados_colunas_ausentes:"
                f"{serie}:{codigo}:{ano_edicao}"
            )

            continue

        try:
            (
                caminho,
                header,
                rows,
            ) = ler_fonte(edicao)

        except Exception as exc:
            erros.append(
                "erro_leitura_origem:"
                f"{serie}:{codigo}:{ano_edicao}:"
                f"{type(exc).__name__}:{exc}"
            )

            continue

        if serie == SERIE_086:
            pos_campo = posicao_canonica(
                metadados,
                "campo",
            )

            pos_ano = posicao_canonica(
                metadados,
                "ano_observacao",
            )

            pos_medida = posicao_canonica(
                metadados,
                "obrigacao_investimentos_pdi",
            )

            if None in {
                pos_campo,
                pos_ano,
                pos_medida,
            }:
                erros.append(
                    "mapeamento_086_incompleto:"
                    f"{codigo}:{ano_edicao}"
                )

                continue

            unidade_candidata = unidade_coluna(
                metadados,
                pos_medida,
            )

            for linha_origem, row in enumerate(
                rows,
                start=2,
            ):
                valor_original = valor_indice(
                    row,
                    pos_medida,
                )

                if not valor_original:
                    continue

                campo_original = valor_indice(
                    row,
                    pos_campo,
                )

                ano_observacao = valor_indice(
                    row,
                    pos_ano,
                )

                campo_normalizado = (
                    normalizar_texto(
                        campo_original
                    )
                )

                chave_texto = "||".join([
                    campo_normalizado,
                    normalizar_valor_chave(
                        ano_observacao
                    ),
                    "obrigacao_investimentos_pdi",
                ])

                chave_negocio_hash = (
                    hash_texto(chave_texto)
                )

                linha_bruta_json = json.dumps(
                    row,
                    ensure_ascii=False,
                    separators=(",", ":"),
                )

                hash_linha = hash_texto(
                    linha_bruta_json
                )

                chave_versao_hash = hash_texto(
                    "||".join([
                        chave_negocio_hash,
                        ano_edicao,
                        id_episodio,
                        hash_linha,
                    ])
                )

                observacoes.append({
                    "id_serie_semantica": serie,
                    "id_episodio_final": (
                        id_episodio
                    ),
                    "codigo_recurso_refinado": (
                        codigo
                    ),
                    "ano_edicao": ano_edicao,
                    "arquivo_relativo": (
                        arquivo_relativo
                    ),
                    "linha_origem": str(
                        linha_origem
                    ),
                    "hash_linha_origem": (
                        hash_linha
                    ),
                    "versao_modelo_transformacao": (
                        VERSAO_TRANSFORMACAO
                    ),
                    "modelo_fisico": (
                        "observacao_longa_versionada"
                    ),
                    "chave_negocio_hash": (
                        chave_negocio_hash
                    ),
                    "chave_versao_hash": (
                        chave_versao_hash
                    ),
                    "fl_versao_corrente": "0",
                    "ano_observacao": (
                        ano_observacao
                    ),
                    "dimensao_1_nome": "campo",
                    "dimensao_1_valor_original": (
                        campo_original
                    ),
                    "dimensao_1_valor_normalizado": (
                        campo_normalizado
                    ),
                    "dimensao_2_nome": "",
                    "dimensao_2_valor_original": "",
                    "dimensao_2_valor_normalizado": "",
                    "medida_codigo": (
                        "obrigacao_investimentos_pdi"
                    ),
                    "valor_original": (
                        valor_original
                    ),
                    "valor_numerico": (
                        numero_normalizado(
                            valor_original
                        )
                    ),
                    "unidade_medida_original": "",
                    "unidade_medida_canonica": (
                        unidade_candidata
                    ),
                    "fl_unidade_identificada": (
                        "1"
                        if unidade_candidata
                        else "0"
                    ),
                    "header_medida_original": (
                        header[pos_medida]
                    ),
                    "header_unidade_original": "",
                })

        elif serie == SERIE_099:
            pos_produto = posicao_canonica(
                metadados,
                "produto_obtido",
            )

            pos_tipo = posicao_canonica(
                metadados,
                "tipo_produto_obtido",
            )

            pos_ano = posicao_canonica(
                metadados,
                "ano_observacao",
            )

            pos_quantidade = posicao_canonica(
                metadados,
                "quantidade_obtida",
            )

            pos_xisto = posicao_canonica(
                metadados,
                "xisto_bruto_processado",
            )

            (
                pos_unidade,
                _,
            ) = posicao_alias(
                metadados,
                ALIASES_UNIDADE,
            )

            if None in {
                pos_produto,
                pos_tipo,
                pos_ano,
                pos_quantidade,
                pos_xisto,
                pos_unidade,
            }:
                erros.append(
                    "mapeamento_099_incompleto:"
                    f"{codigo}:{ano_edicao}"
                )

                continue

            for linha_origem, row in enumerate(
                rows,
                start=2,
            ):
                produto_original = valor_indice(
                    row,
                    pos_produto,
                )

                tipo_original = valor_indice(
                    row,
                    pos_tipo,
                )

                ano_observacao = valor_indice(
                    row,
                    pos_ano,
                )

                unidade_original = valor_indice(
                    row,
                    pos_unidade,
                )

                unidade_normalizada = (
                    unidade_canonica(
                        unidade_original
                    )
                )

                for (
                    medida_codigo,
                    pos_medida,
                ) in [
                    (
                        "quantidade_obtida",
                        pos_quantidade,
                    ),
                    (
                        "xisto_bruto_processado",
                        pos_xisto,
                    ),
                ]:
                    valor_original = valor_indice(
                        row,
                        pos_medida,
                    )

                    if not valor_original:
                        continue

                    produto_normalizado = (
                        normalizar_texto(
                            produto_original
                        )
                    )

                    tipo_normalizado = (
                        normalizar_texto(
                            tipo_original
                        )
                    )

                    chave_texto = "||".join([
                        produto_normalizado,
                        tipo_normalizado,
                        normalizar_valor_chave(
                            ano_observacao
                        ),
                        medida_codigo,
                    ])

                    chave_negocio_hash = (
                        hash_texto(
                            chave_texto
                        )
                    )

                    linha_bruta_json = (
                        json.dumps(
                            row,
                            ensure_ascii=False,
                            separators=(",", ":"),
                        )
                    )

                    hash_linha = hash_texto(
                        linha_bruta_json
                    )

                    chave_versao_hash = (
                        hash_texto(
                            "||".join([
                                chave_negocio_hash,
                                ano_edicao,
                                id_episodio,
                                hash_linha,
                            ])
                        )
                    )

                    observacoes.append({
                        "id_serie_semantica": (
                            serie
                        ),
                        "id_episodio_final": (
                            id_episodio
                        ),
                        "codigo_recurso_refinado": (
                            codigo
                        ),
                        "ano_edicao": (
                            ano_edicao
                        ),
                        "arquivo_relativo": (
                            arquivo_relativo
                        ),
                        "linha_origem": str(
                            linha_origem
                        ),
                        "hash_linha_origem": (
                            hash_linha
                        ),
                        "versao_modelo_transformacao": (
                            VERSAO_TRANSFORMACAO
                        ),
                        "modelo_fisico": (
                            "observacao_longa_versionada"
                        ),
                        "chave_negocio_hash": (
                            chave_negocio_hash
                        ),
                        "chave_versao_hash": (
                            chave_versao_hash
                        ),
                        "fl_versao_corrente": "0",
                        "ano_observacao": (
                            ano_observacao
                        ),
                        "dimensao_1_nome": (
                            "produto_obtido"
                        ),
                        "dimensao_1_valor_original": (
                            produto_original
                        ),
                        "dimensao_1_valor_normalizado": (
                            produto_normalizado
                        ),
                        "dimensao_2_nome": (
                            "tipo_produto_obtido"
                        ),
                        "dimensao_2_valor_original": (
                            tipo_original
                        ),
                        "dimensao_2_valor_normalizado": (
                            tipo_normalizado
                        ),
                        "medida_codigo": (
                            medida_codigo
                        ),
                        "valor_original": (
                            valor_original
                        ),
                        "valor_numerico": (
                            numero_normalizado(
                                valor_original
                            )
                        ),
                        "unidade_medida_original": (
                            unidade_original
                        ),
                        "unidade_medida_canonica": (
                            unidade_normalizada
                        ),
                        "fl_unidade_identificada": (
                            "1"
                            if unidade_normalizada
                            else "0"
                        ),
                        "header_medida_original": (
                            header[pos_medida]
                        ),
                        "header_unidade_original": (
                            header[pos_unidade]
                        ),
                    })

        elif serie == SERIE_090:
            pos_origem = posicao_canonica(
                metadados,
                "origem",
            )

            pos_refinaria = posicao_canonica(
                metadados,
                "refinaria_uf",
            )

            pos_medida = posicao_canonica(
                metadados,
                "volume_carga_processada",
            )

            if None in {
                pos_origem,
                pos_refinaria,
                pos_medida,
            }:
                erros.append(
                    "mapeamento_090_incompleto:"
                    f"{codigo}:{ano_edicao}"
                )

                continue

            unidade_candidata = unidade_coluna(
                metadados,
                pos_medida,
            )

            for linha_origem, row in enumerate(
                rows,
                start=2,
            ):
                valor_original = valor_indice(
                    row,
                    pos_medida,
                )

                if not valor_original:
                    continue

                origem_original = valor_indice(
                    row,
                    pos_origem,
                )

                refinaria_original = valor_indice(
                    row,
                    pos_refinaria,
                )

                origem_normalizada = (
                    normalizar_texto(
                        origem_original
                    )
                )

                refinaria_normalizada = (
                    normalizar_texto(
                        refinaria_original
                    )
                )

                chave_texto = "||".join([
                    origem_normalizada,
                    refinaria_normalizada,
                    "volume_carga_processada",
                ])

                chave_negocio_hash = (
                    hash_texto(chave_texto)
                )

                linha_bruta_json = json.dumps(
                    row,
                    ensure_ascii=False,
                    separators=(",", ":"),
                )

                hash_linha = hash_texto(
                    linha_bruta_json
                )

                chave_versao_hash = hash_texto(
                    "||".join([
                        chave_negocio_hash,
                        ano_edicao,
                        id_episodio,
                        hash_linha,
                    ])
                )

                snapshots.append({
                    "id_serie_semantica": serie,
                    "id_episodio_final": (
                        id_episodio
                    ),
                    "codigo_recurso_refinado": (
                        codigo
                    ),
                    "ano_edicao": ano_edicao,
                    "arquivo_relativo": (
                        arquivo_relativo
                    ),
                    "linha_origem": str(
                        linha_origem
                    ),
                    "hash_linha_origem": (
                        hash_linha
                    ),
                    "versao_modelo_transformacao": (
                        VERSAO_TRANSFORMACAO
                    ),
                    "modelo_fisico": (
                        "snapshot_tabular_versionado"
                    ),
                    "chave_negocio_hash": (
                        chave_negocio_hash
                    ),
                    "chave_versao_hash": (
                        chave_versao_hash
                    ),
                    "fl_versao_corrente": "0",
                    "origem_original": (
                        origem_original
                    ),
                    "origem_normalizada": (
                        origem_normalizada
                    ),
                    "refinaria_uf_original": (
                        refinaria_original
                    ),
                    "refinaria_uf_normalizada": (
                        refinaria_normalizada
                    ),
                    "medida_codigo": (
                        "volume_carga_processada"
                    ),
                    "valor_original": (
                        valor_original
                    ),
                    "valor_numerico": (
                        numero_normalizado(
                            valor_original
                        )
                    ),
                    "unidade_medida_original": "",
                    "unidade_medida_canonica": (
                        unidade_candidata
                    ),
                    "fl_unidade_identificada": (
                        "1"
                        if unidade_candidata
                        else "0"
                    ),
                    "header_medida_original": (
                        header[pos_medida]
                    ),
                })

        elif serie == SERIE_002:
            pos_campo = posicao_canonica(
                metadados,
                "campo",
            )

            pos_estado = posicao_canonica(
                metadados,
                "estado",
            )

            pos_percentual = (
                posicao_canonica(
                    metadados,
                    "percentual_participacao",
                )
            )

            (
                pos_empresa,
                alias_empresa,
            ) = posicao_alias(
                metadados,
                ALIASES_EMPRESA,
            )

            (
                pos_bacia,
                _,
            ) = posicao_alias(
                metadados,
                ALIASES_BACIA,
            )

            (
                pos_localizacao,
                _,
            ) = posicao_alias(
                metadados,
                ALIASES_LOCALIZACAO,
            )

            if None in {
                pos_campo,
                pos_estado,
                pos_percentual,
                pos_empresa,
                pos_bacia,
                pos_localizacao,
            }:
                erros.append(
                    "mapeamento_002_incompleto:"
                    f"{codigo}:{ano_edicao}"
                )

                continue

            papel_empresa_fonte = (
                header[pos_empresa]
            )

            for linha_origem, row in enumerate(
                rows,
                start=2,
            ):
                campo_original = valor_indice(
                    row,
                    pos_campo,
                )

                estado_original = valor_indice(
                    row,
                    pos_estado,
                )

                empresa_original = valor_indice(
                    row,
                    pos_empresa,
                )

                bacia_original = valor_indice(
                    row,
                    pos_bacia,
                )

                localizacao_original = (
                    valor_indice(
                        row,
                        pos_localizacao,
                    )
                )

                percentual_original = (
                    valor_indice(
                        row,
                        pos_percentual,
                    )
                )

                empresa_sem_marcador = re.sub(
                    r"(?:\s*[¹1])+$",
                    "",
                    empresa_original,
                ).strip()

                if (
                    limpar(empresa_original)
                    != limpar(
                        empresa_sem_marcador
                    )
                ):
                    marcadores_empresa_removidos += 1

                campo_normalizado = (
                    normalizar_texto(
                        campo_original
                    )
                )

                estado_normalizado = (
                    normalizar_texto(
                        estado_original
                    )
                )

                empresa_normalizada = (
                    normalizar_empresa_chave(
                        empresa_original
                    )
                )

                chave_texto = "||".join([
                    campo_normalizado,
                    estado_normalizado,
                    empresa_normalizada,
                ])

                chave_negocio_hash = (
                    hash_texto(chave_texto)
                )

                linha_bruta_json = json.dumps(
                    row,
                    ensure_ascii=False,
                    separators=(",", ":"),
                )

                hash_linha = hash_texto(
                    linha_bruta_json
                )

                chave_versao_hash = hash_texto(
                    "||".join([
                        chave_negocio_hash,
                        ano_edicao,
                        id_episodio,
                        hash_linha,
                    ])
                )

                cadastros.append({
                    "id_serie_semantica": serie,
                    "id_episodio_final": (
                        id_episodio
                    ),
                    "codigo_recurso_refinado": (
                        codigo
                    ),
                    "ano_edicao": ano_edicao,
                    "arquivo_relativo": (
                        arquivo_relativo
                    ),
                    "linha_origem": str(
                        linha_origem
                    ),
                    "hash_linha_origem": (
                        hash_linha
                    ),
                    "versao_modelo_transformacao": (
                        VERSAO_TRANSFORMACAO
                    ),
                    "modelo_fisico": (
                        "cadastro_versionado"
                    ),
                    "chave_negocio_hash": (
                        chave_negocio_hash
                    ),
                    "chave_versao_hash": (
                        chave_versao_hash
                    ),
                    "fl_versao_corrente": "0",
                    "campo_original": (
                        campo_original
                    ),
                    "campo_normalizado": (
                        campo_normalizado
                    ),
                    "estado_original": (
                        estado_original
                    ),
                    "estado_normalizado": (
                        estado_normalizado
                    ),
                    "empresa_participante_original": (
                        empresa_original
                    ),
                    "empresa_participante_normalizada": (
                        empresa_normalizada
                    ),
                    "papel_empresa_fonte": (
                        papel_empresa_fonte
                    ),
                    "alias_empresa_normalizado": (
                        alias_empresa
                    ),
                    "bacia_sedimentar_original": (
                        bacia_original
                    ),
                    "bacia_sedimentar_normalizada": (
                        normalizar_texto(
                            bacia_original
                        )
                    ),
                    "localizacao_terra_mar_original": (
                        localizacao_original
                    ),
                    "localizacao_terra_mar_normalizada": (
                        normalizar_texto(
                            localizacao_original
                        )
                    ),
                    "percentual_participacao_original": (
                        percentual_original
                    ),
                    "percentual_participacao_numerico": (
                        numero_normalizado(
                            percentual_original
                        )
                    ),
                    "unidade_medida": (
                        "percentual"
                    ),
                })

        print(
            f"[PROGRESSO] "
            f"{numero_edicao}/{len(edicoes)} | "
            f"{serie} | {codigo}/{ano_edicao} | "
            f"linhas={len(rows)}"
        )

    observacoes_correntes = marcar_correntes(
        observacoes
    )

    snapshots_correntes = marcar_correntes(
        snapshots
    )

    cadastros_correntes = marcar_correntes(
        cadastros
    )

    observacoes.sort(
        key=lambda row: (
            row["id_serie_semantica"],
            row["chave_negocio_hash"],
            inteiro(
                row["ano_edicao"]
            ),
            inteiro(
                row["linha_origem"]
            ),
            row["medida_codigo"],
        )
    )

    observacoes_correntes.sort(
        key=lambda row: (
            row["id_serie_semantica"],
            row["chave_negocio_hash"],
        )
    )

    snapshots.sort(
        key=lambda row: (
            row["chave_negocio_hash"],
            inteiro(
                row["ano_edicao"]
            ),
        )
    )

    snapshots_correntes.sort(
        key=lambda row: (
            row["chave_negocio_hash"],
        )
    )

    cadastros.sort(
        key=lambda row: (
            row["chave_negocio_hash"],
            inteiro(
                row["ano_edicao"]
            ),
        )
    )

    cadastros_correntes.sort(
        key=lambda row: (
            row["chave_negocio_hash"],
        )
    )

    campos_observacoes = [
        "id_serie_semantica",
        "id_episodio_final",
        "codigo_recurso_refinado",
        "ano_edicao",
        "arquivo_relativo",
        "linha_origem",
        "hash_linha_origem",
        "versao_modelo_transformacao",
        "modelo_fisico",
        "chave_negocio_hash",
        "chave_versao_hash",
        "fl_versao_corrente",
        "ano_observacao",
        "dimensao_1_nome",
        "dimensao_1_valor_original",
        "dimensao_1_valor_normalizado",
        "dimensao_2_nome",
        "dimensao_2_valor_original",
        "dimensao_2_valor_normalizado",
        "medida_codigo",
        "valor_original",
        "valor_numerico",
        "unidade_medida_original",
        "unidade_medida_canonica",
        "fl_unidade_identificada",
        "header_medida_original",
        "header_unidade_original",
    ]

    campos_snapshots = [
        "id_serie_semantica",
        "id_episodio_final",
        "codigo_recurso_refinado",
        "ano_edicao",
        "arquivo_relativo",
        "linha_origem",
        "hash_linha_origem",
        "versao_modelo_transformacao",
        "modelo_fisico",
        "chave_negocio_hash",
        "chave_versao_hash",
        "fl_versao_corrente",
        "origem_original",
        "origem_normalizada",
        "refinaria_uf_original",
        "refinaria_uf_normalizada",
        "medida_codigo",
        "valor_original",
        "valor_numerico",
        "unidade_medida_original",
        "unidade_medida_canonica",
        "fl_unidade_identificada",
        "header_medida_original",
    ]

    campos_cadastros = [
        "id_serie_semantica",
        "id_episodio_final",
        "codigo_recurso_refinado",
        "ano_edicao",
        "arquivo_relativo",
        "linha_origem",
        "hash_linha_origem",
        "versao_modelo_transformacao",
        "modelo_fisico",
        "chave_negocio_hash",
        "chave_versao_hash",
        "fl_versao_corrente",
        "campo_original",
        "campo_normalizado",
        "estado_original",
        "estado_normalizado",
        "empresa_participante_original",
        "empresa_participante_normalizada",
        "papel_empresa_fonte",
        "alias_empresa_normalizado",
        "bacia_sedimentar_original",
        "bacia_sedimentar_normalizada",
        "localizacao_terra_mar_original",
        "localizacao_terra_mar_normalizada",
        "percentual_participacao_original",
        "percentual_participacao_numerico",
        "unidade_medida",
    ]

    escrever_csv_atomico(
        ARQ_OBSERVACOES_HISTORICO,
        observacoes,
        campos_observacoes,
    )

    escrever_csv_atomico(
        ARQ_OBSERVACOES_CORRENTE,
        observacoes_correntes,
        campos_observacoes,
    )

    escrever_csv_atomico(
        ARQ_SNAPSHOTS_HISTORICO,
        snapshots,
        campos_snapshots,
    )

    escrever_csv_atomico(
        ARQ_SNAPSHOTS_CORRENTE,
        snapshots_correntes,
        campos_snapshots,
    )

    escrever_csv_atomico(
        ARQ_CADASTROS_HISTORICO,
        cadastros,
        campos_cadastros,
    )

    escrever_csv_atomico(
        ARQ_CADASTROS_CORRENTE,
        cadastros_correntes,
        campos_cadastros,
    )

    contagens_series = Counter(
        row["id_serie_semantica"]
        for row in (
            observacoes
            + snapshots
            + cadastros
        )
    )

    todos_historicos = (
        observacoes
        + snapshots
        + cadastros
    )

    todos_correntes = (
        observacoes_correntes
        + snapshots_correntes
        + cadastros_correntes
    )

    duplicidades_versao = (
        quantidade_duplicada([
            row["chave_versao_hash"]
            for row in todos_historicos
        ])
    )

    duplicidades_negocio_edicao = (
        quantidade_duplicada([
            "||".join([
                row[
                    "id_serie_semantica"
                ],
                row[
                    "chave_negocio_hash"
                ],
                row[
                    "ano_edicao"
                ],
            ])
            for row in todos_historicos
        ])
    )

    duplicidades_corrente = (
        quantidade_duplicada([
            "||".join([
                row[
                    "id_serie_semantica"
                ],
                row[
                    "chave_negocio_hash"
                ],
            ])
            for row in todos_correntes
        ])
    )

    unidades_099_vazias = sum(
        1
        for row in observacoes
        if (
            row[
                "id_serie_semantica"
            ]
            == SERIE_099
            and not row[
                "unidade_medida_canonica"
            ]
        )
    )

    hashes_entrada_depois = {
        caminho: hash_arquivo(
            Path(caminho)
        )
        for caminho
        in hashes_entrada_antes
    }

    entradas_inalteradas = (
        hashes_entrada_antes
        == hashes_entrada_depois
    )

    saidas_dados = [
        (
            ARQ_OBSERVACOES_HISTORICO,
            len(observacoes),
        ),
        (
            ARQ_OBSERVACOES_CORRENTE,
            len(
                observacoes_correntes
            ),
        ),
        (
            ARQ_SNAPSHOTS_HISTORICO,
            len(snapshots),
        ),
        (
            ARQ_SNAPSHOTS_CORRENTE,
            len(
                snapshots_correntes
            ),
        ),
        (
            ARQ_CADASTROS_HISTORICO,
            len(cadastros),
        ),
        (
            ARQ_CADASTROS_CORRENTE,
            len(
                cadastros_correntes
            ),
        ),
    ]

    saidas_manifesto = []

    for caminho, qtd_registros in saidas_dados:
        saidas_manifesto.append({
            "tipo_artefato": "saida",
            "id_serie_semantica": "",
            "codigo_recurso_refinado": "",
            "ano_edicao": "",
            "arquivo": caminho.name,
            "qtd_registros": str(
                qtd_registros
            ),
            "sha256": hash_arquivo(
                caminho
            ),
        })

    manifesto_registros = (
        entradas_manifesto
        + saidas_manifesto
    )

    campos_manifesto = [
        "tipo_artefato",
        "id_serie_semantica",
        "codigo_recurso_refinado",
        "ano_edicao",
        "arquivo",
        "qtd_registros",
        "sha256",
    ]

    escrever_csv_atomico(
        ARQ_MANIFESTO_CSV,
        manifesto_registros,
        campos_manifesto,
    )

    manifesto_json = {
        "versao_materializacao": VERSAO,
        "versao_transformacao": (
            VERSAO_TRANSFORMACAO
        ),
        "data_utc": agora_utc(),
        "qtd_entradas": len(
            entradas_manifesto
        ),
        "qtd_saidas_dados": len(
            saidas_manifesto
        ),
        "qtd_registros_historicos": len(
            todos_historicos
        ),
        "qtd_registros_correntes": len(
            todos_correntes
        ),
        "contagens_series": dict(
            sorted(
                contagens_series.items()
            )
        ),
        "entradas_inalteradas": (
            entradas_inalteradas
        ),
        "artefatos": manifesto_registros,
    }

    escrever_texto_lf(
        ARQ_MANIFESTO_JSON,
        json.dumps(
            manifesto_json,
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
    )

    arquivos_hash = [
        ARQ_OBSERVACOES_HISTORICO,
        ARQ_OBSERVACOES_CORRENTE,
        ARQ_SNAPSHOTS_HISTORICO,
        ARQ_SNAPSHOTS_CORRENTE,
        ARQ_CADASTROS_HISTORICO,
        ARQ_CADASTROS_CORRENTE,
        ARQ_MANIFESTO_CSV,
        ARQ_MANIFESTO_JSON,
    ]

    linhas_hash = [
        (
            f"{hash_arquivo(caminho)}  "
            f"{caminho.name}"
        )
        for caminho in arquivos_hash
    ]

    escrever_texto_lf(
        ARQ_HASHES,
        "\n".join(linhas_hash)
        + "\n",
    )

    hashes_conferem = all(
        hash_arquivo(
            MATERIALIZADO_DIR
            / linha.split(
                "  ",
                1,
            )[1]
        )
        == linha.split(
            "  ",
            1,
        )[0]
        for linha in linhas_hash
    )

    arquivos_materializados = [
        caminho
        for caminho
        in MATERIALIZADO_DIR.iterdir()
        if caminho.is_file()
    ]

    criterios = {
        "especificacoes_aprovadas": (
            status_especificacoes
            == STATUS_ESPECIFICACOES_ESPERADO
        ),
        "4_especificacoes_disponiveis": (
            len(
                especificacoes_aprovadas
            )
            == 4
        ),
        "20_arquivos_origem_processados": (
            len(edicoes) == 20
            and len(
                entradas_manifesto
            )
            == 20
        ),
        "1580_registros_serie_086": (
            contagens_series[
                SERIE_086
            ]
            == CONTAGENS_ESPERADAS[
                SERIE_086
            ]
        ),
        "400_registros_serie_099": (
            contagens_series[
                SERIE_099
            ]
            == CONTAGENS_ESPERADAS[
                SERIE_099
            ]
        ),
        "210_registros_serie_090": (
            contagens_series[
                SERIE_090
            ]
            == CONTAGENS_ESPERADAS[
                SERIE_090
            ]
        ),
        "658_registros_serie_002": (
            contagens_series[
                SERIE_002
            ]
            == CONTAGENS_ESPERADAS[
                SERIE_002
            ]
        ),
        "2848_registros_historicos": (
            len(todos_historicos)
            == 2848
        ),
        "correntes_geradas": (
            len(todos_correntes) > 0
        ),
        "zero_duplicidades_chave_versao": (
            duplicidades_versao == 0
        ),
        "zero_duplicidades_negocio_edicao": (
            duplicidades_negocio_edicao
            == 0
        ),
        "zero_duplicidades_corrente": (
            duplicidades_corrente == 0
        ),
        "zero_unidades_vazias_serie_099": (
            unidades_099_vazias == 0
        ),
        "468_marcadores_removidos_somente_da_chave": (
            marcadores_empresa_removidos
            == 468
        ),
        "entradas_inalteradas": (
            entradas_inalteradas
        ),
        "8_hashes_registrados": (
            len(linhas_hash) == 8
        ),
        "hashes_conferem": (
            hashes_conferem
        ),
        "9_arquivos_no_diretorio_versionado": (
            len(
                arquivos_materializados
            )
            == 9
        ),
        "nenhum_erro_tecnico": (
            len(erros) == 0
        ),
    }

    status = (
        "APROVADO_MATERIALIZACAO_CONTROLADA_DOS_"
        "PILOTOS_PARA_VALIDACAO_DE_CONTEUDO_SECAO_02"
        if all(
            criterios.values()
        )
        else "REVISAR_MATERIALIZACAO_CONTROLADA_PILOTOS_SECAO_02"
    )

    resumo = [{
        "versao_materializacao": (
            VERSAO
        ),
        "qtd_arquivos_origem": str(
            len(entradas_manifesto)
        ),
        "qtd_registros_observacoes_historico": str(
            len(observacoes)
        ),
        "qtd_registros_observacoes_corrente": str(
            len(
                observacoes_correntes
            )
        ),
        "qtd_registros_snapshots_historico": str(
            len(snapshots)
        ),
        "qtd_registros_snapshots_corrente": str(
            len(
                snapshots_correntes
            )
        ),
        "qtd_registros_cadastros_historico": str(
            len(cadastros)
        ),
        "qtd_registros_cadastros_corrente": str(
            len(
                cadastros_correntes
            )
        ),
        "qtd_registros_historicos_total": str(
            len(todos_historicos)
        ),
        "qtd_registros_correntes_total": str(
            len(todos_correntes)
        ),
        "qtd_duplicidades_chave_versao": str(
            duplicidades_versao
        ),
        "qtd_duplicidades_negocio_edicao": str(
            duplicidades_negocio_edicao
        ),
        "qtd_duplicidades_corrente": str(
            duplicidades_corrente
        ),
        "qtd_unidades_vazias_serie_099": str(
            unidades_099_vazias
        ),
        "qtd_marcadores_empresa_removidos_na_chave": str(
            marcadores_empresa_removidos
        ),
        "qtd_arquivos_versionados": str(
            len(
                arquivos_materializados
            )
        ),
        "qtd_erros": str(
            len(erros)
        ),
        "status": status,
    }]

    escrever_csv_atomico(
        ARQ_RESUMO,
        resumo,
        list(
            resumo[0].keys()
        ),
    )

    linhas_qa = [
        "# Materialização Controlada dos Pilotos — Seção 2",
        "",
        f"Data UTC: {agora_utc()}",
        "",
        f"Versão: `{VERSAO}`",
        "",
        f"Status: **{status}**",
        "",
        "## Registros históricos",
        "",
        (
            f"- Série 086: "
            f"{contagens_series[SERIE_086]}"
        ),
        (
            f"- Série 099: "
            f"{contagens_series[SERIE_099]}"
        ),
        (
            f"- Série 090: "
            f"{contagens_series[SERIE_090]}"
        ),
        (
            f"- Série 002: "
            f"{contagens_series[SERIE_002]}"
        ),
        (
            f"- Total histórico: "
            f"{len(todos_historicos)}"
        ),
        (
            f"- Total corrente: "
            f"{len(todos_correntes)}"
        ),
        "",
        "## Integridade",
        "",
        (
            f"- Duplicidades de chave de versão: "
            f"{duplicidades_versao}"
        ),
        (
            f"- Duplicidades de negócio por edição: "
            f"{duplicidades_negocio_edicao}"
        ),
        (
            f"- Duplicidades na camada corrente: "
            f"{duplicidades_corrente}"
        ),
        (
            f"- Unidades vazias na série 099: "
            f"{unidades_099_vazias}"
        ),
        (
            f"- Marcadores removidos somente da chave 002: "
            f"{marcadores_empresa_removidos}"
        ),
        (
            f"- Entradas inalteradas: "
            f"{'SIM' if entradas_inalteradas else 'NÃO'}"
        ),
        (
            f"- Hashes conferem: "
            f"{'SIM' if hashes_conferem else 'NÃO'}"
        ),
        "",
        "## Interpretação",
        "",
        (
            "Esta é uma materialização controlada e versionada "
            "dos quatro pilotos."
        ),
        (
            "Os arquivos ainda não representam a publicação "
            "final da Seção 2."
        ),
        (
            "Nenhuma carga PostgreSQL foi executada."
        ),
        (
            "A próxima etapa deverá validar o conteúdo, "
            "as conversões numéricas, as unidades e as versões "
            "correntes antes de expandir o modelo."
        ),
        "",
        "## Critérios",
        "",
    ]

    for criterio, aprovado in (
        criterios.items()
    ):
        linhas_qa.append(
            f"- {criterio}: "
            f"{'OK' if aprovado else 'REVISAR'}"
        )

    if erros:
        linhas_qa.extend([
            "",
            "## Erros técnicos",
            "",
        ])

        linhas_qa.extend(
            f"- {erro}"
            for erro in erros[:200]
        )

    linhas_qa.append("")

    escrever_texto_lf(
        ARQ_QA,
        "\n".join(linhas_qa),
    )

    linhas_decisao = [
        "# Materialização Controlada dos Pilotos — Seção 2",
        "",
        f"Data UTC: {agora_utc()}",
        "",
        f"Versão: `{VERSAO}`",
        "",
        "## Escopo",
        "",
        (
            "Foram materializadas somente as séries piloto "
            "002, 086, 090 e 099."
        ),
        (
            "As saídas históricas preservam todas as edições."
        ),
        (
            "As saídas correntes são derivadas pela maior "
            "`ano_edicao` de cada chave de negócio."
        ),
        (
            "Todos os registros mantêm arquivo, linha e hash "
            "da origem."
        ),
        (
            "Os arquivos de origem permaneceram inalterados."
        ),
        (
            "Esta versão não deve ser considerada publicação "
            "final nem carregada automaticamente em produção."
        ),
        "",
    ]

    escrever_texto_lf(
        ARQ_DECISAO,
        "\n".join(linhas_decisao),
    )

    relatorio = [
        "BLOCO 02H-F-F — MATERIALIZAÇÃO CONTROLADA DOS PILOTOS",
        "=" * 108,
        f"Data UTC: {agora_utc()}",
        f"Versão: {VERSAO}",
        f"Status: {status}",
        "",
        f"Arquivos de origem: {len(entradas_manifesto)}",
        f"Observações históricas: {len(observacoes)}",
        f"Observações correntes: {len(observacoes_correntes)}",
        f"Snapshots históricos: {len(snapshots)}",
        f"Snapshots correntes: {len(snapshots_correntes)}",
        f"Cadastros históricos: {len(cadastros)}",
        f"Cadastros correntes: {len(cadastros_correntes)}",
        f"Total histórico: {len(todos_historicos)}",
        f"Total corrente: {len(todos_correntes)}",
        f"Erros: {len(erros)}",
        "",
        "CONTAGENS POR SÉRIE",
        "=" * 108,
    ]

    for serie, quantidade in sorted(
        contagens_series.items()
    ):
        relatorio.append(
            f"{serie}: {quantidade}"
        )

    relatorio.extend([
        "",
        "VALIDAÇÕES",
        "=" * 108,
        (
            f"Duplicidades chave de versão: "
            f"{duplicidades_versao}"
        ),
        (
            f"Duplicidades negócio-edição: "
            f"{duplicidades_negocio_edicao}"
        ),
        (
            f"Duplicidades corrente: "
            f"{duplicidades_corrente}"
        ),
        (
            f"Unidades vazias 099: "
            f"{unidades_099_vazias}"
        ),
        (
            f"Marcadores removidos da chave 002: "
            f"{marcadores_empresa_removidos}"
        ),
        (
            f"Entradas inalteradas: "
            f"{entradas_inalteradas}"
        ),
        (
            f"Hashes conferem: "
            f"{hashes_conferem}"
        ),
        "",
        "DIRETÓRIO VERSIONADO",
        "=" * 108,
        str(MATERIALIZADO_DIR),
    ])

    if erros:
        relatorio.extend([
            "",
            "ERROS",
            "=" * 108,
        ])

        relatorio.extend(erros)

    escrever_texto_lf(
        ARQ_RELATORIO,
        "\n".join(relatorio)
        + "\n",
    )

    with ARQ_LOG.open(
        "a",
        encoding="utf-8",
        newline="\n",
    ) as arquivo:
        arquivo.write(
            f"{agora_utc()} | "
            f"versao={VERSAO} | "
            f"entradas={len(entradas_manifesto)} | "
            f"historico={len(todos_historicos)} | "
            f"corrente={len(todos_correntes)} | "
            f"duplicidades_versao={duplicidades_versao} | "
            f"duplicidades_edicao={duplicidades_negocio_edicao} | "
            f"duplicidades_corrente={duplicidades_corrente} | "
            f"erros={len(erros)} | "
            f"status={status}\n"
        )

    print()
    print(
        "[OK] Materializacao controlada processada."
    )
    print(
        f"[OK] Versao: {VERSAO}"
    )
    print(
        f"[OK] Arquivos de origem: "
        f"{len(entradas_manifesto)}"
    )
    print(
        f"[OK] Serie 086: "
        f"{contagens_series[SERIE_086]}"
    )
    print(
        f"[OK] Serie 099: "
        f"{contagens_series[SERIE_099]}"
    )
    print(
        f"[OK] Serie 090: "
        f"{contagens_series[SERIE_090]}"
    )
    print(
        f"[OK] Serie 002: "
        f"{contagens_series[SERIE_002]}"
    )
    print(
        f"[OK] Total historico: "
        f"{len(todos_historicos)}"
    )
    print(
        f"[OK] Total corrente: "
        f"{len(todos_correntes)}"
    )
    print(
        f"[OK] Duplicidades versao: "
        f"{duplicidades_versao}"
    )
    print(
        f"[OK] Duplicidades negocio-edicao: "
        f"{duplicidades_negocio_edicao}"
    )
    print(
        f"[OK] Duplicidades corrente: "
        f"{duplicidades_corrente}"
    )
    print(
        f"[OK] Entradas inalteradas: "
        f"{entradas_inalteradas}"
    )
    print(
        f"[OK] Hashes conferem: "
        f"{hashes_conferem}"
    )
    print(
        f"[OK] Erros: {len(erros)}"
    )
    print(
        f"[OK] Status: {status}"
    )
    print(
        f"[OK] Diretorio: "
        f"{MATERIALIZADO_DIR}"
    )
    print(
        f"[OK] QA: {ARQ_QA}"
    )
    print(
        f"[OK] Relatorio: {ARQ_RELATORIO}"
    )


if __name__ == "__main__":
    main()
