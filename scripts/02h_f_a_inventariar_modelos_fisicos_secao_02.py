from __future__ import annotations

import csv
import hashlib
import json
import os
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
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

OUTPUT_DIR = (
    APP_DIR
    / "outputs"
    / "diagnosticos"
)

LOG_DIR = APP_DIR / "logs"

ARQ_RESUMO_FECHAMENTO = (
    CATALOGO_DIR
    / "anp_anuario_resumo_fechamento_semantico_secao_02.csv"
)

ARQ_SERIES = (
    CATALOGO_DIR
    / "anp_anuario_series_semanticas_finais_secao_02.csv"
)

ARQ_EPISODIOS = (
    CATALOGO_DIR
    / "anp_anuario_episodios_semanticos_finais_secao_02.csv"
)

ARQ_MAPA_EDICOES = (
    CATALOGO_DIR
    / "anp_anuario_mapa_edicao_episodio_final_secao_02.csv"
)

ARQ_MAPA_SERIES = (
    CATALOGO_DIR
    / "anp_anuario_mapa_episodio_serie_final_secao_02.csv"
)

ARQ_INVENTARIO = (
    CATALOGO_DIR
    / "anp_anuario_preinventario_refinado_secao_02.csv"
)

ARQ_INVENTARIO_FISICO = (
    CATALOGO_DIR
    / "anp_anuario_inventario_fisico_edicoes_secao_02.csv"
)

ARQ_COLUNAS = (
    CATALOGO_DIR
    / "anp_anuario_mapa_colunas_fisicas_candidatas_secao_02.csv"
)

ARQ_FAMILIAS = (
    CATALOGO_DIR
    / "anp_anuario_familias_fisicas_candidatas_secao_02.csv"
)

ARQ_PLANEJAMENTO_SERIES = (
    CATALOGO_DIR
    / "anp_anuario_planejamento_materializacao_series_secao_02.csv"
)

ARQ_RESUMO = (
    CATALOGO_DIR
    / "anp_anuario_resumo_inventario_fisico_secao_02.csv"
)

ARQ_QA = (
    CATALOGO_DIR
    / "anp_anuario_qa_inventario_fisico_secao_02.md"
)

ARQ_RELATORIO = (
    OUTPUT_DIR
    / "02h_f_a_inventario_fisico_secao_02.txt"
)

ARQ_LOG = (
    LOG_DIR
    / "bloco_02h_f_a_inventario_fisico_secao_02.log"
)

csv.field_size_limit(
    100 * 1024 * 1024
)

STATUS_FECHAMENTO_ESPERADO = (
    "APROVADO_FECHAMENTO_SEMANTICO_SECAO_02_"
    "PARA_PLANEJAMENTO_DA_MATERIALIZACAO"
)

STOPWORDS_HEADER = {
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
    "para",
    "por",
}

ALIASES_HEADER = {
    "anos": "ano",
    "bacias": "bacia",
    "campos": "campo",
    "estados": "estado",
    "municipios": "municipio",
    "paises": "pais",
    "produtos": "produto",
    "regioes": "regiao",
    "refinarias": "refinaria",
    "terminais": "terminal",
    "variaveis": "variavel",
    "valores": "valor",
    "volumes": "volume",
    "quantidades": "quantidade",
    "percentuais": "percentual",
    "concessionarios": "concessionario",
    "contratados": "contratado",
}

TOKENS_NOTA = {
    "nota",
    "notas",
    "fonte",
    "fontes",
    "observacao",
    "observacoes",
    "personalizar",
}

TOKENS_UNIDADE = {
    "unidade",
    "unidades",
    "medida",
}

TOKENS_VALOR = {
    "valor",
    "volume",
    "quantidade",
    "percentual",
    "preco",
    "receita",
    "dispendio",
    "producao",
    "importacao",
    "exportacao",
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
        r"(?<=[a-z])(?=[A-Z])",
        " ",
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


def normalizar_header(
    valor: str | None,
) -> str:
    tokens = []

    for token in normalizar_texto(
        valor
    ).split():
        token = ALIASES_HEADER.get(
            token,
            token,
        )

        if token in STOPWORDS_HEADER:
            continue

        tokens.append(
            token
        )

    return "_".join(
        tokens
    )


def tokens_header(
    valor: str | None,
) -> set[str]:
    return {
        token
        for token in normalizar_header(
            valor
        ).split("_")
        if token
    }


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
        return Decimal(
            texto
        )

    except InvalidOperation:
        return None


def ano_valido(
    valor: str | None,
) -> bool:
    texto = limpar(valor)

    if not re.fullmatch(
        r"(?:19|20)\d{2}",
        texto,
    ):
        return False

    ano = inteiro(texto)

    return 1900 <= ano <= 2100


def hash_curto(
    valor: str,
    tamanho: int = 16,
) -> str:
    return hashlib.sha256(
        valor.encode(
            "utf-8"
        )
    ).hexdigest()[:tamanho]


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
        conteudo.encode(
            "utf-8"
        )
    )

    temporario.replace(
        caminho
    )


def papel_coluna(
    nome_normalizado: str,
    tipo_inferido: str,
) -> str:
    tokens = set(
        nome_normalizado.split("_")
    )

    if tokens & TOKENS_NOTA:
        return "metadado_nota"

    if tokens & TOKENS_UNIDADE:
        return "metadado_unidade"

    if (
        tipo_inferido == "ano"
        or "ano" in tokens
    ):
        return "tempo"

    if tipo_inferido in {
        "numerico",
        "misto_numerico",
    }:
        return "medida"

    return "dimensao"


