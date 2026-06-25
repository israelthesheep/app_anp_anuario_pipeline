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

ARQ_RESUMO_MODELAGEM = (
    CATALOGO_DIR
    / "anp_anuario_resumo_modelagem_fisica_secao_02.csv"
)

ARQ_PILOTOS = (
    CATALOGO_DIR
    / "anp_anuario_selecao_pilotos_materializacao_secao_02.csv"
)

ARQ_MAPA_MODELOS = (
    CATALOGO_DIR
    / "anp_anuario_mapa_series_modelos_fisicos_secao_02.csv"
)

ARQ_INVENTARIO = (
    CATALOGO_DIR
    / "anp_anuario_inventario_fisico_edicoes_secao_02.csv"
)

ARQ_COLUNAS = (
    CATALOGO_DIR
    / "anp_anuario_dossie_colunas_pilotos_secao_02.csv"
)

ARQ_TESTES_CHAVES = (
    CATALOGO_DIR
    / "anp_anuario_testes_chaves_pilotos_secao_02.csv"
)

ARQ_REVISOES = (
    CATALOGO_DIR
    / "anp_anuario_testes_revisoes_pilotos_secao_02.csv"
)

ARQ_ESPECIFICACOES = (
    CATALOGO_DIR
    / "anp_anuario_especificacoes_candidatas_pilotos_secao_02.csv"
)

ARQ_AMOSTRAS = (
    CATALOGO_DIR
    / "anp_anuario_amostras_linhas_pilotos_secao_02.jsonl"
)

ARQ_RESUMO = (
    CATALOGO_DIR
    / "anp_anuario_resumo_dossie_pilotos_secao_02.csv"
)

ARQ_QA = (
    CATALOGO_DIR
    / "anp_anuario_qa_dossie_pilotos_secao_02.md"
)

ARQ_RELATORIO = (
    OUTPUT_DIR
    / "02h_f_c_dossie_tecnico_pilotos_secao_02.txt"
)

ARQ_LOG = (
    LOG_DIR
    / "bloco_02h_f_c_dossie_tecnico_pilotos_secao_02.log"
)

STATUS_MODELAGEM_ESPERADO = (
    "APROVADO_MODELOS_FISICOS_CANONICOS_E_PILOTOS_"
    "PARA_ESPECIFICACAO_DE_TRANSFORMACAO_SECAO_02"
)

csv.field_size_limit(
    100 * 1024 * 1024
)

ALIASES_TOKEN = {
    "anos": "ano",
    "campos": "campo",
    "estados": "estado",
    "grandes": "grande",
    "investimentos": "investimento",
    "obrigacoes": "obrigacao",
    "produtos": "produto",
    "quantidades": "quantidade",
    "quantiade": "quantidade",
    "qtde": "quantidade",
    "qtd": "quantidade",
    "refinarias": "refinaria",
    "pertroleo": "petroleo",
    "percentuais": "percentual",
    "valores": "valor",
    "volumes": "volume",
}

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
    "para",
    "por",
}

