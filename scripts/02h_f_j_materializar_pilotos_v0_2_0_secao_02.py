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

VERSAO_ORIGEM = "piloto_secao_02_v0.1.0"
VERSAO_NOVA = "piloto_secao_02_v0.2.0"

VERSAO_TRANSFORMACAO = (
    "secao_02_pilotos_transformacao_v0.2.0"
)

VERSAO_DECISOES = (
    "secao_02_normalizacao_v0.2.0-rc1"
)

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

V01_DIR = (
    DATASET_DIR
    / "materializados"
    / "pilotos"
    / "secao_02"
    / VERSAO_ORIGEM
)

V02_DIR = (
    DATASET_DIR
    / "materializados"
    / "pilotos"
    / "secao_02"
    / VERSAO_NOVA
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

ARQ_RESUMO_DECISOES = (
    CATALOGO_DIR
    / "anp_anuario_resumo_decisoes_finais_normalizacao_pilotos_secao_02.csv"
)

ARQ_ALIASES = (
    CATALOGO_DIR
    / "anp_anuario_aliases_aprovados_pilotos_secao_02.csv"
)

ARQ_REGRAS_PERCENTUAIS = (
    CATALOGO_DIR
    / "anp_anuario_regras_escala_percentual_aprovadas_serie_002_secao_02.csv"
)

ARQ_DOSSIE_COLUNAS = (
    CATALOGO_DIR
    / "anp_anuario_dossie_colunas_pilotos_secao_02.csv"
)

ARQ_INVENTARIO = (
    CATALOGO_DIR
    / "anp_anuario_inventario_fisico_edicoes_secao_02.csv"
)

ARQ_MANIFESTO_V01 = (
    V01_DIR
    / "manifesto_materializacao_piloto.csv"
)

ARQ_HASHES_V01 = (
    V01_DIR
    / "SHA256SUMS.txt"
)

ARQ_OBSERVACOES_HIST = (
    V02_DIR
    / "observacoes_versionadas_piloto.csv"
)

ARQ_OBSERVACOES_ATUAL = (
    V02_DIR
    / "observacoes_correntes_piloto.csv"
)

ARQ_SNAPSHOTS_HIST = (
    V02_DIR
    / "snapshots_versionados_piloto.csv"
)

ARQ_SNAPSHOTS_ATUAL = (
    V02_DIR
    / "snapshots_correntes_piloto.csv"
)

ARQ_CADASTROS_HIST = (
    V02_DIR
    / "cadastros_versionados_piloto.csv"
)

ARQ_CADASTROS_ATUAL = (
    V02_DIR
    / "cadastros_correntes_piloto.csv"
)

ARQ_SNAPSHOT_ALIASES = (
    V02_DIR
    / "aliases_aplicados_snapshot.csv"
)

ARQ_SNAPSHOT_REGRAS = (
    V02_DIR
    / "regras_percentuais_snapshot.csv"
)

ARQ_MANIFESTO_CSV = (
    V02_DIR
    / "manifesto_materializacao_piloto.csv"
)

ARQ_MANIFESTO_JSON = (
    V02_DIR
    / "manifesto_materializacao_piloto.json"
)

ARQ_HASHES = (
    V02_DIR
    / "SHA256SUMS.txt"
)

ARQ_RESUMO = (
    CATALOGO_DIR
    / "anp_anuario_resumo_materializacao_piloto_v0_2_0_secao_02.csv"
)

ARQ_QA = (
    CATALOGO_DIR
    / "anp_anuario_qa_materializacao_piloto_v0_2_0_secao_02.md"
)

ARQ_DECISAO_MD = (
    DOCS_DIR
    / "materializacao_piloto_v0_2_0_secao_02.md"
)

ARQ_RELATORIO = (
    OUTPUT_DIR
    / "02h_f_j_materializacao_piloto_v0_2_0_secao_02.txt"
)

ARQ_LOG = (
    LOG_DIR
    / "bloco_02h_f_j_materializacao_piloto_v0_2_0_secao_02.log"
)

STATUS_DECISOES_ESPERADO = (
    "APROVADO_DECISOES_FINAIS_DE_NORMALIZACAO_"
    "PARA_MATERIALIZACAO_V0_2_0_SECAO_02"
)

STATUS_FINAL = (
    "APROVADO_MATERIALIZACAO_PILOTO_V0_2_0_"
    "PARA_VALIDACAO_FINAL_SECAO_02"
)

SERIE_086 = "serie_semantica_secao_02_086"
SERIE_099 = "serie_semantica_secao_02_099"
SERIE_090 = "serie_semantica_secao_02_090"
SERIE_002 = "serie_semantica_secao_02_002"

SERIES = {
    SERIE_086,
    SERIE_099,
    SERIE_090,
    SERIE_002,
}

ALIASES_EMPRESA_COLUNA = {
    "concessionario",
    "concessionarios",
    "contratados",
}

ALIASES_BACIA_COLUNA = {
    "bacia_sedimentar",
    "bacias_sedimentares",
    "baciasedimentar",
}

ALIASES_LOCALIZACAO_COLUNA = {
    "terra_mar",
    "localizaca",
    "localizacao",
}

ALIASES_UNIDADE_COLUNA = {
    "unidade_medida",
}

CONTAGENS_HISTORICAS_ESPERADAS = {
    SERIE_086: 1580,
    SERIE_099: 400,
    SERIE_090: 210,
    SERIE_002: 658,
}

CHAVES_FINAIS_ESPERADAS = {
    SERIE_086: 523,
    SERIE_099: 130,
    SERIE_090: 161,
    SERIE_002: 241,
}

CORRENTES_ESPERADOS = {
    SERIE_086: 523,
    SERIE_099: 130,
    SERIE_090: 161,
    SERIE_002: 241,
}

REPUBLICACOES_ESPERADAS = {
    SERIE_086: 168,
    SERIE_099: 86,
    SERIE_090: 3,
    SERIE_002: 141,
}

REVISOES_ESPERADAS = {
    SERIE_086: 275,
    SERIE_099: 24,
    SERIE_090: 16,
    SERIE_002: 20,
}

SUPERSCRITOS = "⁰¹²³⁴⁵⁶⁷⁸⁹"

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


def numero_texto(
    valor: Decimal,
) -> str:
    return format(
        valor.normalize(),
        "f",
    )


def numero_normalizado(
    valor: str | None,
) -> str:
    numero = decimal_ou_none(valor)

    if numero is None:
        return ""

    return numero_texto(numero)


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


def posicao_alias_coluna(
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


def unidade_canonica_099(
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
    }

    return mapa.get(
        texto,
        texto,
    )


def detectar_marcador(
    valor: str | None,
) -> bool:
    texto = limpar(valor)

    if not texto:
        return False

    padroes = [
        rf"[{SUPERSCRITOS}]+$",
        r"\(\d+\)$",
        r"\[\d+\]$",
        r"[*†‡]+$",
        r"(?<=[A-Za-zÀ-ÿ])[1-9]$",
    ]

    return any(
        re.search(
            padrao,
            texto,
        )
        for padrao in padroes
    )


def marcar_correntes(
    registros: list[dict[str, str]],
) -> list[dict[str, str]]:
    maior_ano = {}

    for row in registros:
        chave = (
            row[
                "id_serie_semantica"
            ],
            row[
                "chave_negocio_hash"
            ],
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
            row[
                "id_serie_semantica"
            ],
            row[
                "chave_negocio_hash"
            ],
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


def resumo_versionamento(
    registros: list[dict[str, str]],
) -> dict[str, dict[str, int]]:
    resultado = {}

    for serie in sorted(SERIES):
        rows = [
            row
            for row in registros
            if row[
                "id_serie_semantica"
            ]
            == serie
        ]

        grupos: dict[
            str,
            list[dict[str, str]],
        ] = defaultdict(list)

        for row in rows:
            grupos[
                row[
                    "chave_negocio_hash"
                ]
            ].append(row)

        multiplas = 0
        republicacoes = 0
        revisoes = 0
        max_edicoes = 0

        for registros_chave in (
            grupos.values()
        ):
            anos = {
                row["ano_edicao"]
                for row in registros_chave
            }

            max_edicoes = max(
                max_edicoes,
                len(anos),
            )

            if len(anos) <= 1:
                continue

            multiplas += 1

            if serie == SERIE_002:
                payloads = {
                    "||".join([
                        row[
                            "bacia_sedimentar_normalizada"
                        ],
                        row[
                            "localizacao_terra_mar_normalizada"
                        ],
                        row[
                            "percentual_participacao_numerico"
                        ],
                    ])
                    for row in registros_chave
                }

            else:
                payloads = {
                    "||".join([
                        row.get(
                            "valor_numerico",
                            "",
                        ),
                        row.get(
                            "unidade_medida_canonica",
                            "",
                        ),
                    ])
                    for row in registros_chave
                }

            if len(payloads) == 1:
                republicacoes += 1
            else:
                revisoes += 1

        resultado[serie] = {
            "chaves": len(grupos),
            "multiplas": multiplas,
            "republicacoes": (
                republicacoes
            ),
            "revisoes": revisoes,
            "max_edicoes": max_edicoes,
        }

    return resultado


def main() -> None:
    V02_DIR.mkdir(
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

    entradas = [
        ARQ_RESUMO_DECISOES,
        ARQ_ALIASES,
        ARQ_REGRAS_PERCENTUAIS,
        ARQ_DOSSIE_COLUNAS,
        ARQ_INVENTARIO,
        ARQ_MANIFESTO_V01,
        ARQ_HASHES_V01,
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

    resumo_decisoes = ler_csv(
        ARQ_RESUMO_DECISOES
    )

    aliases = ler_csv(
        ARQ_ALIASES
    )

    regras_percentuais = ler_csv(
        ARQ_REGRAS_PERCENTUAIS
    )

    dossie_colunas = ler_csv(
        ARQ_DOSSIE_COLUNAS
    )

    inventario = ler_csv(
        ARQ_INVENTARIO
    )

    manifesto_v01 = ler_csv(
        ARQ_MANIFESTO_V01
    )

    erros: list[str] = []

    status_decisoes = (
        limpar(
            resumo_decisoes[0].get(
                "status"
            )
        )
        if resumo_decisoes
        else ""
    )

    if (
        status_decisoes
        != STATUS_DECISOES_ESPERADO
    ):
        erros.append(
            "decisoes_nao_aprovadas:"
            + status_decisoes
        )

    alias_map: dict[
        tuple[str, str, str],
        dict[str, str],
    ] = {}

    for row in aliases:
        chave = (
            limpar(
                row.get(
                    "id_serie_semantica"
                )
            ),
            limpar(
                row.get(
                    "componente_chave"
                )
            ),
            limpar(
                row.get(
                    "valor_original_exato"
                )
            ),
        )

        if not all(chave):
            erros.append(
                "alias_incompleto:"
                + "|".join(chave)
            )
            continue

        if chave in alias_map:
            erros.append(
                "alias_duplicado:"
                + "|".join(chave)
            )
            continue

        alias_map[chave] = row

    fatores_por_ano: dict[
        str,
        Decimal,
    ] = {}

    regras_por_ano: dict[
        str,
        dict[str, str],
    ] = {}

    for row in regras_percentuais:
        ano = limpar(
            row.get(
                "ano_edicao"
            )
        )

        fator = decimal_ou_none(
            row.get(
                "fator_para_ponto_percentual"
            )
        )

        if (
            not ano
            or fator not in {
                Decimal("1"),
                Decimal("100"),
            }
        ):
            erros.append(
                "regra_percentual_invalida:"
                f"{ano}:{fator}"
            )
            continue

        fatores_por_ano[ano] = fator
        regras_por_ano[ano] = row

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
            in SERIES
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
            limpar(
                row.get(
                    "codigo_recurso_refinado"
                )
            ),
        ),
    )

    hashes_v01_antes = {
        caminho.name: hash_arquivo(
            caminho
        )
        for caminho in V01_DIR.iterdir()
        if caminho.is_file()
    }

    hashes_entrada_v01 = {
        limpar(
            row.get("arquivo")
        ): limpar(
            row.get("sha256")
        )
        for row in manifesto_v01
        if limpar(
            row.get(
                "tipo_artefato"
            )
        )
        == "entrada"
    }

    entradas_manifesto = []
    origens_divergentes = 0

    for edicao in edicoes:
        arquivo_relativo = limpar(
            edicao.get(
                "arquivo_relativo"
            )
        )

        caminho = (
            DATASET_DIR
            / arquivo_relativo
        )

        if not caminho.exists():
            erros.append(
                "arquivo_origem_ausente:"
                + arquivo_relativo
            )
            continue

        sha_atual = hash_arquivo(
            caminho
        )

        sha_v01 = hashes_entrada_v01.get(
            arquivo_relativo,
            "",
        )

        if sha_v01 != sha_atual:
            origens_divergentes += 1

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
            "arquivo": arquivo_relativo,
            "qtd_registros": limpar(
                edicao.get(
                    "qtd_linhas_dados"
                )
            ),
            "sha256": sha_atual,
        })

    aliases_usados = Counter()
    marcadores_nao_aprovados = Counter()
    regras_percentuais_usadas = Counter()

    def normalizar_com_alias(
        serie: str,
        componente: str,
        valor: str,
    ) -> tuple[str, str, str]:
        valor_limpo = limpar(valor)

        decisao = alias_map.get(
            (
                serie,
                componente,
                valor_limpo,
            )
        )

        if decisao is not None:
            aliases_usados[
                decisao["id_alias"]
            ] += 1

            canonico = limpar(
                decisao[
                    "valor_canonico_aprovado"
                ]
            )

            return (
                normalizar_texto(canonico),
                decisao["id_alias"],
                canonico,
            )

        if detectar_marcador(
            valor_limpo
        ):
            marcadores_nao_aprovados[
                (
                    serie,
                    componente,
                    valor_limpo,
                )
            ] += 1

        return (
            normalizar_texto(
                valor_limpo
            ),
            "",
            valor_limpo,
        )

    observacoes = []
    snapshots = []
    cadastros = []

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

        metadados = colunas_por_edicao.get(
            (
                serie,
                codigo,
                ano_edicao,
            ),
            [],
        )

        if not metadados:
            erros.append(
                "metadados_ausentes:"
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
                "erro_leitura:"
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

                (
                    campo_normalizado,
                    id_alias_campo,
                    campo_canonico,
                ) = normalizar_com_alias(
                    serie,
                    "campo",
                    campo_original,
                )

                ano_observacao = valor_indice(
                    row,
                    pos_ano,
                )

                chave_texto = "||".join([
                    campo_normalizado,
                    normalizar_texto(
                        ano_observacao
                    ),
                    "obrigacao_investimentos_pdi",
                ])

                chave_negocio_hash = (
                    hash_texto(chave_texto)
                )

                linha_json = json.dumps(
                    row,
                    ensure_ascii=False,
                    separators=(",", ":"),
                )

                hash_linha = hash_texto(
                    linha_json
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
                    "versao_materializacao": (
                        VERSAO_NOVA
                    ),
                    "versao_modelo_transformacao": (
                        VERSAO_TRANSFORMACAO
                    ),
                    "versao_politica_normalizacao": (
                        VERSAO_DECISOES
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
                    "dimensao_1_valor_canonico": (
                        campo_canonico
                    ),
                    "dimensao_1_valor_normalizado": (
                        campo_normalizado
                    ),
                    "dimensao_1_id_alias_aplicado": (
                        id_alias_campo
                    ),
                    "dimensao_2_nome": "",
                    "dimensao_2_valor_original": "",
                    "dimensao_2_valor_canonico": "",
                    "dimensao_2_valor_normalizado": "",
                    "dimensao_2_id_alias_aplicado": "",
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
                    "unidade_medida_canonica": "",
                    "status_unidade": (
                        "pendente_documentacao_oficial"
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
            ) = posicao_alias_coluna(
                metadados,
                ALIASES_UNIDADE_COLUNA,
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

                (
                    produto_normalizado,
                    id_alias_produto,
                    produto_canonico,
                ) = normalizar_com_alias(
                    serie,
                    "produto_obtido",
                    produto_original,
                )

                (
                    tipo_normalizado,
                    id_alias_tipo,
                    tipo_canonico,
                ) = normalizar_com_alias(
                    serie,
                    "tipo_produto_obtido",
                    tipo_original,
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
                    unidade_canonica_099(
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

                    chave_texto = "||".join([
                        produto_normalizado,
                        tipo_normalizado,
                        normalizar_texto(
                            ano_observacao
                        ),
                        medida_codigo,
                    ])

                    chave_negocio_hash = (
                        hash_texto(
                            chave_texto
                        )
                    )

                    linha_json = json.dumps(
                        row,
                        ensure_ascii=False,
                        separators=(",", ":"),
                    )

                    hash_linha = hash_texto(
                        linha_json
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
                        "versao_materializacao": (
                            VERSAO_NOVA
                        ),
                        "versao_modelo_transformacao": (
                            VERSAO_TRANSFORMACAO
                        ),
                        "versao_politica_normalizacao": (
                            VERSAO_DECISOES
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
                        "dimensao_1_valor_canonico": (
                            produto_canonico
                        ),
                        "dimensao_1_valor_normalizado": (
                            produto_normalizado
                        ),
                        "dimensao_1_id_alias_aplicado": (
                            id_alias_produto
                        ),
                        "dimensao_2_nome": (
                            "tipo_produto_obtido"
                        ),
                        "dimensao_2_valor_original": (
                            tipo_original
                        ),
                        "dimensao_2_valor_canonico": (
                            tipo_canonico
                        ),
                        "dimensao_2_valor_normalizado": (
                            tipo_normalizado
                        ),
                        "dimensao_2_id_alias_aplicado": (
                            id_alias_tipo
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
                        "status_unidade": (
                            "informada_na_fonte"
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

                (
                    origem_normalizada,
                    id_alias_origem,
                    origem_canonica,
                ) = normalizar_com_alias(
                    serie,
                    "origem",
                    origem_original,
                )

                (
                    refinaria_normalizada,
                    id_alias_refinaria,
                    refinaria_canonica,
                ) = normalizar_com_alias(
                    serie,
                    "refinaria_uf",
                    refinaria_original,
                )

                chave_texto = "||".join([
                    origem_normalizada,
                    refinaria_normalizada,
                    "volume_carga_processada",
                ])

                chave_negocio_hash = (
                    hash_texto(
                        chave_texto
                    )
                )

                linha_json = json.dumps(
                    row,
                    ensure_ascii=False,
                    separators=(",", ":"),
                )

                hash_linha = hash_texto(
                    linha_json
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
                    "versao_materializacao": (
                        VERSAO_NOVA
                    ),
                    "versao_modelo_transformacao": (
                        VERSAO_TRANSFORMACAO
                    ),
                    "versao_politica_normalizacao": (
                        VERSAO_DECISOES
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
                    "origem_canonica": (
                        origem_canonica
                    ),
                    "origem_normalizada": (
                        origem_normalizada
                    ),
                    "origem_id_alias_aplicado": (
                        id_alias_origem
                    ),
                    "refinaria_uf_original": (
                        refinaria_original
                    ),
                    "refinaria_uf_canonica": (
                        refinaria_canonica
                    ),
                    "refinaria_uf_normalizada": (
                        refinaria_normalizada
                    ),
                    "refinaria_uf_id_alias_aplicado": (
                        id_alias_refinaria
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
                    "unidade_medida_canonica": "",
                    "status_unidade": (
                        "pendente_documentacao_oficial"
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

            pos_percentual = posicao_canonica(
                metadados,
                "percentual_participacao",
            )

            (
                pos_empresa,
                alias_empresa_coluna,
            ) = posicao_alias_coluna(
                metadados,
                ALIASES_EMPRESA_COLUNA,
            )

            (
                pos_bacia,
                _,
            ) = posicao_alias_coluna(
                metadados,
                ALIASES_BACIA_COLUNA,
            )

            (
                pos_localizacao,
                _,
            ) = posicao_alias_coluna(
                metadados,
                ALIASES_LOCALIZACAO_COLUNA,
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

            fator = fatores_por_ano.get(
                ano_edicao
            )

            regra_ano = regras_por_ano.get(
                ano_edicao,
                {},
            )

            if fator is None:
                erros.append(
                    "fator_002_ausente:"
                    + ano_edicao
                )
                continue

            regras_percentuais_usadas[
                ano_edicao
            ] += 1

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

                (
                    campo_normalizado,
                    id_alias_campo,
                    campo_canonico,
                ) = normalizar_com_alias(
                    serie,
                    "campo",
                    campo_original,
                )

                (
                    estado_normalizado,
                    id_alias_estado,
                    estado_canonico,
                ) = normalizar_com_alias(
                    serie,
                    "estado",
                    estado_original,
                )

                (
                    empresa_normalizada,
                    id_alias_empresa,
                    empresa_canonica,
                ) = normalizar_com_alias(
                    serie,
                    "empresa_participante",
                    empresa_original,
                )

                valor_origem = decimal_ou_none(
                    percentual_original
                )

                if valor_origem is None:
                    erros.append(
                        "percentual_002_invalido:"
                        f"{codigo}:{ano_edicao}:"
                        f"{linha_origem}:"
                        f"{percentual_original}"
                    )

                    percentual_origem = ""
                    percentual_canonico = ""

                else:
                    percentual_origem = (
                        numero_texto(
                            valor_origem
                        )
                    )

                    percentual_canonico = (
                        numero_texto(
                            valor_origem
                            * fator
                        )
                    )

                chave_texto = "||".join([
                    campo_normalizado,
                    estado_normalizado,
                    empresa_normalizada,
                ])

                chave_negocio_hash = (
                    hash_texto(
                        chave_texto
                    )
                )

                linha_json = json.dumps(
                    row,
                    ensure_ascii=False,
                    separators=(",", ":"),
                )

                hash_linha = hash_texto(
                    linha_json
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
                    "versao_materializacao": (
                        VERSAO_NOVA
                    ),
                    "versao_modelo_transformacao": (
                        VERSAO_TRANSFORMACAO
                    ),
                    "versao_politica_normalizacao": (
                        VERSAO_DECISOES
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
                    "campo_canonico": (
                        campo_canonico
                    ),
                    "campo_normalizado": (
                        campo_normalizado
                    ),
                    "campo_id_alias_aplicado": (
                        id_alias_campo
                    ),
                    "estado_original": (
                        estado_original
                    ),
                    "estado_canonico": (
                        estado_canonico
                    ),
                    "estado_normalizado": (
                        estado_normalizado
                    ),
                    "estado_id_alias_aplicado": (
                        id_alias_estado
                    ),
                    "empresa_participante_original": (
                        empresa_original
                    ),
                    "empresa_participante_canonica": (
                        empresa_canonica
                    ),
                    "empresa_participante_normalizada": (
                        empresa_normalizada
                    ),
                    "empresa_id_alias_aplicado": (
                        id_alias_empresa
                    ),
                    "papel_empresa_fonte": (
                        papel_empresa_fonte
                    ),
                    "alias_empresa_coluna_normalizado": (
                        alias_empresa_coluna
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
                    "percentual_participacao_numerico_origem": (
                        percentual_origem
                    ),
                    "regime_escala_origem": limpar(
                        regra_ano.get(
                            "regime_origem"
                        )
                    ),
                    "fator_conversao_ponto_percentual": (
                        numero_texto(fator)
                    ),
                    "percentual_participacao_numerico": (
                        percentual_canonico
                    ),
                    "unidade_medida_origem_interpretada": limpar(
                        regra_ano.get(
                            "unidade_origem_interpretada"
                        )
                    ),
                    "unidade_medida": (
                        "ponto_percentual"
                    ),
                    "id_regra_percentual": (
                        "escala_percentual_"
                        + ano_edicao
                    ),
                })

        print(
            f"[PROGRESSO] "
            f"{numero_edicao}/{len(edicoes)} | "
            f"{serie} | {codigo}/{ano_edicao} | "
            f"linhas={len(rows)}"
        )

    observacoes_correntes = (
        marcar_correntes(
            observacoes
        )
    )

    snapshots_correntes = (
        marcar_correntes(
            snapshots
        )
    )

    cadastros_correntes = (
        marcar_correntes(
            cadastros
        )
    )

    observacoes.sort(
        key=lambda row: (
            row[
                "id_serie_semantica"
            ],
            row[
                "chave_negocio_hash"
            ],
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
            row[
                "id_serie_semantica"
            ],
            row[
                "chave_negocio_hash"
            ],
        )
    )

    snapshots.sort(
        key=lambda row: (
            row[
                "chave_negocio_hash"
            ],
            inteiro(
                row["ano_edicao"]
            ),
        )
    )

    snapshots_correntes.sort(
        key=lambda row: (
            row[
                "chave_negocio_hash"
            ],
        )
    )

    cadastros.sort(
        key=lambda row: (
            row[
                "chave_negocio_hash"
            ],
            inteiro(
                row["ano_edicao"]
            ),
        )
    )

    cadastros_correntes.sort(
        key=lambda row: (
            row[
                "chave_negocio_hash"
            ],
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
        "versao_materializacao",
        "versao_modelo_transformacao",
        "versao_politica_normalizacao",
        "modelo_fisico",
        "chave_negocio_hash",
        "chave_versao_hash",
        "fl_versao_corrente",
        "ano_observacao",
        "dimensao_1_nome",
        "dimensao_1_valor_original",
        "dimensao_1_valor_canonico",
        "dimensao_1_valor_normalizado",
        "dimensao_1_id_alias_aplicado",
        "dimensao_2_nome",
        "dimensao_2_valor_original",
        "dimensao_2_valor_canonico",
        "dimensao_2_valor_normalizado",
        "dimensao_2_id_alias_aplicado",
        "medida_codigo",
        "valor_original",
        "valor_numerico",
        "unidade_medida_original",
        "unidade_medida_canonica",
        "status_unidade",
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
        "versao_materializacao",
        "versao_modelo_transformacao",
        "versao_politica_normalizacao",
        "modelo_fisico",
        "chave_negocio_hash",
        "chave_versao_hash",
        "fl_versao_corrente",
        "origem_original",
        "origem_canonica",
        "origem_normalizada",
        "origem_id_alias_aplicado",
        "refinaria_uf_original",
        "refinaria_uf_canonica",
        "refinaria_uf_normalizada",
        "refinaria_uf_id_alias_aplicado",
        "medida_codigo",
        "valor_original",
        "valor_numerico",
        "unidade_medida_original",
        "unidade_medida_canonica",
        "status_unidade",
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
        "versao_materializacao",
        "versao_modelo_transformacao",
        "versao_politica_normalizacao",
        "modelo_fisico",
        "chave_negocio_hash",
        "chave_versao_hash",
        "fl_versao_corrente",
        "campo_original",
        "campo_canonico",
        "campo_normalizado",
        "campo_id_alias_aplicado",
        "estado_original",
        "estado_canonico",
        "estado_normalizado",
        "estado_id_alias_aplicado",
        "empresa_participante_original",
        "empresa_participante_canonica",
        "empresa_participante_normalizada",
        "empresa_id_alias_aplicado",
        "papel_empresa_fonte",
        "alias_empresa_coluna_normalizado",
        "bacia_sedimentar_original",
        "bacia_sedimentar_normalizada",
        "localizacao_terra_mar_original",
        "localizacao_terra_mar_normalizada",
        "percentual_participacao_original",
        "percentual_participacao_numerico_origem",
        "regime_escala_origem",
        "fator_conversao_ponto_percentual",
        "percentual_participacao_numerico",
        "unidade_medida_origem_interpretada",
        "unidade_medida",
        "id_regra_percentual",
    ]

    escrever_csv_atomico(
        ARQ_OBSERVACOES_HIST,
        observacoes,
        campos_observacoes,
    )

    escrever_csv_atomico(
        ARQ_OBSERVACOES_ATUAL,
        observacoes_correntes,
        campos_observacoes,
    )

    escrever_csv_atomico(
        ARQ_SNAPSHOTS_HIST,
        snapshots,
        campos_snapshots,
    )

    escrever_csv_atomico(
        ARQ_SNAPSHOTS_ATUAL,
        snapshots_correntes,
        campos_snapshots,
    )

    escrever_csv_atomico(
        ARQ_CADASTROS_HIST,
        cadastros,
        campos_cadastros,
    )

    escrever_csv_atomico(
        ARQ_CADASTROS_ATUAL,
        cadastros_correntes,
        campos_cadastros,
    )

    campos_aliases = list(
        aliases[0].keys()
    )

    campos_regras = list(
        regras_percentuais[0].keys()
    )

    escrever_csv_atomico(
        ARQ_SNAPSHOT_ALIASES,
        aliases,
        campos_aliases,
    )

    escrever_csv_atomico(
        ARQ_SNAPSHOT_REGRAS,
        regras_percentuais,
        campos_regras,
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

    contagens_historicas = Counter(
        row[
            "id_serie_semantica"
        ]
        for row in todos_historicos
    )

    contagens_correntes = Counter(
        row[
            "id_serie_semantica"
        ]
        for row in todos_correntes
    )

    chaves_finais = {
        serie: len({
            row[
                "chave_negocio_hash"
            ]
            for row in todos_historicos
            if row[
                "id_serie_semantica"
            ]
            == serie
        })
        for serie in SERIES
    }

    duplicidades_versao = (
        quantidade_duplicada([
            row[
                "chave_versao_hash"
            ]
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

    versionamento = (
        resumo_versionamento(
            todos_historicos
        )
    )

    aliases_distintos_usados = len(
        aliases_usados
    )

    total_aplicacoes_alias = sum(
        aliases_usados.values()
    )

    regras_distintas_usadas = len(
        regras_percentuais_usadas
    )

    hashes_v01_depois = {
        caminho.name: hash_arquivo(
            caminho
        )
        for caminho in V01_DIR.iterdir()
        if caminho.is_file()
    }

    v01_inalterada = (
        hashes_v01_antes
        == hashes_v01_depois
    )

    saidas_base = [
        (
            ARQ_OBSERVACOES_HIST,
            len(observacoes),
        ),
        (
            ARQ_OBSERVACOES_ATUAL,
            len(
                observacoes_correntes
            ),
        ),
        (
            ARQ_SNAPSHOTS_HIST,
            len(snapshots),
        ),
        (
            ARQ_SNAPSHOTS_ATUAL,
            len(
                snapshots_correntes
            ),
        ),
        (
            ARQ_CADASTROS_HIST,
            len(cadastros),
        ),
        (
            ARQ_CADASTROS_ATUAL,
            len(
                cadastros_correntes
            ),
        ),
        (
            ARQ_SNAPSHOT_ALIASES,
            len(aliases),
        ),
        (
            ARQ_SNAPSHOT_REGRAS,
            len(
                regras_percentuais
            ),
        ),
    ]

    saidas_manifesto = [
        {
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
        }
        for caminho, qtd_registros
        in saidas_base
    ]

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
        "versao_materializacao": (
            VERSAO_NOVA
        ),
        "versao_origem_comparacao": (
            VERSAO_ORIGEM
        ),
        "versao_transformacao": (
            VERSAO_TRANSFORMACAO
        ),
        "versao_politica_normalizacao": (
            VERSAO_DECISOES
        ),
        "data_utc": agora_utc(),
        "qtd_arquivos_origem": len(
            entradas_manifesto
        ),
        "qtd_aliases_aprovados": len(
            aliases
        ),
        "qtd_aliases_usados": (
            aliases_distintos_usados
        ),
        "qtd_aplicacoes_alias": (
            total_aplicacoes_alias
        ),
        "qtd_regras_percentuais": len(
            regras_percentuais
        ),
        "qtd_registros_historicos": len(
            todos_historicos
        ),
        "qtd_registros_correntes": len(
            todos_correntes
        ),
        "contagens_historicas": dict(
            sorted(
                contagens_historicas.items()
            )
        ),
        "contagens_correntes": dict(
            sorted(
                contagens_correntes.items()
            )
        ),
        "chaves_finais": dict(
            sorted(
                chaves_finais.items()
            )
        ),
        "origens_divergentes_da_v0_1_0": (
            origens_divergentes
        ),
        "v0_1_0_inalterada": (
            v01_inalterada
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
        ARQ_OBSERVACOES_HIST,
        ARQ_OBSERVACOES_ATUAL,
        ARQ_SNAPSHOTS_HIST,
        ARQ_SNAPSHOTS_ATUAL,
        ARQ_CADASTROS_HIST,
        ARQ_CADASTROS_ATUAL,
        ARQ_SNAPSHOT_ALIASES,
        ARQ_SNAPSHOT_REGRAS,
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
            V02_DIR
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

    arquivos_v02 = [
        caminho
        for caminho in V02_DIR.iterdir()
        if caminho.is_file()
    ]

    criterios = {
        "decisoes_finais_aprovadas": (
            status_decisoes
            == STATUS_DECISOES_ESPERADO
        ),
        "20_arquivos_origem_processados": (
            len(edicoes) == 20
            and len(
                entradas_manifesto
            )
            == 20
        ),
        "zero_origens_divergentes_da_v0_1_0": (
            origens_divergentes == 0
        ),
        "175_aliases_carregados": (
            len(aliases) == 175
            and len(alias_map) == 175
        ),
        "175_aliases_utilizados": (
            aliases_distintos_usados
            == 175
        ),
        "zero_marcadores_conhecidos_sem_decisao": (
            len(
                marcadores_nao_aprovados
            )
            == 0
        ),
        "8_regras_percentuais_carregadas": (
            len(
                regras_percentuais
            )
            == 8
            and len(
                fatores_por_ano
            )
            == 8
        ),
        "8_regras_percentuais_utilizadas": (
            regras_distintas_usadas
            == 8
        ),
        "2848_registros_historicos": (
            len(todos_historicos)
            == 2848
        ),
        "1055_registros_correntes": (
            len(todos_correntes)
            == 1055
        ),
        "contagens_historicas_confirmadas": (
            all(
                contagens_historicas[
                    serie
                ]
                == quantidade
                for serie, quantidade
                in CONTAGENS_HISTORICAS_ESPERADAS.items()
            )
        ),
        "contagens_correntes_confirmadas": (
            all(
                contagens_correntes[
                    serie
                ]
                == quantidade
                for serie, quantidade
                in CORRENTES_ESPERADOS.items()
            )
        ),
        "chaves_finais_confirmadas": (
            all(
                chaves_finais[
                    serie
                ]
                == quantidade
                for serie, quantidade
                in CHAVES_FINAIS_ESPERADAS.items()
            )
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
        "republicacoes_confirmadas": (
            all(
                versionamento[
                    serie
                ][
                    "republicacoes"
                ]
                == quantidade
                for serie, quantidade
                in REPUBLICACOES_ESPERADAS.items()
            )
        ),
        "revisoes_reais_confirmadas": (
            all(
                versionamento[
                    serie
                ][
                    "revisoes"
                ]
                == quantidade
                for serie, quantidade
                in REVISOES_ESPERADAS.items()
            )
        ),
        "unidades_086_090_nao_inventadas": (
            all(
                not row[
                    "unidade_medida_canonica"
                ]
                and row[
                    "status_unidade"
                ]
                == "pendente_documentacao_oficial"
                for row in (
                    observacoes
                    + snapshots
                )
                if row[
                    "id_serie_semantica"
                ]
                in {
                    SERIE_086,
                    SERIE_090,
                }
            )
        ),
        "percentuais_002_em_pontos_percentuais": (
            all(
                row[
                    "unidade_medida"
                ]
                == "ponto_percentual"
                and decimal_ou_none(
                    row[
                        "percentual_participacao_numerico"
                    ]
                )
                is not None
                for row in cadastros
            )
        ),
        "v0_1_0_inalterada": (
            v01_inalterada
        ),
        "10_hashes_registrados": (
            len(linhas_hash) == 10
        ),
        "hashes_v0_2_0_conferem": (
            hashes_conferem
        ),
        "11_arquivos_no_diretorio_v0_2_0": (
            len(arquivos_v02) == 11
        ),
        "nenhum_erro_tecnico": (
            len(erros) == 0
        ),
    }

    status = (
        STATUS_FINAL
        if all(
            criterios.values()
        )
        else "REVISAR_MATERIALIZACAO_PILOTO_V0_2_0_SECAO_02"
    )

    resumo = [{
        "versao_materializacao": (
            VERSAO_NOVA
        ),
        "versao_politica_normalizacao": (
            VERSAO_DECISOES
        ),
        "qtd_arquivos_origem": str(
            len(entradas_manifesto)
        ),
        "qtd_aliases_aprovados": str(
            len(aliases)
        ),
        "qtd_aliases_distintos_utilizados": str(
            aliases_distintos_usados
        ),
        "qtd_aplicacoes_alias": str(
            total_aplicacoes_alias
        ),
        "qtd_marcadores_nao_aprovados": str(
            len(
                marcadores_nao_aprovados
            )
        ),
        "qtd_regras_percentuais_utilizadas": str(
            regras_distintas_usadas
        ),
        "qtd_registros_historicos": str(
            len(todos_historicos)
        ),
        "qtd_registros_correntes": str(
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
        "qtd_revisoes_reais_serie_002": str(
            versionamento[
                SERIE_002
            ][
                "revisoes"
            ]
        ),
        "qtd_republicacoes_serie_002": str(
            versionamento[
                SERIE_002
            ][
                "republicacoes"
            ]
        ),
        "qtd_arquivos_versionados": str(
            len(arquivos_v02)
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
        "# Materialização Piloto v0.2.0 — Seção 2",
        "",
        f"Data UTC: {agora_utc()}",
        "",
        f"Versão: `{VERSAO_NOVA}`",
        "",
        f"Status: **{status}**",
        "",
        "## Política aplicada",
        "",
        (
            f"- Aliases aprovados: "
            f"{len(aliases)}"
        ),
        (
            f"- Aliases distintos utilizados: "
            f"{aliases_distintos_usados}"
        ),
        (
            f"- Aplicações de aliases: "
            f"{total_aplicacoes_alias}"
        ),
        (
            "- Aplicação: correspondência exata entre "
            "série, componente e valor original."
        ),
        (
            f"- Marcadores sem decisão: "
            f"{len(marcadores_nao_aprovados)}"
        ),
        (
            f"- Regras percentuais utilizadas: "
            f"{regras_distintas_usadas}/8"
        ),
        "",
        "## Registros",
        "",
        (
            f"- Histórico: "
            f"{len(todos_historicos)}"
        ),
        (
            f"- Corrente: "
            f"{len(todos_correntes)}"
        ),
        "",
    ]

    for serie in sorted(SERIES):
        linhas_qa.extend([
            f"### {serie}",
            "",
            (
                f"- Histórico: "
                f"{contagens_historicas[serie]}"
            ),
            (
                f"- Corrente: "
                f"{contagens_correntes[serie]}"
            ),
            (
                f"- Chaves finais: "
                f"{chaves_finais[serie]}"
            ),
            (
                f"- Republicações: "
                f"{versionamento[serie]['republicacoes']}"
            ),
            (
                f"- Revisões reais: "
                f"{versionamento[serie]['revisoes']}"
            ),
            "",
        ])

    linhas_qa.extend([
        "## Integridade",
        "",
        (
            f"- Origens divergentes da v0.1.0: "
            f"{origens_divergentes}"
        ),
        (
            f"- Duplicidades de chave de versão: "
            f"{duplicidades_versao}"
        ),
        (
            f"- Duplicidades negócio-edição: "
            f"{duplicidades_negocio_edicao}"
        ),
        (
            f"- Duplicidades correntes: "
            f"{duplicidades_corrente}"
        ),
        (
            f"- v0.1.0 inalterada: "
            f"{'SIM' if v01_inalterada else 'NÃO'}"
        ),
        (
            f"- Hashes da v0.2.0 conferem: "
            f"{'SIM' if hashes_conferem else 'NÃO'}"
        ),
        "",
        "## Observações",
        "",
        (
            "As unidades das séries 086 e 090 continuam "
            "pendentes de documentação oficial."
        ),
        (
            "A participação da série 002 foi convertida para "
            "pontos percentuais."
        ),
        (
            "A v0.2.0 ainda não representa publicação final "
            "da Seção 2."
        ),
        (
            "Nenhuma carga PostgreSQL foi executada."
        ),
        "",
        "## Critérios",
        "",
    ])

    for criterio, aprovado in (
        criterios.items()
    ):
        linhas_qa.append(
            f"- {criterio}: "
            f"{'OK' if aprovado else 'REVISAR'}"
        )

    if marcadores_nao_aprovados:
        linhas_qa.extend([
            "",
            "## Marcadores não aprovados encontrados",
            "",
        ])

        for (
            serie,
            componente,
            valor,
        ), quantidade in sorted(
            marcadores_nao_aprovados.items()
        ):
            linhas_qa.append(
                f"- {serie} | {componente} | "
                f"{valor} | {quantidade}"
            )

    if erros:
        linhas_qa.extend([
            "",
            "## Erros",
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
        "# Materialização Piloto v0.2.0 — Seção 2",
        "",
        f"Data UTC: {agora_utc()}",
        "",
        "## Escopo",
        "",
        (
            "A versão foi reconstruída a partir dos 20 CSVs "
            "originais dos quatro pilotos."
        ),
        (
            "Foram aplicados somente aliases presentes na "
            "whitelist aprovada."
        ),
        (
            "Valores desconhecidos não receberam remoção "
            "automática de números ou marcadores."
        ),
        (
            "A participação da série 002 foi convertida para "
            "pontos percentuais conforme a regra de cada edição."
        ),
        (
            "As unidades das séries 086 e 090 continuam não "
            "informadas."
        ),
        (
            "A v0.1.0 permanece preservada."
        ),
        (
            "A v0.2.0 aguarda validação final antes de qualquer "
            "congelamento ou expansão para as demais séries."
        ),
        "",
    ]

    escrever_texto_lf(
        ARQ_DECISAO_MD,
        "\n".join(linhas_decisao),
    )

    relatorio = [
        "BLOCO 02H-F-J — MATERIALIZAÇÃO PILOTO V0.2.0",
        "=" * 112,
        f"Data UTC: {agora_utc()}",
        f"Status: {status}",
        f"Versão: {VERSAO_NOVA}",
        "",
        f"Arquivos de origem: {len(entradas_manifesto)}",
        f"Aliases aprovados: {len(aliases)}",
        f"Aliases usados: {aliases_distintos_usados}",
        f"Aplicações de aliases: {total_aplicacoes_alias}",
        (
            "Marcadores não aprovados encontrados: "
            f"{len(marcadores_nao_aprovados)}"
        ),
        (
            "Regras percentuais utilizadas: "
            f"{regras_distintas_usadas}"
        ),
        f"Histórico: {len(todos_historicos)}",
        f"Corrente: {len(todos_correntes)}",
        f"v0.1.0 inalterada: {v01_inalterada}",
        f"Erros: {len(erros)}",
        "",
        "RESULTADO POR SÉRIE",
        "=" * 112,
    ]

    for serie in sorted(SERIES):
        relatorio.append(
            " | ".join([
                serie,
                (
                    "historico="
                    + str(
                        contagens_historicas[
                            serie
                        ]
                    )
                ),
                (
                    "corrente="
                    + str(
                        contagens_correntes[
                            serie
                        ]
                    )
                ),
                (
                    "chaves="
                    + str(
                        chaves_finais[
                            serie
                        ]
                    )
                ),
                (
                    "iguais="
                    + str(
                        versionamento[
                            serie
                        ][
                            "republicacoes"
                        ]
                    )
                ),
                (
                    "revisoes="
                    + str(
                        versionamento[
                            serie
                        ][
                            "revisoes"
                        ]
                    )
                ),
            ])
        )

    relatorio.extend([
        "",
        "INTEGRIDADE",
        "=" * 112,
        (
            f"Origens divergentes: "
            f"{origens_divergentes}"
        ),
        (
            f"Duplicidades de versão: "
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
            f"Hashes conferem: "
            f"{hashes_conferem}"
        ),
        (
            f"Arquivos no diretório: "
            f"{len(arquivos_v02)}"
        ),
        "",
        "DIRETÓRIO",
        "=" * 112,
        str(V02_DIR),
    ])

    if erros:
        relatorio.extend([
            "",
            "ERROS",
            "=" * 112,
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
            f"versao={VERSAO_NOVA} | "
            f"origens={len(entradas_manifesto)} | "
            f"aliases={len(aliases)} | "
            f"aliases_usados={aliases_distintos_usados} | "
            f"aplicacoes_alias={total_aplicacoes_alias} | "
            f"regras={regras_distintas_usadas} | "
            f"historico={len(todos_historicos)} | "
            f"corrente={len(todos_correntes)} | "
            f"revisoes002="
            f"{versionamento[SERIE_002]['revisoes']} | "
            f"v01_inalterada={v01_inalterada} | "
            f"erros={len(erros)} | "
            f"status={status}\n"
        )

    print()
    print(
        "[OK] Materializacao v0.2.0 processada."
    )
    print(
        f"[OK] Arquivos de origem: "
        f"{len(entradas_manifesto)}"
    )
    print(
        f"[OK] Aliases aprovados: "
        f"{len(aliases)}"
    )
    print(
        f"[OK] Aliases distintos usados: "
        f"{aliases_distintos_usados}"
    )
    print(
        f"[OK] Aplicacoes de aliases: "
        f"{total_aplicacoes_alias}"
    )
    print(
        f"[OK] Marcadores nao aprovados: "
        f"{len(marcadores_nao_aprovados)}"
    )
    print(
        f"[OK] Regras percentuais usadas: "
        f"{regras_distintas_usadas}"
    )
    print(
        f"[OK] Historico: "
        f"{len(todos_historicos)}"
    )
    print(
        f"[OK] Corrente: "
        f"{len(todos_correntes)}"
    )

    for serie in sorted(SERIES):
        print(
            f"[OK] {serie}: "
            f"historico="
            f"{contagens_historicas[serie]} | "
            f"corrente="
            f"{contagens_correntes[serie]} | "
            f"chaves="
            f"{chaves_finais[serie]} | "
            f"revisoes="
            f"{versionamento[serie]['revisoes']}"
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
        f"[OK] v0.1.0 inalterada: "
        f"{v01_inalterada}"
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
        f"[OK] Diretorio: {V02_DIR}"
    )
    print(
        f"[OK] QA: {ARQ_QA}"
    )
    print(
        f"[OK] Relatorio: {ARQ_RELATORIO}"
    )


if __name__ == "__main__":
    main()