def inferir_tipo_coluna(
    nome_normalizado: str,
    preenchidos: int,
    numericos: int,
    anos: int,
) -> str:
    if preenchidos == 0:
        return "vazio"

    taxa_numerica = (
        numericos / preenchidos
    )

    taxa_ano = (
        anos / preenchidos
    )

    if (
        "ano" in nome_normalizado.split("_")
        and taxa_ano >= 0.70
    ):
        return "ano"

    if taxa_ano >= 0.95:
        return "ano"

    if taxa_numerica >= 0.95:
        return "numerico"

    if taxa_numerica >= 0.70:
        return "misto_numerico"

    return "texto"


def classificar_layout(
    tipo_objeto: str,
    colunas: list[dict[str, Any]],
) -> str:
    qtd_ano = sum(
        1
        for coluna in colunas
        if coluna["papel_candidato"] == "tempo"
    )

    qtd_medidas = sum(
        1
        for coluna in colunas
        if coluna["papel_candidato"] == "medida"
    )

    qtd_dimensoes = sum(
        1
        for coluna in colunas
        if coluna["papel_candidato"] == "dimensao"
    )

    qtd_headers_ano = sum(
        1
        for coluna in colunas
        if re.fullmatch(
            r"(?:19|20)\d{2}",
            coluna["nome_original"],
        )
    )

    headers = {
        coluna["nome_normalizado"]
        for coluna in colunas
    }

    possui_valor_generico = any(
        bool(
            set(
                header.split("_")
            )
            & TOKENS_VALOR
        )
        for header in headers
    )

    possui_variavel = any(
        "variavel"
        in header.split("_")
        for header in headers
    )

    if qtd_headers_ano >= 2:
        return "matriz_anos_em_colunas"

    if (
        qtd_ano >= 1
        and possui_variavel
        and possui_valor_generico
    ):
        return "longa_variavel_valor_ano"

    if (
        qtd_ano >= 1
        and qtd_medidas == 1
    ):
        return "longa_medida_unica"

    if (
        qtd_ano >= 1
        and qtd_medidas >= 2
    ):
        return "longa_multiplas_medidas"

    if (
        tipo_objeto == "quadro"
        and qtd_dimensoes >= 2
    ):
        return "cadastro_versionado"

    if (
        qtd_ano == 0
        and qtd_medidas == 0
    ):
        return "cadastro_snapshot"

    if (
        qtd_ano == 0
        and qtd_medidas >= 1
    ):
        return "tabular_por_edicao"

    return "estrutura_mista"


def modelo_materializacao_candidato(
    layouts: set[str],
) -> str:
    if not layouts:
        return "revisao_manual"

    if layouts <= {
        "longa_variavel_valor_ano",
        "longa_medida_unica",
        "longa_multiplas_medidas",
    }:
        return "modelo_longo_por_serie"

    if layouts == {
        "matriz_anos_em_colunas"
    }:
        return "despivotar_anos_para_modelo_longo"

    if layouts <= {
        "cadastro_versionado",
        "cadastro_snapshot",
    }:
        return "modelo_cadastral_versionado"

    if layouts == {
        "tabular_por_edicao"
    }:
        return "modelo_tabular_com_ano_edicao"

    return "modelo_especifico_por_serie"