PILOT_SPECS = {
    "serie_semantica_secao_02_086": {
        "modelo": "observacao_longa_versionada",
        "dimensoes": {
            "campo": [
                {
                    "required": {
                        "campo",
                    },
                    "forbidden": set(),
                },
            ],
        },
        "tempo": {
            "ano_observacao": [
                {
                    "required": {
                        "ano",
                    },
                    "forbidden": set(),
                },
            ],
        },
        "medidas": {
            "obrigacao_investimentos_pdi": [
                {
                    "required": {
                        "obrigacao",
                        "investimento",
                    },
                    "forbidden": set(),
                },
            ],
        },
    },
    "serie_semantica_secao_02_099": {
        "modelo": "observacao_longa_versionada",
        "dimensoes": {
            "produto_obtido": [
                {
                    "required": {
                        "produto",
                        "obtido",
                    },
                    "forbidden": {
                        "tipo",
                    },
                },
            ],
            "tipo_produto_obtido": [
                {
                    "required": {
                        "tipo",
                        "produto",
                        "obtido",
                    },
                    "forbidden": set(),
                },
            ],
        },
        "tempo": {
            "ano_observacao": [
                {
                    "required": {
                        "ano",
                    },
                    "forbidden": set(),
                },
            ],
        },
        "medidas": {
            "quantidade_obtida": [
                {
                    "required": {
                        "quantidade",
                        "obtida",
                    },
                    "forbidden": set(),
                },
                {
                    "required": {
                        "quantidade",
                    },
                    "forbidden": {
                        "xisto",
                    },
                },
            ],
            "xisto_bruto_processado": [
                {
                    "required": {
                        "xisto",
                        "processado",
                    },
                    "forbidden": set(),
                },
            ],
        },
    },
    "serie_semantica_secao_02_090": {
        "modelo": "snapshot_tabular_versionado",
        "dimensoes": {
            "origem": [
                {
                    "required": {
                        "origem",
                    },
                    "forbidden": set(),
                },
            ],
            "refinaria_uf": [
                {
                    "required": {
                        "refinaria",
                        "uf",
                    },
                    "forbidden": set(),
                },
                {
                    "required": {
                        "refinaria",
                    },
                    "forbidden": {
                        "volume",
                        "carga",
                    },
                },
            ],
        },
        "tempo": {},
        "medidas": {
            "volume_carga_processada": [
                {
                    "required": {
                        "volume",
                        "carga",
                    },
                    "forbidden": set(),
                },
                {
                    "required": {
                        "carga",
                        "processada",
                    },
                    "forbidden": set(),
                },
            ],
        },
    },
    "serie_semantica_secao_02_002": {
        "modelo": "cadastro_versionado",
        "dimensoes": {
            "campo": [
                {
                    "required": {
                        "campo",
                    },
                    "forbidden": set(),
                },
            ],
            "estado": [
                {
                    "required": {
                        "estado",
                    },
                    "forbidden": set(),
                },
                {
                    "required": {
                        "uf",
                    },
                    "forbidden": set(),
                },
            ],
        },
        "tempo": {},
        "medidas": {
            "percentual_participacao": [
                {
                    "required": {
                        "percentual",
                    },
                    "forbidden": set(),
                },
                {
                    "required": {
                        "participacao",
                    },
                    "forbidden": set(),
                },
            ],
        },
    },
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


def normalizar_nome(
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

    tokens = []

    for token in texto.split():
        token = ALIASES_TOKEN.get(
            token,
            token,
        )

        if token in STOPWORDS:
            continue

        tokens.append(
            token
        )

    return "_".join(tokens)


def tokens_nome(
    valor: str | None,
) -> set[str]:
    return {
        token
        for token in normalizar_nome(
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
        return Decimal(texto)

    except InvalidOperation:
        return None


def ano_valido(
    valor: str | None,
) -> bool:
    return bool(
        re.fullmatch(
            r"(?:19|20)\d{2}",
            limpar(valor),
        )
    )


def valor_normalizado(
    valor: str | None,
) -> str:
    numero = decimal_ou_none(valor)

    if numero is not None:
        return format(
            numero.normalize(),
            "f",
        )

    return normalizar_nome(valor)


def hash_texto(
    valor: str,
) -> str:
    return hashlib.sha256(
        valor.encode(
            "utf-8"
        )
    ).hexdigest()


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


def escrever_jsonl_atomico(
    caminho: Path,
    registros: list[dict[str, Any]],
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
        encoding="utf-8",
        newline="\n",
    ) as arquivo:
        for registro in registros:
            arquivo.write(
                json.dumps(
                    registro,
                    ensure_ascii=False,
                )
                + "\n"
            )

    temporario.replace(caminho)


def ler_fonte(
    row_inventario: dict[str, str],
) -> tuple[list[str], list[list[str]]]:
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
                limpar(valor)
                for valor in row
            ])

    return header, rows


def valor_indice(
    row: list[str],
    indice: int,
) -> str:
    if indice >= len(row):
        return ""

    return limpar(row[indice])


def unidade_candidata(
    nome_original: str,
    nome_normalizado: str,
) -> str:
    texto_original = limpar(
        nome_original
    ).casefold()

    tokens = set(
        nome_normalizado.split("_")
    )

    if "%" in texto_original or "percentual" in tokens:
        return "percentual"

    if (
        "r$" in texto_original
        and "mil" in tokens
    ):
        return "mil_reais"

    if "r$" in texto_original:
        return "reais"

    if (
        "us$" in texto_original
        and "milhao" in tokens
    ):
        return "milhao_dolares"

    if "us$" in texto_original:
        return "dolares"

    if (
        "m3" in nome_normalizado
        or "m³" in texto_original
    ):
        return "metro_cubico"

    if "tonelada" in tokens:
        return "tonelada"

    if "barril" in tokens:
        return "barril"

    if "km" in tokens:
        return "quilometro"

    return "unidade_nao_identificada"


def resolver_canonico(
    serie: str,
    nome_original: str,
) -> tuple[str, str, str]:
    nome_normalizado = normalizar_nome(
        nome_original
    )

    tokens = set(
        nome_normalizado.split("_")
    )

    spec = PILOT_SPECS[serie]

    candidatos = []

    for papel_plural, papel_singular in [
        ("dimensoes", "dimensao"),
        ("tempo", "tempo"),
        ("medidas", "medida"),
    ]:
        for canonico, alternativas in (
            spec[papel_plural].items()
        ):
            for alternativa in alternativas:
                required = alternativa[
                    "required"
                ]

                forbidden = alternativa[
                    "forbidden"
                ]

                if (
                    required <= tokens
                    and not (
                        forbidden & tokens
                    )
                ):
                    candidatos.append((
                        len(required),
                        canonico,
                        papel_singular,
                    ))

    if candidatos:
        candidatos.sort(
            key=lambda item: (
                -item[0],
                item[1],
            )
        )

        _, canonico, papel = (
            candidatos[0]
        )

        return (
            canonico,
            papel,
            unidade_candidata(
                nome_original,
                nome_normalizado,
            ),
        )

    if any(
        token in tokens
        for token in {
            "nota",
            "fonte",
            "observacao",
            "personalizar",
        }
    ):
        papel = "metadado"

    elif "ano" in tokens:
        papel = "tempo"

    else:
        papel = "nao_mapeado"

    return (
        nome_normalizado
        or "coluna_sem_nome",
        papel,
        unidade_candidata(
            nome_original,
            nome_normalizado,
        ),
    )


def encontrar_indices(
    mapeamentos: list[dict[str, Any]],
) -> dict[str, list[int]]:
    resultado: dict[
        str,
        list[int],
    ] = defaultdict(list)

    for row in mapeamentos:
        resultado[
            row["nome_canonico_candidato"]
        ].append(
            row["indice"]
        )

    return resultado


def campos_requeridos(
    serie: str,
) -> list[str]:
    spec = PILOT_SPECS[serie]

    return (
        list(
            spec["dimensoes"].keys()
        )
        + list(
            spec["tempo"].keys()
        )
        + list(
            spec["medidas"].keys()
        )
    )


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
        ARQ_RESUMO_MODELAGEM,
        ARQ_PILOTOS,
        ARQ_MAPA_MODELOS,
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
                f"[ERRO] Entrada ausente: {caminho}"
            )

        return

    resumo_modelagem = ler_csv_catalogo(
        ARQ_RESUMO_MODELAGEM
    )

    pilotos = ler_csv_catalogo(
        ARQ_PILOTOS
    )

    mapa_modelos = ler_csv_catalogo(
        ARQ_MAPA_MODELOS
    )

    inventario = ler_csv_catalogo(
        ARQ_INVENTARIO
    )

    erros: list[str] = []
    alertas: list[str] = []

    status_modelagem = (
        limpar(
            resumo_modelagem[0].get(
                "status"
            )
        )
        if resumo_modelagem
        else ""
    )

    if (
        status_modelagem
        != STATUS_MODELAGEM_ESPERADO
    ):
        erros.append(
            "modelagem_fisica_nao_aprovada:"
            + status_modelagem
        )

    ordem_pilotos = {
        limpar(
            row.get(
                "id_serie_semantica"
            )
        ): inteiro(
            row.get(
                "ordem_execucao"
            )
        )
        for row in pilotos
    }

    ids_pilotos = set(
        ordem_pilotos
    )

    if ids_pilotos != set(
        PILOT_SPECS
    ):
        erros.append(
            "conjunto_pilotos_divergente"
        )

    mapa_modelos_por_serie = {
        limpar(
            row.get(
                "id_serie_semantica"
            )
        ): row
        for row in mapa_modelos
    }

    edicoes = [
        row
        for row in inventario
        if limpar(
            row.get(
                "id_serie_semantica"
            )
        )
        in ids_pilotos
    ]

    edicoes.sort(
        key=lambda row: (
            ordem_pilotos[
                limpar(
                    row.get(
                        "id_serie_semantica"
                    )
                )
            ],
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
        )
    )

    colunas_dossie = []
    testes_chaves = []
    amostras = []

    versoes_por_serie_chave: dict[
        str,
        dict[str, list[dict[str, str]]],
    ] = defaultdict(
        lambda: defaultdict(list)
    )

    edicoes_lidas_por_serie = Counter()
    edicoes_completas_por_serie = Counter()
    duplicidades_por_serie = Counter()
    colunas_nao_mapeadas_por_serie = Counter()
    campos_ausentes_por_serie: dict[
        str,
        set[str],
    ] = defaultdict(set)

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

        modelo = PILOT_SPECS[
            serie
        ]["modelo"]

        try:
            header, rows = ler_fonte(
                edicao
            )

        except Exception as exc:
            erros.append(
                "erro_leitura_piloto:"
                f"{serie}:{codigo}:{ano_edicao}:"
                f"{type(exc).__name__}:{exc}"
            )

            continue

        edicoes_lidas_por_serie[
            serie
        ] += 1

        mapeamentos = []

        for indice, nome_original in enumerate(
            header
        ):
            (
                canonico,
                papel,
                unidade,
            ) = resolver_canonico(
                serie,
                nome_original,
            )

            valores = [
                valor_indice(
                    row,
                    indice,
                )
                for row in rows
            ]

            preenchidos = [
                valor
                for valor in valores
                if valor
            ]

            numericos = [
                decimal_ou_none(valor)
                for valor in preenchidos
            ]

            numericos_validos = [
                valor
                for valor in numericos
                if valor is not None
            ]

            anos_validos = [
                valor
                for valor in preenchidos
                if ano_valido(valor)
            ]

            contador = Counter(
                preenchidos
            )

            mapeamento = {
                "indice": indice,
                "nome_original": (
                    nome_original
                ),
                "nome_normalizado": (
                    normalizar_nome(
                        nome_original
                    )
                ),
                "nome_canonico_candidato": (
                    canonico
                ),
                "papel_candidato": papel,
                "unidade_candidata": (
                    unidade
                ),
            }

            mapeamentos.append(
                mapeamento
            )

            if papel == "nao_mapeado":
                colunas_nao_mapeadas_por_serie[
                    serie
                ] += 1

            taxa_numerica = (
                len(numericos_validos)
                / len(preenchidos)
                if preenchidos
                else 0.0
            )

            taxa_ano = (
                len(anos_validos)
                / len(preenchidos)
                if preenchidos
                else 0.0
            )

            minimo = (
                min(numericos_validos)
                if numericos_validos
                else None
            )

            maximo = (
                max(numericos_validos)
                if numericos_validos
                else None
            )

            colunas_dossie.append({
                "id_serie_semantica": (
                    serie
                ),
                "codigo_recurso_refinado": (
                    codigo
                ),
                "ano_edicao": ano_edicao,
                "id_episodio_final": limpar(
                    edicao.get(
                        "id_episodio_final"
                    )
                ),
                "posicao_coluna": str(
                    indice + 1
                ),
                "nome_coluna_original": (
                    nome_original
                ),
                "nome_coluna_normalizado": (
                    normalizar_nome(
                        nome_original
                    )
                ),
                "nome_canonico_candidato": (
                    canonico
                ),
                "papel_candidato": papel,
                "unidade_candidata": (
                    unidade
                ),
                "qtd_linhas": str(
                    len(rows)
                ),
                "qtd_preenchidos": str(
                    len(preenchidos)
                ),
                "qtd_distintos": str(
                    len(contador)
                ),
                "taxa_numerica": (
                    f"{taxa_numerica:.6f}"
                ),
                "taxa_ano": (
                    f"{taxa_ano:.6f}"
                ),
                "valor_minimo_numerico": (
                    str(minimo)
                    if minimo is not None
                    else ""
                ),
                "valor_maximo_numerico": (
                    str(maximo)
                    if maximo is not None
                    else ""
                ),
                "valores_frequentes_json": (
                    json.dumps(
                        [
                            {
                                "valor": valor,
                                "quantidade": quantidade,
                            }
                            for valor, quantidade
                            in contador.most_common(10)
                        ],
                        ensure_ascii=False,
                    )
                ),
                "status_mapeamento": (
                    "candidato_aguarda_curadoria"
                ),
            })

        indices_por_canonico = (
            encontrar_indices(
                mapeamentos
            )
        )

        requeridos = campos_requeridos(
            serie
        )

        ausentes_edicao = [
            campo
            for campo in requeridos
            if not indices_por_canonico.get(
                campo
            )
        ]

        duplicados_mapeamento = [
            campo
            for campo in requeridos
            if len(
                indices_por_canonico.get(
                    campo,
                    [],
                )
            )
            > 1
        ]

        if ausentes_edicao:
            campos_ausentes_por_serie[
                serie
            ].update(
                ausentes_edicao
            )

            alertas.append(
                "campos_requeridos_ausentes:"
                f"{serie}:{codigo}:{ano_edicao}:"
                + "|".join(
                    ausentes_edicao
                )
            )

        if duplicados_mapeamento:
            alertas.append(
                "mapeamento_multiplo:"
                f"{serie}:{codigo}:{ano_edicao}:"
                + "|".join(
                    duplicados_mapeamento
                )
            )

        if (
            not ausentes_edicao
            and not duplicados_mapeamento
        ):
            edicoes_completas_por_serie[
                serie
            ] += 1

        spec = PILOT_SPECS[serie]

        dimensoes = list(
            spec["dimensoes"].keys()
        )

        tempos = list(
            spec["tempo"].keys()
        )

        medidas = list(
            spec["medidas"].keys()
        )

        indices_dimensoes = {
            campo: (
                indices_por_canonico[
                    campo
                ][0]
                if indices_por_canonico.get(
                    campo
                )
                else None
            )
            for campo in dimensoes
        }

        indices_tempos = {
            campo: (
                indices_por_canonico[
                    campo
                ][0]
                if indices_por_canonico.get(
                    campo
                )
                else None
            )
            for campo in tempos
        }

        indices_medidas = {
            campo: (
                indices_por_canonico[
                    campo
                ][0]
                if indices_por_canonico.get(
                    campo
                )
                else None
            )
            for campo in medidas
        }

        contador_chaves = Counter()
        qtd_componentes_vazios = 0
        qtd_registros_logicos = 0

        for numero_linha, row in enumerate(
            rows,
            start=2,
        ):
            dimensoes_valores = []

            for campo in dimensoes:
                indice = indices_dimensoes[
                    campo
                ]

                valor = (
                    valor_indice(
                        row,
                        indice,
                    )
                    if indice is not None
                    else ""
                )

                if not valor:
                    qtd_componentes_vazios += 1

                dimensoes_valores.append(
                    valor_normalizado(valor)
                )

            anos_valores = []

            for campo in tempos:
                indice = indices_tempos[
                    campo
                ]

                valor = (
                    valor_indice(
                        row,
                        indice,
                    )
                    if indice is not None
                    else ""
                )

                if not valor:
                    qtd_componentes_vazios += 1

                anos_valores.append(
                    valor_normalizado(valor)
                )

            if modelo in {
                "observacao_longa_versionada",
                "snapshot_tabular_versionado",
            }:
                for medida in medidas:
                    indice_medida = (
                        indices_medidas[
                            medida
                        ]
                    )

                    valor_medida = (
                        valor_indice(
                            row,
                            indice_medida,
                        )
                        if indice_medida
                        is not None
                        else ""
                    )

                    if not valor_medida:
                        continue

                    componentes = (
                        dimensoes_valores
                        + anos_valores
                        + [medida]
                    )

                    chave_texto = "||".join(
                        componentes
                    )

                    chave_hash = hash_texto(
                        chave_texto
                    )

                    contador_chaves[
                        chave_hash
                    ] += 1

                    qtd_registros_logicos += 1

                    versoes_por_serie_chave[
                        serie
                    ][chave_hash].append({
                        "ano_edicao": (
                            ano_edicao
                        ),
                        "valor": (
                            valor_normalizado(
                                valor_medida
                            )
                        ),
                        "codigo": codigo,
                        "linha": str(
                            numero_linha
                        ),
                    })

            else:
                componentes = (
                    dimensoes_valores
                )

                chave_texto = "||".join(
                    componentes
                )

                chave_hash = hash_texto(
                    chave_texto
                )

                contador_chaves[
                    chave_hash
                ] += 1

                qtd_registros_logicos += 1

                indices_chave = {
                    indice
                    for indice
                    in indices_dimensoes.values()
                    if indice is not None
                }

                payload = [
                    valor_normalizado(
                        valor_indice(
                            row,
                            indice,
                        )
                    )
                    for indice in range(
                        len(header)
                    )
                    if indice
                    not in indices_chave
                ]

                versoes_por_serie_chave[
                    serie
                ][chave_hash].append({
                    "ano_edicao": (
                        ano_edicao
                    ),
                    "valor": "||".join(
                        payload
                    ),
                    "codigo": codigo,
                    "linha": str(
                        numero_linha
                    ),
                })

        grupos_duplicados = sum(
            1
            for quantidade
            in contador_chaves.values()
            if quantidade > 1
        )

        registros_em_duplicidade = sum(
            quantidade
            for quantidade
            in contador_chaves.values()
            if quantidade > 1
        )

        duplicidades_por_serie[
            serie
        ] += grupos_duplicados

        testes_chaves.append({
            "id_serie_semantica": (
                serie
            ),
            "codigo_recurso_refinado": (
                codigo
            ),
            "ano_edicao": ano_edicao,
            "id_modelo_fisico": (
                modelo
            ),
            "campos_dimensao_candidatos": (
                "|".join(dimensoes)
            ),
            "campos_tempo_candidatos": (
                "|".join(tempos)
            ),
            "campos_medida_candidatos": (
                "|".join(medidas)
            ),
            "campos_requeridos_ausentes": (
                "|".join(
                    ausentes_edicao
                )
            ),
            "mapeamentos_multiplos": (
                "|".join(
                    duplicados_mapeamento
                )
            ),
            "qtd_linhas_origem": str(
                len(rows)
            ),
            "qtd_registros_logicos_testados": str(
                qtd_registros_logicos
            ),
            "qtd_chaves_unicas": str(
                len(contador_chaves)
            ),
            "qtd_grupos_duplicados": str(
                grupos_duplicados
            ),
            "qtd_registros_em_duplicidade": str(
                registros_em_duplicidade
            ),
            "qtd_componentes_chave_vazios": str(
                qtd_componentes_vazios
            ),
            "status_teste": (
                "mapeamento_completo"
                if (
                    not ausentes_edicao
                    and not duplicados_mapeamento
                )
                else "requer_curadoria_de_mapeamento"
            ),
        })

        for numero_linha, row in enumerate(
            rows[:5],
            start=2,
        ):
            amostras.append({
                "id_serie_semantica": (
                    serie
                ),
                "codigo_recurso_refinado": (
                    codigo
                ),
                "ano_edicao": (
                    ano_edicao
                ),
                "linha_origem": (
                    numero_linha
                ),
                "registro_original": {
                    (
                        header[indice]
                        if indice < len(header)
                        else f"coluna_{indice + 1}"
                    ): valor_indice(
                        row,
                        indice,
                    )
                    for indice in range(
                        len(header)
                    )
                },
            })

        print(
            f"[PROGRESSO] "
            f"{numero_edicao}/{len(edicoes)} | "
            f"{serie} | {codigo}/{ano_edicao} | "
            f"linhas={len(rows)}"
        )

    revisoes = []

    for serie in sorted(
        ids_pilotos,
        key=lambda item: (
            ordem_pilotos[item]
        ),
    ):
        chaves = (
            versoes_por_serie_chave[
                serie
            ]
        )

        repetidas = 0
        iguais = 0
        revisadas = 0
        max_versoes = 0

        for versoes in chaves.values():
            anos_edicao = {
                row["ano_edicao"]
                for row in versoes
            }

            max_versoes = max(
                max_versoes,
                len(anos_edicao),
            )

            if len(anos_edicao) <= 1:
                continue

            repetidas += 1

            valores = {
                row["valor"]
                for row in versoes
            }

            if len(valores) == 1:
                iguais += 1
            else:
                revisadas += 1

        revisoes.append({
            "id_serie_semantica": (
                serie
            ),
            "qtd_chaves_negocio_testadas": str(
                len(chaves)
            ),
            "qtd_chaves_presentes_em_multiplas_edicoes": str(
                repetidas
            ),
            "qtd_republicacoes_sem_alteracao": str(
                iguais
            ),
            "qtd_chaves_com_valores_revisados": str(
                revisadas
            ),
            "max_edicoes_por_chave": str(
                max_versoes
            ),
            "interpretacao": (
                "revisoes_sao_preservadas_no_historico_"
                "e_corrente_e_derivada"
            ),
            "status_teste": (
                "diagnostico_aguarda_curadoria"
            ),
        })

    revisao_por_serie = {
        row[
            "id_serie_semantica"
        ]: row
        for row in revisoes
    }

    especificacoes = []

    for piloto in sorted(
        pilotos,
        key=lambda row: inteiro(
            row.get(
                "ordem_execucao"
            )
        ),
    ):
        serie = limpar(
            piloto.get(
                "id_serie_semantica"
            )
        )

        spec = PILOT_SPECS[serie]

        modelo_catalogo = (
            mapa_modelos_por_serie.get(
                serie,
                {},
            )
        )

        revisao = revisao_por_serie[
            serie
        ]

        dimensoes = list(
            spec["dimensoes"].keys()
        )

        tempos = list(
            spec["tempo"].keys()
        )

        medidas = list(
            spec["medidas"].keys()
        )

        if spec["modelo"] == (
            "observacao_longa_versionada"
        ):
            chave = (
                dimensoes
                + tempos
                + ["medida_codigo"]
            )

        elif spec["modelo"] == (
            "snapshot_tabular_versionado"
        ):
            chave = (
                dimensoes
                + ["medida_codigo"]
            )

        else:
            chave = dimensoes

        qtd_edicoes_esperadas = inteiro(
            piloto.get(
                "qtd_edicoes_csv"
            )
        )

        qtd_edicoes_lidas = (
            edicoes_lidas_por_serie[
                serie
            ]
        )

        qtd_edicoes_completas = (
            edicoes_completas_por_serie[
                serie
            ]
        )

        especificacoes.append({
            "ordem_execucao": limpar(
                piloto.get(
                    "ordem_execucao"
                )
            ),
            "id_serie_semantica": (
                serie
            ),
            "tipo_piloto": limpar(
                piloto.get(
                    "tipo_piloto"
                )
            ),
            "id_modelo_fisico_canonico": (
                spec["modelo"]
            ),
            "qtd_edicoes_esperadas": str(
                qtd_edicoes_esperadas
            ),
            "qtd_edicoes_lidas": str(
                qtd_edicoes_lidas
            ),
            "qtd_edicoes_com_mapeamento_completo": str(
                qtd_edicoes_completas
            ),
            "dimensoes_canonicas_candidatas": (
                "|".join(dimensoes)
            ),
            "campo_tempo_candidato": (
                "|".join(tempos)
            ),
            "medidas_canonicas_candidatas": (
                "|".join(medidas)
            ),
            "chave_negocio_candidata": (
                "|".join(chave)
            ),
            "chave_versao_obrigatoria": limpar(
                modelo_catalogo.get(
                    "chave_versao_obrigatoria"
                )
            ),
            "qtd_grupos_duplicados_nas_edicoes": str(
                duplicidades_por_serie[
                    serie
                ]
            ),
            "qtd_chaves_republicadas": (
                revisao[
                    "qtd_chaves_presentes_em_multiplas_edicoes"
                ]
            ),
            "qtd_republicacoes_sem_alteracao": (
                revisao[
                    "qtd_republicacoes_sem_alteracao"
                ]
            ),
            "qtd_chaves_revisadas": (
                revisao[
                    "qtd_chaves_com_valores_revisados"
                ]
            ),
            "qtd_colunas_nao_mapeadas": str(
                colunas_nao_mapeadas_por_serie[
                    serie
                ]
            ),
            "campos_requeridos_ausentes": (
                "|".join(
                    sorted(
                        campos_ausentes_por_serie[
                            serie
                        ]
                    )
                )
            ),
            "decisoes_pendentes": (
                "aprovar_nomes_canonicos|"
                "aprovar_chave_negocio|"
                "aprovar_medidas_e_unidades|"
                "aprovar_tratamento_de_duplicidades|"
                "aprovar_regra_de_versao_corrente"
            ),
            "status_especificacao": (
                "candidata_aguarda_curadoria_humana"
            ),
        })

    campos_colunas = [
        "id_serie_semantica",
        "codigo_recurso_refinado",
        "ano_edicao",
        "id_episodio_final",
        "posicao_coluna",
        "nome_coluna_original",
        "nome_coluna_normalizado",
        "nome_canonico_candidato",
        "papel_candidato",
        "unidade_candidata",
        "qtd_linhas",
        "qtd_preenchidos",
        "qtd_distintos",
        "taxa_numerica",
        "taxa_ano",
        "valor_minimo_numerico",
        "valor_maximo_numerico",
        "valores_frequentes_json",
        "status_mapeamento",
    ]

    campos_testes = [
        "id_serie_semantica",
        "codigo_recurso_refinado",
        "ano_edicao",
        "id_modelo_fisico",
        "campos_dimensao_candidatos",
        "campos_tempo_candidatos",
        "campos_medida_candidatos",
        "campos_requeridos_ausentes",
        "mapeamentos_multiplos",
        "qtd_linhas_origem",
        "qtd_registros_logicos_testados",
        "qtd_chaves_unicas",
        "qtd_grupos_duplicados",
        "qtd_registros_em_duplicidade",
        "qtd_componentes_chave_vazios",
        "status_teste",
    ]

    campos_revisoes = [
        "id_serie_semantica",
        "qtd_chaves_negocio_testadas",
        "qtd_chaves_presentes_em_multiplas_edicoes",
        "qtd_republicacoes_sem_alteracao",
        "qtd_chaves_com_valores_revisados",
        "max_edicoes_por_chave",
        "interpretacao",
        "status_teste",
    ]

    campos_especificacoes = [
        "ordem_execucao",
        "id_serie_semantica",
        "tipo_piloto",
        "id_modelo_fisico_canonico",
        "qtd_edicoes_esperadas",
        "qtd_edicoes_lidas",
        "qtd_edicoes_com_mapeamento_completo",
        "dimensoes_canonicas_candidatas",
        "campo_tempo_candidato",
        "medidas_canonicas_candidatas",
        "chave_negocio_candidata",
        "chave_versao_obrigatoria",
        "qtd_grupos_duplicados_nas_edicoes",
        "qtd_chaves_republicadas",
        "qtd_republicacoes_sem_alteracao",
        "qtd_chaves_revisadas",
        "qtd_colunas_nao_mapeadas",
        "campos_requeridos_ausentes",
        "decisoes_pendentes",
        "status_especificacao",
    ]

    escrever_csv_atomico(
        ARQ_COLUNAS,
        colunas_dossie,
        campos_colunas,
    )

    escrever_csv_atomico(
        ARQ_TESTES_CHAVES,
        testes_chaves,
        campos_testes,
    )

    escrever_csv_atomico(
        ARQ_REVISOES,
        revisoes,
        campos_revisoes,
    )

    escrever_csv_atomico(
        ARQ_ESPECIFICACOES,
        especificacoes,
        campos_especificacoes,
    )

    escrever_jsonl_atomico(
        ARQ_AMOSTRAS,
        amostras,
    )

    qtd_edicoes_lidas = sum(
        edicoes_lidas_por_serie.values()
    )

    qtd_edicoes_completas = sum(
        edicoes_completas_por_serie.values()
    )

    qtd_grupos_duplicados = sum(
        inteiro(
            row[
                "qtd_grupos_duplicados"
            ]
        )
        for row in testes_chaves
    )

    qtd_chaves_revisadas = sum(
        inteiro(
            row[
                "qtd_chaves_com_valores_revisados"
            ]
        )
        for row in revisoes
    )

    criterios = {
        "modelagem_fisica_aprovada": (
            status_modelagem
            == STATUS_MODELAGEM_ESPERADO
        ),
        "4_pilotos_recebidos": (
            len(pilotos) == 4
        ),
        "20_edicoes_selecionadas": (
            len(edicoes) == 20
        ),
        "20_edicoes_lidas": (
            qtd_edicoes_lidas == 20
        ),
        "4_especificacoes_candidatas": (
            len(especificacoes) == 4
        ),
        "4_testes_de_revisoes": (
            len(revisoes) == 4
        ),
        "amostras_geradas": (
            len(amostras) > 0
        ),
        "nenhum_csv_transformado": True,
        "nenhum_erro_tecnico": (
            len(erros) == 0
        ),
    }

    status = (
        "APROVADO_DOSSIE_TECNICO_DOS_PILOTOS_"
        "PARA_CURADORIA_DAS_ESPECIFICACOES_SECAO_02"
        if all(
            criterios.values()
        )
        else "REVISAR_DOSSIE_TECNICO_DOS_PILOTOS_SECAO_02"
    )

    resumo = [{
        "qtd_pilotos": str(
            len(pilotos)
        ),
        "qtd_edicoes_selecionadas": str(
            len(edicoes)
        ),
        "qtd_edicoes_lidas": str(
            qtd_edicoes_lidas
        ),
        "qtd_edicoes_com_mapeamento_completo": str(
            qtd_edicoes_completas
        ),
        "qtd_colunas_inventariadas": str(
            len(colunas_dossie)
        ),
        "qtd_testes_chaves": str(
            len(testes_chaves)
        ),
        "qtd_grupos_duplicados": str(
            qtd_grupos_duplicados
        ),
        "qtd_chaves_revisadas": str(
            qtd_chaves_revisadas
        ),
        "qtd_alertas_curadoria": str(
            len(alertas)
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
        "# Dossiê Técnico dos Pilotos — Seção 2",
        "",
        f"Data UTC: {agora_utc()}",
        "",
        f"Status: **{status}**",
        "",
        "## Resultado",
        "",
        f"- Pilotos: {len(pilotos)}",
        (
            f"- Edições selecionadas: "
            f"{len(edicoes)}"
        ),
        (
            f"- Edições lidas: "
            f"{qtd_edicoes_lidas}"
        ),
        (
            f"- Edições com mapeamento completo: "
            f"{qtd_edicoes_completas}"
        ),
        (
            f"- Colunas inventariadas: "
            f"{len(colunas_dossie)}"
        ),
        (
            f"- Testes de chave: "
            f"{len(testes_chaves)}"
        ),
        (
            f"- Grupos duplicados encontrados: "
            f"{qtd_grupos_duplicados}"
        ),
        (
            f"- Chaves com valores revisados: "
            f"{qtd_chaves_revisadas}"
        ),
        (
            f"- Alertas para curadoria: "
            f"{len(alertas)}"
        ),
        f"- Erros técnicos: {len(erros)}",
        "",
        "## Interpretação",
        "",
        (
            "Duplicidades e revisões são resultados do "
            "diagnóstico e não foram removidas."
        ),
        (
            "Os nomes, chaves, medidas e unidades continuam "
            "como candidatos até a curadoria humana."
        ),
        (
            "Nenhum arquivo tratado foi produzido."
        ),
        "",
        "## Pilotos",
        "",
    ]

    for row in especificacoes:
        linhas_qa.extend([
            (
                f"### {row['id_serie_semantica']}"
            ),
            "",
            (
                f"- Modelo: "
                f"{row['id_modelo_fisico_canonico']}"
            ),
            (
                f"- Edições lidas: "
                f"{row['qtd_edicoes_lidas']}/"
                f"{row['qtd_edicoes_esperadas']}"
            ),
            (
                f"- Mapeamento completo: "
                f"{row['qtd_edicoes_com_mapeamento_completo']}"
            ),
            (
                f"- Dimensões: "
                f"{row['dimensoes_canonicas_candidatas']}"
            ),
            (
                f"- Tempo: "
                f"{row['campo_tempo_candidato'] or '-'}"
            ),
            (
                f"- Medidas: "
                f"{row['medidas_canonicas_candidatas']}"
            ),
            (
                f"- Chave candidata: "
                f"{row['chave_negocio_candidata']}"
            ),
            (
                f"- Grupos duplicados: "
                f"{row['qtd_grupos_duplicados_nas_edicoes']}"
            ),
            (
                f"- Chaves revisadas: "
                f"{row['qtd_chaves_revisadas']}"
            ),
            (
                f"- Campos ausentes: "
                f"{row['campos_requeridos_ausentes'] or '-'}"
            ),
            "",
        ])

    linhas_qa.extend([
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

    if alertas:
        linhas_qa.extend([
            "",
            "## Alertas para curadoria",
            "",
        ])

        linhas_qa.extend(
            f"- {alerta}"
            for alerta in alertas[:200]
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

    relatorio = [
        "BLOCO 02H-F-C — DOSSIÊ TÉCNICO DOS PILOTOS",
        "=" * 104,
        f"Data UTC: {agora_utc()}",
        f"Status: {status}",
        "",
        f"Pilotos: {len(pilotos)}",
        f"Edições selecionadas: {len(edicoes)}",
        f"Edições lidas: {qtd_edicoes_lidas}",
        (
            f"Edições com mapeamento completo: "
            f"{qtd_edicoes_completas}"
        ),
        f"Colunas: {len(colunas_dossie)}",
        f"Grupos duplicados: {qtd_grupos_duplicados}",
        f"Chaves revisadas: {qtd_chaves_revisadas}",
        f"Alertas: {len(alertas)}",
        f"Erros: {len(erros)}",
        "",
        "ESPECIFICAÇÕES CANDIDATAS",
        "=" * 104,
    ]

    for row in especificacoes:
        relatorio.extend([
            "",
            (
                f"{row['ordem_execucao']} | "
                f"{row['id_serie_semantica']} | "
                f"{row['tipo_piloto']}"
            ),
            (
                f"  modelo="
                f"{row['id_modelo_fisico_canonico']}"
            ),
            (
                f"  edições="
                f"{row['qtd_edicoes_lidas']}/"
                f"{row['qtd_edicoes_esperadas']} | "
                f"completas="
                f"{row['qtd_edicoes_com_mapeamento_completo']}"
            ),
            (
                f"  dimensões="
                f"{row['dimensoes_canonicas_candidatas']}"
            ),
            (
                f"  tempo="
                f"{row['campo_tempo_candidato'] or '-'}"
            ),
            (
                f"  medidas="
                f"{row['medidas_canonicas_candidatas']}"
            ),
            (
                f"  chave="
                f"{row['chave_negocio_candidata']}"
            ),
            (
                f"  duplicidades="
                f"{row['qtd_grupos_duplicados_nas_edicoes']} | "
                f"republicadas="
                f"{row['qtd_chaves_republicadas']} | "
                f"revisadas="
                f"{row['qtd_chaves_revisadas']}"
            ),
            (
                f"  não mapeadas="
                f"{row['qtd_colunas_nao_mapeadas']} | "
                f"ausentes="
                f"{row['campos_requeridos_ausentes'] or '-'}"
            ),
        ])

    relatorio.extend([
        "",
        "TESTES POR EDIÇÃO",
        "=" * 104,
    ])

    for row in testes_chaves:
        relatorio.append(
            " | ".join([
                row[
                    "id_serie_semantica"
                ],
                (
                    row[
                        "codigo_recurso_refinado"
                    ]
                    + "/"
                    + row["ano_edicao"]
                ),
                (
                    "linhas="
                    + row[
                        "qtd_linhas_origem"
                    ]
                ),
                (
                    "logicos="
                    + row[
                        "qtd_registros_logicos_testados"
                    ]
                ),
                (
                    "duplicados="
                    + row[
                        "qtd_grupos_duplicados"
                    ]
                ),
                (
                    "vazios="
                    + row[
                        "qtd_componentes_chave_vazios"
                    ]
                ),
                row["status_teste"],
            ])
        )

    if alertas:
        relatorio.extend([
            "",
            "ALERTAS",
            "=" * 104,
        ])

        relatorio.extend(alertas)

    if erros:
        relatorio.extend([
            "",
            "ERROS",
            "=" * 104,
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
            f"pilotos={len(pilotos)} | "
            f"edicoes={len(edicoes)} | "
            f"lidas={qtd_edicoes_lidas} | "
            f"completas={qtd_edicoes_completas} | "
            f"colunas={len(colunas_dossie)} | "
            f"duplicidades={qtd_grupos_duplicados} | "
            f"revisadas={qtd_chaves_revisadas} | "
            f"alertas={len(alertas)} | "
            f"erros={len(erros)} | "
            f"status={status}\n"
        )

    print()
    print(
        "[OK] Dossie tecnico processado."
    )
    print(
        f"[OK] Pilotos: {len(pilotos)}"
    )
    print(
        f"[OK] Edicoes selecionadas: "
        f"{len(edicoes)}"
    )
    print(
        f"[OK] Edicoes lidas: "
        f"{qtd_edicoes_lidas}"
    )
    print(
        f"[OK] Edicoes completas: "
        f"{qtd_edicoes_completas}"
    )
    print(
        f"[OK] Colunas: "
        f"{len(colunas_dossie)}"
    )
    print(
        f"[OK] Grupos duplicados: "
        f"{qtd_grupos_duplicados}"
    )
    print(
        f"[OK] Chaves revisadas: "
        f"{qtd_chaves_revisadas}"
    )
    print(
        f"[OK] Alertas: {len(alertas)}"
    )
    print(
        f"[OK] Erros: {len(erros)}"
    )
    print(
        f"[OK] Status: {status}"
    )
    print(
        f"[OK] Colunas: {ARQ_COLUNAS}"
    )
    print(
        f"[OK] Testes: "
        f"{ARQ_TESTES_CHAVES}"
    )
    print(
        f"[OK] Revisoes: {ARQ_REVISOES}"
    )
    print(
        f"[OK] Especificacoes: "
        f"{ARQ_ESPECIFICACOES}"
    )
    print(
        f"[OK] Amostras: {ARQ_AMOSTRAS}"
    )
    print(
        f"[OK] QA: {ARQ_QA}"
    )
    print(
        f"[OK] Relatorio: {ARQ_RELATORIO}"
    )


if __name__ == "__main__":
    main()