def ler_perfil_fisico(
    row_inventario: dict[str, str],
) -> tuple[
    dict[str, Any],
    list[dict[str, Any]],
]:
    caminho = (
        DATASET_DIR
        / limpar(
            row_inventario.get(
                "arquivo_relativo"
            )
        )
    )

    if not caminho.exists():
        raise FileNotFoundError(
            str(caminho)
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
        estatisticas: list[dict[str, Any]] = []
        qtd_linhas = 0
        anos_observacao: set[str] = set()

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

                estatisticas = [
                    {
                        "preenchidos": 0,
                        "numericos": 0,
                        "anos": 0,
                        "distintos": set(),
                        "distintos_truncados": False,
                    }
                    for _ in header
                ]

                continue

            qtd_linhas += 1

            for indice in range(
                len(header)
            ):
                valor = (
                    limpar(row[indice])
                    if indice < len(row)
                    else ""
                )

                if not valor:
                    continue

                estatistica = (
                    estatisticas[indice]
                )

                estatistica[
                    "preenchidos"
                ] += 1

                if decimal_ou_none(
                    valor
                ) is not None:
                    estatistica[
                        "numericos"
                    ] += 1

                if ano_valido(valor):
                    estatistica[
                        "anos"
                    ] += 1

                    anos_observacao.add(
                        valor
                    )

                if (
                    len(
                        estatistica[
                            "distintos"
                        ]
                    )
                    < 2000
                ):
                    estatistica[
                        "distintos"
                    ].add(
                        normalizar_texto(
                            valor
                        )
                    )

                else:
                    estatistica[
                        "distintos_truncados"
                    ] = True

    colunas = []

    for indice, nome_original in enumerate(
        header
    ):
        nome_normalizado = normalizar_header(
            nome_original
        )

        estatistica = estatisticas[
            indice
        ]

        tipo = inferir_tipo_coluna(
            nome_normalizado,
            estatistica[
                "preenchidos"
            ],
            estatistica[
                "numericos"
            ],
            estatistica[
                "anos"
            ],
        )

        papel = papel_coluna(
            nome_normalizado,
            tipo,
        )

        colunas.append({
            "posicao_coluna": indice + 1,
            "nome_original": nome_original,
            "nome_normalizado": (
                nome_normalizado
                or f"coluna_{indice + 1}"
            ),
            "tipo_inferido": tipo,
            "papel_candidato": papel,
            "qtd_preenchidos": (
                estatistica[
                    "preenchidos"
                ]
            ),
            "qtd_distintos_observados": len(
                estatistica[
                    "distintos"
                ]
            ),
            "fl_distintos_truncados": (
                "1"
                if estatistica[
                    "distintos_truncados"
                ]
                else "0"
            ),
        })

    for coluna in colunas:
        if re.fullmatch(
            r"(?:19|20)\d{2}",
            coluna["nome_original"],
        ):
            anos_observacao.add(
                coluna[
                    "nome_original"
                ]
            )

    tipo_objeto = limpar(
        row_inventario.get(
            "tipo_objeto"
        )
    )

    layout = classificar_layout(
        tipo_objeto,
        colunas,
    )

    header_normalizado = [
        coluna[
            "nome_normalizado"
        ]
        for coluna in colunas
    ]

    vetor_tipos = [
        coluna[
            "tipo_inferido"
        ]
        for coluna in colunas
    ]

    vetor_papeis = [
        coluna[
            "papel_candidato"
        ]
        for coluna in colunas
    ]

    assinatura_exata = hash_curto(
        json.dumps(
            {
                "header": (
                    header_normalizado
                ),
                "tipos": vetor_tipos,
            },
            ensure_ascii=False,
            sort_keys=True,
        )
    )

    assinatura_estrutural = hash_curto(
        json.dumps(
            {
                "qtd_colunas": (
                    len(header)
                ),
                "tipos": vetor_tipos,
                "papeis": vetor_papeis,
                "layout": layout,
            },
            ensure_ascii=False,
            sort_keys=True,
        )
    )

    dimensoes = [
        coluna[
            "nome_normalizado"
        ]
        for coluna in colunas
        if coluna[
            "papel_candidato"
        ]
        == "dimensao"
    ]

    medidas = [
        coluna[
            "nome_normalizado"
        ]
        for coluna in colunas
        if coluna[
            "papel_candidato"
        ]
        == "medida"
    ]

    perfil = {
        "caminho": caminho,
        "qtd_linhas": qtd_linhas,
        "qtd_colunas": len(
            header
        ),
        "header_original": header,
        "header_normalizado": (
            header_normalizado
        ),
        "vetor_tipos": vetor_tipos,
        "vetor_papeis": vetor_papeis,
        "layout": layout,
        "assinatura_exata": (
            assinatura_exata
        ),
        "assinatura_estrutural": (
            assinatura_estrutural
        ),
        "dimensoes": dimensoes,
        "medidas": medidas,
        "anos_observacao": sorted(
            anos_observacao,
            key=inteiro,
        ),
    }

    return perfil, colunas


def main() -> None:
    CATALOGO_DIR.mkdir(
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
        ARQ_RESUMO_FECHAMENTO,
        ARQ_SERIES,
        ARQ_EPISODIOS,
        ARQ_MAPA_EDICOES,
        ARQ_MAPA_SERIES,
        ARQ_INVENTARIO,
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

    resumo_fechamento = ler_csv_catalogo(
        ARQ_RESUMO_FECHAMENTO
    )

    series = ler_csv_catalogo(
        ARQ_SERIES
    )

    episodios = ler_csv_catalogo(
        ARQ_EPISODIOS
    )

    mapa_edicoes = ler_csv_catalogo(
        ARQ_MAPA_EDICOES
    )

    mapa_series = ler_csv_catalogo(
        ARQ_MAPA_SERIES
    )

    inventario = ler_csv_catalogo(
        ARQ_INVENTARIO
    )

    erros: list[str] = []

    status_fechamento = (
        limpar(
            resumo_fechamento[0].get(
                "status"
            )
        )
        if resumo_fechamento
        else ""
    )

    if (
        status_fechamento
        != STATUS_FECHAMENTO_ESPERADO
    ):
        erros.append(
            "fechamento_semantico_nao_aprovado:"
            + status_fechamento
        )

    serie_por_episodio = {
        limpar(
            row.get(
                "id_episodio_final"
            )
        ): limpar(
            row.get(
                "id_serie_semantica"
            )
        )
        for row in mapa_series
    }

    inventario_por_codigo_ano = {
        (
            limpar(
                row.get(
                    "codigo_recurso_refinado"
                )
            ),
            limpar(
                row.get(
                    "ano_anuario"
                )
            ),
        ): row
        for row in inventario
        if limpar(
            row.get("extensao")
        ).casefold()
        == "csv"
    }

    inventario_fisico = []
    mapa_colunas = []

    for indice, edicao in enumerate(
        mapa_edicoes,
        start=1,
    ):
        codigo = limpar(
            edicao.get(
                "codigo_recurso_refinado"
            )
        )

        ano = limpar(
            edicao.get(
                "ano_anuario"
            )
        )

        episodio = limpar(
            edicao.get(
                "id_episodio_final"
            )
        )

        serie = serie_por_episodio.get(
            episodio,
            "",
        )

        if not serie:
            erros.append(
                "serie_ausente_para_episodio:"
                + episodio
            )

        row_inventario = (
            inventario_por_codigo_ano.get(
                (
                    codigo,
                    ano,
                )
            )
        )

        if row_inventario is None:
            erros.append(
                "inventario_ausente:"
                f"{codigo}:{ano}"
            )

            continue

        try:
            perfil, colunas = (
                ler_perfil_fisico(
                    row_inventario
                )
            )

        except Exception as exc:
            erros.append(
                "erro_leitura_fisica:"
                f"{codigo}:{ano}:"
                f"{type(exc).__name__}:"
                f"{exc}"
            )

            continue

        registro_edicao = {
            "id_serie_semantica": serie,
            "id_episodio_final": episodio,
            "codigo_recurso_refinado": (
                codigo
            ),
            "ano_anuario": ano,
            "tipo_objeto": limpar(
                row_inventario.get(
                    "tipo_objeto"
                )
            ),
            "arquivo_relativo": limpar(
                row_inventario.get(
                    "arquivo_relativo"
                )
            ),
            "encoding": limpar(
                row_inventario.get(
                    "encoding"
                )
            ),
            "delimitador": limpar(
                row_inventario.get(
                    "delimitador"
                )
            ),
            "qtd_linhas_dados": str(
                perfil[
                    "qtd_linhas"
                ]
            ),
            "qtd_colunas": str(
                perfil[
                    "qtd_colunas"
                ]
            ),
            "header_original_json": (
                json.dumps(
                    perfil[
                        "header_original"
                    ],
                    ensure_ascii=False,
                )
            ),
            "header_normalizado_json": (
                json.dumps(
                    perfil[
                        "header_normalizado"
                    ],
                    ensure_ascii=False,
                )
            ),
            "vetor_tipos_json": (
                json.dumps(
                    perfil[
                        "vetor_tipos"
                    ],
                    ensure_ascii=False,
                )
            ),
            "vetor_papeis_json": (
                json.dumps(
                    perfil[
                        "vetor_papeis"
                    ],
                    ensure_ascii=False,
                )
            ),
            "dimensoes_candidatas": (
                "|".join(
                    perfil[
                        "dimensoes"
                    ]
                )
            ),
            "medidas_candidatas": (
                "|".join(
                    perfil[
                        "medidas"
                    ]
                )
            ),
            "anos_observacao_detectados": (
                "|".join(
                    perfil[
                        "anos_observacao"
                    ]
                )
            ),
            "qtd_anos_observacao_detectados": str(
                len(
                    perfil[
                        "anos_observacao"
                    ]
                )
            ),
            "layout_fisico_candidato": (
                perfil["layout"]
            ),
            "assinatura_fisica_exata": (
                perfil[
                    "assinatura_exata"
                ]
            ),
            "assinatura_estrutural": (
                perfil[
                    "assinatura_estrutural"
                ]
            ),
            "status_analise": (
                "inventariado_sem_transformacao"
            ),
        }

        inventario_fisico.append(
            registro_edicao
        )

        for coluna in colunas:
            mapa_colunas.append({
                "id_serie_semantica": (
                    serie
                ),
                "id_episodio_final": (
                    episodio
                ),
                "codigo_recurso_refinado": (
                    codigo
                ),
                "ano_anuario": ano,
                "assinatura_fisica_exata": (
                    perfil[
                        "assinatura_exata"
                    ]
                ),
                "posicao_coluna": str(
                    coluna[
                        "posicao_coluna"
                    ]
                ),
                "nome_coluna_original": (
                    coluna[
                        "nome_original"
                    ]
                ),
                "nome_coluna_normalizado": (
                    coluna[
                        "nome_normalizado"
                    ]
                ),
                "tipo_inferido": (
                    coluna[
                        "tipo_inferido"
                    ]
                ),
                "papel_candidato": (
                    coluna[
                        "papel_candidato"
                    ]
                ),
                "qtd_preenchidos": str(
                    coluna[
                        "qtd_preenchidos"
                    ]
                ),
                "qtd_distintos_observados": str(
                    coluna[
                        "qtd_distintos_observados"
                    ]
                ),
                "fl_distintos_truncados": (
                    coluna[
                        "fl_distintos_truncados"
                    ]
                ),
                "status_semantico": (
                    "candidato_nao_aprovado"
                ),
            })

        print(
            f"[PROGRESSO] "
            f"{indice}/{len(mapa_edicoes)} | "
            f"{serie} | "
            f"{codigo}/{ano} | "
            f"{perfil['layout']}"
        )

    # ---------------------------------------------------------------
    # Famílias estruturais
    # ---------------------------------------------------------------

    edicoes_por_familia: dict[
        str,
        list[dict[str, str]],
    ] = defaultdict(list)

    for row in inventario_fisico:
        edicoes_por_familia[
            row[
                "assinatura_estrutural"
            ]
        ].append(row)

    familias = []

    for indice, (
        assinatura,
        edicoes,
    ) in enumerate(
        sorted(
            edicoes_por_familia.items(),
            key=lambda item: (
                -len(item[1]),
                item[0],
            ),
        ),
        start=1,
    ):
        ids_series = sorted({
            row[
                "id_serie_semantica"
            ]
            for row in edicoes
        })

        codigos = sorted({
            row[
                "codigo_recurso_refinado"
            ]
            for row in edicoes
        })

        anos = sorted(
            {
                row["ano_anuario"]
                for row in edicoes
            },
            key=inteiro,
        )

        layouts = sorted({
            row[
                "layout_fisico_candidato"
            ]
            for row in edicoes
        })

        assinaturas_exatas = sorted({
            row[
                "assinatura_fisica_exata"
            ]
            for row in edicoes
        })

        familias.append({
            "id_familia_fisica_candidata": (
                f"familia_fisica_secao_02_"
                f"{indice:03d}"
            ),
            "assinatura_estrutural": (
                assinatura
            ),
            "qtd_edicoes": str(
                len(edicoes)
            ),
            "qtd_series_semanticas": str(
                len(ids_series)
            ),
            "qtd_codigos_editoriais": str(
                len(codigos)
            ),
            "qtd_assinaturas_exatas": str(
                len(
                    assinaturas_exatas
                )
            ),
            "primeiro_ano_edicao": (
                anos[0]
                if anos
                else ""
            ),
            "ultimo_ano_edicao": (
                anos[-1]
                if anos
                else ""
            ),
            "layouts": "|".join(
                layouts
            ),
            "series_semanticas": "|".join(
                ids_series
            ),
            "codigos_editoriais": "|".join(
                codigos
            ),
            "assinaturas_exatas": "|".join(
                assinaturas_exatas
            ),
            "interpretacao": (
                "familia_estrutural_reutilizavel_"
                "nao_implica_uniao_semantica"
            ),
            "status_decisao": (
                "candidato_nao_aprovado"
            ),
        })

    # ---------------------------------------------------------------
    # Planejamento por série
    # ---------------------------------------------------------------

    edicoes_por_serie: dict[
        str,
        list[dict[str, str]],
    ] = defaultdict(list)

    for row in inventario_fisico:
        edicoes_por_serie[
            row[
                "id_serie_semantica"
            ]
        ].append(row)

    planejamento_series = []

    for serie_catalogo in series:
        serie_id = limpar(
            serie_catalogo.get(
                "id_serie_semantica"
            )
        )

        edicoes = edicoes_por_serie.get(
            serie_id,
            [],
        )

        if not edicoes:
            erros.append(
                "serie_sem_edicoes:"
                + serie_id
            )

            continue

        episodios_serie = {
            row[
                "id_episodio_final"
            ]
            for row in edicoes
        }

        codigos = sorted({
            row[
                "codigo_recurso_refinado"
            ]
            for row in edicoes
        })

        anos_edicao = sorted(
            {
                row["ano_anuario"]
                for row in edicoes
            },
            key=inteiro,
        )

        layouts = {
            row[
                "layout_fisico_candidato"
            ]
            for row in edicoes
        }

        assinaturas_exatas = {
            row[
                "assinatura_fisica_exata"
            ]
            for row in edicoes
        }

        assinaturas_estruturais = {
            row[
                "assinatura_estrutural"
            ]
            for row in edicoes
        }

        qtd_colunas = [
            inteiro(
                row[
                    "qtd_colunas"
                ]
            )
            for row in edicoes
        ]

        total_linhas = sum(
            inteiro(
                row[
                    "qtd_linhas_dados"
                ]
            )
            for row in edicoes
        )

        dimensoes_por_edicao = []

        medidas_por_edicao = []

        anos_observacao_contagem: Counter[
            str
        ] = Counter()

        for row in edicoes:
            dimensoes = {
                item
                for item in row[
                    "dimensoes_candidatas"
                ].split("|")
                if item
            }

            medidas = {
                item
                for item in row[
                    "medidas_candidatas"
                ].split("|")
                if item
            }

            dimensoes_por_edicao.append(
                dimensoes
            )

            medidas_por_edicao.append(
                medidas
            )

            anos_observacao = {
                ano
                for ano in row[
                    "anos_observacao_detectados"
                ].split("|")
                if ano
            }

            anos_observacao_contagem.update(
                anos_observacao
            )

        dimensoes_comuns = (
            set.intersection(
                *dimensoes_por_edicao
            )
            if dimensoes_por_edicao
            else set()
        )

        dimensoes_uniao = (
            set.union(
                *dimensoes_por_edicao
            )
            if dimensoes_por_edicao
            else set()
        )

        medidas_comuns = (
            set.intersection(
                *medidas_por_edicao
            )
            if medidas_por_edicao
            else set()
        )

        medidas_uniao = (
            set.union(
                *medidas_por_edicao
            )
            if medidas_por_edicao
            else set()
        )

        anos_repetidos = sorted(
            [
                ano
                for ano, quantidade
                in anos_observacao_contagem.items()
                if quantidade > 1
            ],
            key=inteiro,
        )

        fl_revisoes_potenciais = bool(
            anos_repetidos
        )

        amplitude_colunas = (
            max(qtd_colunas)
            - min(qtd_colunas)
            if qtd_colunas
            else 0
        )

        if (
            len(layouts) > 1
            or len(
                assinaturas_estruturais
            ) > 3
            or len(
                assinaturas_exatas
            ) > 5
            or amplitude_colunas >= 4
        ):
            complexidade = "alta"
            lote = (
                "lote_3_alta_complexidade"
            )

        elif (
            len(
                assinaturas_exatas
            ) > 1
            or amplitude_colunas > 0
            or fl_revisoes_potenciais
        ):
            complexidade = "media"
            lote = (
                "lote_2_media_complexidade"
            )

        else:
            complexidade = "baixa"
            lote = (
                "lote_1_baixa_complexidade"
            )

        modelo = (
            modelo_materializacao_candidato(
                layouts
            )
        )

        chave_candidata = sorted(
            dimensoes_comuns
        )

        if any(
            "ano"
            in row[
                "vetor_papeis_json"
            ]
            or "tempo"
            in row[
                "vetor_papeis_json"
            ]
            for row in edicoes
        ):
            chave_candidata.append(
                "ano_observacao"
            )

        planejamento_series.append({
            "id_serie_semantica": (
                serie_id
            ),
            "qtd_episodios": str(
                len(
                    episodios_serie
                )
            ),
            "qtd_edicoes_csv": str(
                len(edicoes)
            ),
            "qtd_codigos_editoriais": str(
                len(codigos)
            ),
            "primeiro_ano_edicao": (
                anos_edicao[0]
                if anos_edicao
                else ""
            ),
            "ultimo_ano_edicao": (
                anos_edicao[-1]
                if anos_edicao
                else ""
            ),
            "total_linhas_origem": str(
                total_linhas
            ),
            "min_colunas": str(
                min(qtd_colunas)
                if qtd_colunas
                else 0
            ),
            "max_colunas": str(
                max(qtd_colunas)
                if qtd_colunas
                else 0
            ),
            "qtd_layouts": str(
                len(layouts)
            ),
            "layouts": "|".join(
                sorted(layouts)
            ),
            "qtd_assinaturas_exatas": str(
                len(
                    assinaturas_exatas
                )
            ),
            "qtd_assinaturas_estruturais": str(
                len(
                    assinaturas_estruturais
                )
            ),
            "codigos_editoriais": "|".join(
                codigos
            ),
            "dimensoes_comuns_candidatas": (
                "|".join(
                    sorted(
                        dimensoes_comuns
                    )
                )
            ),
            "dimensoes_uniao": (
                "|".join(
                    sorted(
                        dimensoes_uniao
                    )
                )
            ),
            "medidas_comuns_candidatas": (
                "|".join(
                    sorted(
                        medidas_comuns
                    )
                )
            ),
            "medidas_uniao": (
                "|".join(
                    sorted(
                        medidas_uniao
                    )
                )
            ),
            "chave_observacao_candidata": (
                "|".join(
                    chave_candidata
                )
            ),
            "qtd_anos_observacao_repetidos": str(
                len(
                    anos_repetidos
                )
            ),
            "anos_observacao_repetidos": (
                "|".join(
                    anos_repetidos
                )
            ),
            "fl_revisoes_potenciais": (
                "1"
                if fl_revisoes_potenciais
                else "0"
            ),
            "modelo_materializacao_candidato": (
                modelo
            ),
            "complexidade_fisica": (
                complexidade
            ),
            "lote_recomendado": (
                lote
            ),
            "status_planejamento": (
                "candidato_aguarda_modelagem_fisica"
            ),
        })

    # ---------------------------------------------------------------
    # Escrita
    # ---------------------------------------------------------------

    campos_inventario = [
        "id_serie_semantica",
        "id_episodio_final",
        "codigo_recurso_refinado",
        "ano_anuario",
        "tipo_objeto",
        "arquivo_relativo",
        "encoding",
        "delimitador",
        "qtd_linhas_dados",
        "qtd_colunas",
        "header_original_json",
        "header_normalizado_json",
        "vetor_tipos_json",
        "vetor_papeis_json",
        "dimensoes_candidatas",
        "medidas_candidatas",
        "anos_observacao_detectados",
        "qtd_anos_observacao_detectados",
        "layout_fisico_candidato",
        "assinatura_fisica_exata",
        "assinatura_estrutural",
        "status_analise",
    ]

    campos_colunas = [
        "id_serie_semantica",
        "id_episodio_final",
        "codigo_recurso_refinado",
        "ano_anuario",
        "assinatura_fisica_exata",
        "posicao_coluna",
        "nome_coluna_original",
        "nome_coluna_normalizado",
        "tipo_inferido",
        "papel_candidato",
        "qtd_preenchidos",
        "qtd_distintos_observados",
        "fl_distintos_truncados",
        "status_semantico",
    ]

    campos_familias = [
        "id_familia_fisica_candidata",
        "assinatura_estrutural",
        "qtd_edicoes",
        "qtd_series_semanticas",
        "qtd_codigos_editoriais",
        "qtd_assinaturas_exatas",
        "primeiro_ano_edicao",
        "ultimo_ano_edicao",
        "layouts",
        "series_semanticas",
        "codigos_editoriais",
        "assinaturas_exatas",
        "interpretacao",
        "status_decisao",
    ]

    campos_planejamento = [
        "id_serie_semantica",
        "qtd_episodios",
        "qtd_edicoes_csv",
        "qtd_codigos_editoriais",
        "primeiro_ano_edicao",
        "ultimo_ano_edicao",
        "total_linhas_origem",
        "min_colunas",
        "max_colunas",
        "qtd_layouts",
        "layouts",
        "qtd_assinaturas_exatas",
        "qtd_assinaturas_estruturais",
        "codigos_editoriais",
        "dimensoes_comuns_candidatas",
        "dimensoes_uniao",
        "medidas_comuns_candidatas",
        "medidas_uniao",
        "chave_observacao_candidata",
        "qtd_anos_observacao_repetidos",
        "anos_observacao_repetidos",
        "fl_revisoes_potenciais",
        "modelo_materializacao_candidato",
        "complexidade_fisica",
        "lote_recomendado",
        "status_planejamento",
    ]

    escrever_csv_atomico(
        ARQ_INVENTARIO_FISICO,
        inventario_fisico,
        campos_inventario,
    )

    escrever_csv_atomico(
        ARQ_COLUNAS,
        mapa_colunas,
        campos_colunas,
    )

    escrever_csv_atomico(
        ARQ_FAMILIAS,
        familias,
        campos_familias,
    )

    escrever_csv_atomico(
        ARQ_PLANEJAMENTO_SERIES,
        planejamento_series,
        campos_planejamento,
    )

    # ---------------------------------------------------------------
    # QA
    # ---------------------------------------------------------------

    contagem_layouts = Counter(
        row[
            "layout_fisico_candidato"
        ]
        for row in inventario_fisico
    )

    contagem_modelos = Counter(
        row[
            "modelo_materializacao_candidato"
        ]
        for row in planejamento_series
    )

    contagem_complexidade = Counter(
        row[
            "complexidade_fisica"
        ]
        for row in planejamento_series
    )

    qtd_series_revisoes = sum(
        1
        for row in planejamento_series
        if row[
            "fl_revisoes_potenciais"
        ]
        == "1"
    )

    criterios = {
        "fechamento_semantico_aprovado": (
            status_fechamento
            == STATUS_FECHAMENTO_ESPERADO
        ),
        "121_series_recebidas": (
            len(series) == 121
        ),
        "160_episodios_recebidos": (
            len(episodios) == 160
        ),
        "512_edicoes_recebidas": (
            len(mapa_edicoes) == 512
        ),
        "512_edicoes_inventariadas": (
            len(inventario_fisico)
            == 512
        ),
        "121_series_planejadas": (
            len(planejamento_series)
            == 121
        ),
        "todas_as_edicoes_com_serie": (
            all(
                row[
                    "id_serie_semantica"
                ]
                for row in inventario_fisico
            )
        ),
        "nenhum_arquivo_transformado": True,
        "nenhum_erro": (
            len(erros) == 0
        ),
    }

    status = (
        "APROVADO_INVENTARIO_FISICO_ORIENTADO_PELAS_"
        "SERIES_PARA_MODELAGEM_DA_MATERIALIZACAO_SECAO_02"
        if all(
            criterios.values()
        )
        else "REVISAR_INVENTARIO_FISICO_SECAO_02"
    )

    resumo = [{
        "qtd_series_semanticas": str(
            len(series)
        ),
        "qtd_episodios_semanticos": str(
            len(episodios)
        ),
        "qtd_edicoes_csv": str(
            len(mapa_edicoes)
        ),
        "qtd_edicoes_inventariadas": str(
            len(inventario_fisico)
        ),
        "qtd_colunas_inventariadas": str(
            len(mapa_colunas)
        ),
        "qtd_assinaturas_fisicas_exatas": str(
            len({
                row[
                    "assinatura_fisica_exata"
                ]
                for row in inventario_fisico
            })
        ),
        "qtd_familias_fisicas_candidatas": str(
            len(familias)
        ),
        "qtd_series_com_revisoes_potenciais": str(
            qtd_series_revisoes
        ),
        "layouts_json": json.dumps(
            dict(
                sorted(
                    contagem_layouts.items()
                )
            ),
            ensure_ascii=False,
        ),
        "modelos_json": json.dumps(
            dict(
                sorted(
                    contagem_modelos.items()
                )
            ),
            ensure_ascii=False,
        ),
        "complexidade_json": json.dumps(
            dict(
                sorted(
                    contagem_complexidade.items()
                )
            ),
            ensure_ascii=False,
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
        "# Inventário Físico Orientado pelas Séries — Seção 2",
        "",
        f"Data UTC: {agora_utc()}",
        "",
        f"Status: **{status}**",
        "",
        "## Resultado",
        "",
        (
            f"- Séries semânticas analisadas: "
            f"{len(series)}"
        ),
        (
            f"- Episódios semânticos recebidos: "
            f"{len(episodios)}"
        ),
        (
            f"- Edições CSV inventariadas: "
            f"{len(inventario_fisico)}"
        ),
        (
            f"- Colunas físicas inventariadas: "
            f"{len(mapa_colunas)}"
        ),
        (
            f"- Assinaturas físicas exatas: "
            f"{len({row['assinatura_fisica_exata'] for row in inventario_fisico})}"
        ),
        (
            f"- Famílias físicas candidatas: "
            f"{len(familias)}"
        ),
        (
            f"- Séries com revisões potenciais: "
            f"{qtd_series_revisoes}"
        ),
        f"- Erros: {len(erros)}",
        "",
        "## Interpretação",
        "",
        (
            "As famílias físicas representam estruturas "
            "reutilizáveis de transformação."
        ),
        (
            "Pertencer à mesma família física não implica que "
            "duas séries devam ser unidas semanticamente."
        ),
        (
            "As dimensões, medidas e chaves produzidas neste "
            "bloco ainda são candidatas."
        ),
        (
            "Nenhum CSV de origem foi modificado ou materializado."
        ),
        "",
        "## Layouts encontrados",
        "",
    ]

    for nome, quantidade in sorted(
        contagem_layouts.items()
    ):
        linhas_qa.append(
            f"- {nome}: {quantidade}"
        )

    linhas_qa.extend([
        "",
        "## Modelos candidatos por série",
        "",
    ])

    for nome, quantidade in sorted(
        contagem_modelos.items()
    ):
        linhas_qa.append(
            f"- {nome}: {quantidade}"
        )

    linhas_qa.extend([
        "",
        "## Complexidade física",
        "",
    ])

    for nome, quantidade in sorted(
        contagem_complexidade.items()
    ):
        linhas_qa.append(
            f"- {nome}: {quantidade}"
        )

    linhas_qa.extend([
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
        "\n".join(
            linhas_qa
        ),
    )

    # ---------------------------------------------------------------
    # Relatório
    # ---------------------------------------------------------------

    relatorio = [
        "BLOCO 02H-F-A — INVENTÁRIO FÍSICO ORIENTADO PELAS SÉRIES",
        "=" * 104,
        f"Data UTC: {agora_utc()}",
        f"Status: {status}",
        "",
        f"Séries semânticas: {len(series)}",
        f"Episódios: {len(episodios)}",
        f"Edições inventariadas: {len(inventario_fisico)}",
        f"Colunas inventariadas: {len(mapa_colunas)}",
        f"Famílias físicas candidatas: {len(familias)}",
        f"Séries com revisões potenciais: {qtd_series_revisoes}",
        f"Erros: {len(erros)}",
        "",
        "LAYOUTS DAS EDIÇÕES",
        "=" * 104,
    ]

    for nome, quantidade in sorted(
        contagem_layouts.items()
    ):
        relatorio.append(
            f"{nome}: {quantidade}"
        )

    relatorio.extend([
        "",
        "MODELOS CANDIDATOS DAS SÉRIES",
        "=" * 104,
    ])

    for nome, quantidade in sorted(
        contagem_modelos.items()
    ):
        relatorio.append(
            f"{nome}: {quantidade}"
        )

    relatorio.extend([
        "",
        "COMPLEXIDADE DAS SÉRIES",
        "=" * 104,
    ])

    for nome, quantidade in sorted(
        contagem_complexidade.items()
    ):
        relatorio.append(
            f"{nome}: {quantidade}"
        )

    relatorio.extend([
        "",
        "PLANEJAMENTO POR SÉRIE",
        "=" * 104,
    ])

    for row in sorted(
        planejamento_series,
        key=lambda item: (
            item[
                "lote_recomendado"
            ],
            -inteiro(
                item[
                    "total_linhas_origem"
                ]
            ),
            item[
                "id_serie_semantica"
            ],
        ),
    ):
        relatorio.extend([
            "",
            (
                f"{row['id_serie_semantica']} | "
                f"{row['complexidade_fisica']} | "
                f"{row['lote_recomendado']}"
            ),
            (
                f"  edições={row['qtd_edicoes_csv']} | "
                f"episódios={row['qtd_episodios']} | "
                f"linhas={row['total_linhas_origem']}"
            ),
            (
                f"  modelo={row['modelo_materializacao_candidato']}"
            ),
            (
                f"  layouts={row['layouts']}"
            ),
            (
                f"  assinaturas exatas="
                f"{row['qtd_assinaturas_exatas']} | "
                f"estruturais="
                f"{row['qtd_assinaturas_estruturais']}"
            ),
            (
                f"  dimensões comuns="
                f"{row['dimensoes_comuns_candidatas'] or '-'}"
            ),
            (
                f"  medidas comuns="
                f"{row['medidas_comuns_candidatas'] or '-'}"
            ),
            (
                f"  chave candidata="
                f"{row['chave_observacao_candidata'] or '-'}"
            ),
            (
                f"  revisões potenciais="
                f"{row['fl_revisoes_potenciais']} | "
                f"anos repetidos="
                f"{row['qtd_anos_observacao_repetidos']}"
            ),
        ])

    if erros:
        relatorio.extend([
            "",
            "ERROS",
            "=" * 104,
        ])

        relatorio.extend(
            erros
        )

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
            f"series={len(series)} | "
            f"episodios={len(episodios)} | "
            f"edicoes={len(inventario_fisico)} | "
            f"colunas={len(mapa_colunas)} | "
            f"familias={len(familias)} | "
            f"revisoes={qtd_series_revisoes} | "
            f"erros={len(erros)} | "
            f"status={status}\n"
        )

    print()
    print(
        "[OK] Inventario fisico processado."
    )
    print(
        f"[OK] Series: {len(series)}"
    )
    print(
        f"[OK] Episodios: "
        f"{len(episodios)}"
    )
    print(
        f"[OK] Edicoes inventariadas: "
        f"{len(inventario_fisico)}"
    )
    print(
        f"[OK] Colunas inventariadas: "
        f"{len(mapa_colunas)}"
    )
    print(
        f"[OK] Familias fisicas: "
        f"{len(familias)}"
    )
    print(
        f"[OK] Series com revisoes potenciais: "
        f"{qtd_series_revisoes}"
    )
    print(
        f"[OK] Erros: {len(erros)}"
    )
    print(
        f"[OK] Status: {status}"
    )
    print(
        f"[OK] Inventario: "
        f"{ARQ_INVENTARIO_FISICO}"
    )
    print(
        f"[OK] Planejamento: "
        f"{ARQ_PLANEJAMENTO_SERIES}"
    )
    print(
        f"[OK] Familias: "
        f"{ARQ_FAMILIAS}"
    )
    print(
        f"[OK] QA: {ARQ_QA}"
    )
    print(
        f"[OK] Relatorio: "
        f"{ARQ_RELATORIO}"
    )


if __name__ == "__main__":
    main()
