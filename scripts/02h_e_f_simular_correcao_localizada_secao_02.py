from __future__ import annotations

import csv
import json
import os
import re
from collections import Counter, defaultdict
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

OUTPUT_DIR = (
    APP_DIR
    / "outputs"
    / "diagnosticos"
)

LOG_DIR = APP_DIR / "logs"

ARQ_INVENTARIO = (
    CATALOGO_DIR
    / "anp_anuario_preinventario_refinado_secao_02.csv"
)

ARQ_EPISODIOS = (
    CATALOGO_DIR
    / "anp_anuario_episodios_semanticos_internos_curados_secao_02.csv"
)

ARQ_MIGRACOES = (
    CATALOGO_DIR
    / "anp_anuario_migracoes_aprovadas_secao_02.csv"
)

ARQ_MATRIZ = (
    CATALOGO_DIR
    / "anp_anuario_matriz_produtos_precos_tabelas_2_38_2_47_secao_02.csv"
)

ARQ_DOSSIE_EQUIV = (
    CATALOGO_DIR
    / "anp_anuario_dossie_equivalencias_sobrepostas_secao_02.csv"
)

ARQ_FRONTEIRAS_LATENTES = (
    CATALOGO_DIR
    / "anp_anuario_fronteiras_latentes_precos_secao_02.csv"
)

ARQ_DECISOES_FRONTEIRAS = (
    CATALOGO_DIR
    / "anp_anuario_decisoes_simuladas_fronteiras_latentes_secao_02.csv"
)

ARQ_DECISOES_EQUIV = (
    CATALOGO_DIR
    / "anp_anuario_decisoes_equivalencias_sobrepostas_secao_02.csv"
)

ARQ_EPISODIOS_SIMULADOS = (
    CATALOGO_DIR
    / "anp_anuario_episodios_semanticos_simulados_corrigidos_secao_02.csv"
)

ARQ_MAPA_ANO_EPISODIO = (
    CATALOGO_DIR
    / "anp_anuario_mapa_ano_episodio_simulado_secao_02.csv"
)

ARQ_MIGRACOES_REMAPEADAS = (
    CATALOGO_DIR
    / "anp_anuario_migracoes_remapeadas_simulacao_secao_02.csv"
)

ARQ_SERIES_SIMULADAS = (
    CATALOGO_DIR
    / "anp_anuario_series_semanticas_simuladas_secao_02.csv"
)

ARQ_MAPA_EPISODIO_SERIE = (
    CATALOGO_DIR
    / "anp_anuario_mapa_episodio_serie_simulada_secao_02.csv"
)

ARQ_RESUMO = (
    CATALOGO_DIR
    / "anp_anuario_resumo_simulacao_correcao_localizada_secao_02.csv"
)

ARQ_QA = (
    CATALOGO_DIR
    / "anp_anuario_qa_simulacao_correcao_localizada_secao_02.md"
)

ARQ_RELATORIO = (
    OUTPUT_DIR
    / "02h_e_f_simulacao_correcao_localizada_secao_02.txt"
)

ARQ_LOG = (
    LOG_DIR
    / "bloco_02h_e_f_simulacao_correcao_localizada_secao_02.log"
)

csv.field_size_limit(
    100 * 1024 * 1024
)


QUEBRAS_APROVADAS = [
    {
        "codigo": "Tabela 2.40",
        "ano_anterior": "2020",
        "ano_atual": "2021",
        "produto_anterior": "glp",
        "produto_atual": "gasolina_a",
        "fonte": "02H-E-E_deteccao_localizada",
        "justificativa": (
            "Mudança explícita de produto e de unidade: "
            "GLP em R$/kg para gasolina A em R$/litro."
        ),
    },
    {
        "codigo": "Tabela 2.41",
        "ano_anterior": "2020",
        "ano_atual": "2021",
        "produto_anterior": "querosene_aviacao",
        "produto_atual": "oleo_diesel",
        "fonte": "02H-E-E_deteccao_localizada",
        "justificativa": (
            "Mudança explícita de querosene de aviação "
            "para óleo diesel."
        ),
    },
    {
        "codigo": "Tabela 2.41",
        "ano_anterior": "2021",
        "ano_atual": "2022",
        "produto_anterior": "oleo_diesel",
        "produto_atual": "gasolina_a",
        "fonte": "02H-E-E_deteccao_localizada",
        "justificativa": (
            "Mudança explícita de óleo diesel para gasolina A."
        ),
    },
    {
        "codigo": "Tabela 2.42",
        "ano_anterior": "2020",
        "ano_atual": "2021",
        "produto_anterior": "oleo_combustivel_a1",
        "produto_atual": "glp",
        "fonte": "02H-E-E_deteccao_localizada",
        "justificativa": (
            "Mudança explícita de óleo combustível A1 para GLP."
        ),
    },
    {
        "codigo": "Tabela 2.42",
        "ano_anterior": "2021",
        "ano_atual": "2022",
        "produto_anterior": "glp",
        "produto_atual": "oleo_diesel",
        "fonte": "02H-E-E_curadoria_manual",
        "justificativa": (
            "O cabeçalho de 2022 contém a forma truncada "
            "'ÓLEO DIESE'; 2022–2025 representam óleo diesel."
        ),
    },
    {
        "codigo": "Tabela 2.43",
        "ano_anterior": "2021",
        "ano_atual": "2022",
        "produto_anterior": "querosene_aviacao",
        "produto_atual": "glp",
        "fonte": "02H-E-E_deteccao_localizada",
        "justificativa": (
            "Mudança explícita de querosene de aviação para GLP."
        ),
    },
    {
        "codigo": "Tabela 2.44",
        "ano_anterior": "2021",
        "ano_atual": "2022",
        "produto_anterior": "oleo_combustivel_a1",
        "produto_atual": "querosene_aviacao",
        "fonte": "02H-E-E_deteccao_localizada",
        "justificativa": (
            "Mudança explícita de óleo combustível A1 "
            "para querosene de aviação."
        ),
    },
    {
        "codigo": "Tabela 2.46",
        "ano_anterior": "2024",
        "ano_atual": "2025",
        "produto_anterior": "oleo_combustivel_a2",
        "produto_atual": "oleo_combustivel_b1",
        "fonte": "02H-E-E_deteccao_localizada",
        "justificativa": (
            "Mudança explícita de óleo combustível A2 para B1."
        ),
    },
]


DECISOES_EQUIVALENCIAS = {
    (
        "Quadro 2.3",
        "Quadro 2.2",
    ): (
        "Mesma estrutura, porém populações coexistentes e distintas "
        "de campos e contratados."
    ),
    (
        "Tabela 2.38",
        "Tabela 2.40",
    ): (
        "Gasolina A e GLP são produtos estatísticos distintos."
    ),
    (
        "Tabela 2.40",
        "Tabela 2.41",
    ): (
        "Os episódios representam GLP/gasolina e "
        "querosene/diesel em períodos diferentes."
    ),
    (
        "Tabela 2.41",
        "Tabela 2.43",
    ): (
        "Os episódios possuem produtos diferentes, apesar "
        "da mesma granularidade região-ano."
    ),
    (
        "Tabela 2.42",
        "Tabela 2.44",
    ): (
        "Os episódios possuem produtos diferentes."
    ),
    (
        "Tabela 2.44",
        "Tabela 2.45",
    ): (
        "Querosene de aviação e óleo combustível A1 "
        "são séries distintas."
    ),
    (
        "Tabela 2.47",
        "Tabela 2.46",
    ): (
        "Óleo combustível B1 e óleo combustível A2 "
        "são séries distintas."
    ),
    (
        "Tabela 2.51",
        "Tabela 2.50",
    ): (
        "Exportação e importação de petróleo são fluxos distintos."
    ),
    (
        "Tabela 2.52",
        "Tabela 2.54",
    ): (
        "Importação e exportação de derivados são fluxos distintos."
    ),
    (
        "Tabela 2.58",
        "Tabela 2.60",
    ): (
        "Dispêndio de importação em US$ e receita de exportação "
        "em R$ representam operações e medidas distintas."
    ),
}


class UnionFind:
    def __init__(
        self,
        elementos: list[str],
    ) -> None:
        self.parent = {
            elemento: elemento
            for elemento in elementos
        }

        self.rank = {
            elemento: 0
            for elemento in elementos
        }

    def find(
        self,
        elemento: str,
    ) -> str:
        if self.parent[elemento] != elemento:
            self.parent[elemento] = self.find(
                self.parent[elemento]
            )

        return self.parent[elemento]

    def union(
        self,
        elemento_a: str,
        elemento_b: str,
    ) -> bool:
        raiz_a = self.find(
            elemento_a
        )

        raiz_b = self.find(
            elemento_b
        )

        if raiz_a == raiz_b:
            return False

        if (
            self.rank[raiz_a]
            < self.rank[raiz_b]
        ):
            raiz_a, raiz_b = (
                raiz_b,
                raiz_a,
            )

        self.parent[raiz_b] = raiz_a

        if (
            self.rank[raiz_a]
            == self.rank[raiz_b]
        ):
            self.rank[raiz_a] += 1

        return True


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

    return " ".join(
        str(valor)
        .replace("\xa0", " ")
        .split()
    )


def inteiro(
    valor: str | None,
) -> int:
    try:
        return int(
            limpar(valor)
        )

    except Exception:
        return 0


def numero_codigo(
    codigo: str,
) -> tuple[int, int]:
    tipo = (
        0
        if codigo.startswith(
            "Quadro"
        )
        else 1
    )

    match = re.search(
        r"2\.(\d+)",
        codigo,
    )

    return (
        tipo,
        int(match.group(1))
        if match
        else 9999,
    )


def slug_codigo(
    codigo: str,
) -> str:
    slug = re.sub(
        r"[^A-Za-z0-9]+",
        "_",
        codigo,
    ).strip("_")

    return slug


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
        conteudo.encode(
            "utf-8"
        )
    )

    temporario.replace(
        caminho
    )


def anos_episodio(
    episodio: dict[str, str],
) -> list[str]:
    return sorted(
        [
            limpar(ano)
            for ano in limpar(
                episodio.get("anos_csv")
            ).split("|")
            if limpar(ano)
        ],
        key=inteiro,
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
        ARQ_INVENTARIO,
        ARQ_EPISODIOS,
        ARQ_MIGRACOES,
        ARQ_MATRIZ,
        ARQ_DOSSIE_EQUIV,
        ARQ_FRONTEIRAS_LATENTES,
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

    inventario = ler_csv(
        ARQ_INVENTARIO
    )

    episodios = ler_csv(
        ARQ_EPISODIOS
    )

    migracoes = ler_csv(
        ARQ_MIGRACOES
    )

    matriz = ler_csv(
        ARQ_MATRIZ
    )

    dossie_equiv = ler_csv(
        ARQ_DOSSIE_EQUIV
    )

    fronteiras_detectadas = ler_csv(
        ARQ_FRONTEIRAS_LATENTES
    )

    erros: list[str] = []

    inventario_csv = [
        row
        for row in inventario
        if limpar(
            row.get("extensao")
        )
        == "csv"
    ]

    chaves_inventario = {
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
        )
        for row in inventario_csv
    }

    tabela_238_2024_presente = (
        (
            "Tabela 2.38",
            "2024",
        )
        in chaves_inventario
    )

    universo_precos_esperado = (
        80
        if tabela_238_2024_presente
        else 79
    )

    chaves_detectadas = {
        (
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
        for row in fronteiras_detectadas
    }

    decisoes_fronteiras = []

    for quebra in QUEBRAS_APROVADAS:
        chave = (
            quebra["codigo"],
            quebra["ano_anterior"],
            quebra["ano_atual"],
        )

        detectada_automaticamente = (
            chave in chaves_detectadas
        )

        decisoes_fronteiras.append({
            "codigo_recurso_refinado": (
                quebra["codigo"]
            ),
            "ano_anterior": (
                quebra["ano_anterior"]
            ),
            "ano_atual": (
                quebra["ano_atual"]
            ),
            "produto_anterior": (
                quebra["produto_anterior"]
            ),
            "produto_atual": (
                quebra["produto_atual"]
            ),
            "fl_detectada_automaticamente": (
                "1"
                if detectada_automaticamente
                else "0"
            ),
            "fonte_decisao": (
                quebra["fonte"]
            ),
            "decisao": (
                "inserir_quebra_semantica"
            ),
            "justificativa": (
                quebra["justificativa"]
            ),
            "status_decisao": (
                "aprovada_para_simulacao"
            ),
        })

    chaves_dossie_equiv = {
        (
            limpar(
                row.get("codigo_origem")
            ),
            limpar(
                row.get("codigo_destino")
            ),
        ): row
        for row in dossie_equiv
    }

    decisoes_equiv = []

    for (
        codigo_origem,
        codigo_destino,
    ), justificativa in (
        DECISOES_EQUIVALENCIAS.items()
    ):
        row_dossie = (
            chaves_dossie_equiv.get(
                (
                    codigo_origem,
                    codigo_destino,
                )
            )
        )

        if row_dossie is None:
            erros.append(
                "equivalencia_ausente_no_dossie:"
                f"{codigo_origem}:"
                f"{codigo_destino}"
            )

        decisoes_equiv.append({
            "id_relacao": (
                limpar(
                    row_dossie.get(
                        "id_relacao"
                    )
                )
                if row_dossie
                else ""
            ),
            "codigo_origem": (
                codigo_origem
            ),
            "codigo_destino": (
                codigo_destino
            ),
            "sugestao_original": (
                limpar(
                    row_dossie.get(
                        "sugestao_auditoria"
                    )
                )
                if row_dossie
                else ""
            ),
            "decisao_final": (
                "nao_unir_series"
            ),
            "confianca_decisao": (
                "alta"
            ),
            "justificativa_decisao": (
                justificativa
            ),
            "status_decisao": (
                "aprovada_para_simulacao"
            ),
        })

    produtos_por_codigo_ano = {
        (
            limpar(
                row.get(
                    "codigo_recurso_refinado"
                )
            ),
            limpar(
                row.get("ano_anuario")
            ),
        ): limpar(
            row.get(
                "produto_identificado"
            )
        )
        for row in matriz
    }

    quebras_por_codigo = defaultdict(
        set
    )

    for quebra in QUEBRAS_APROVADAS:
        quebras_por_codigo[
            quebra["codigo"]
        ].add(
            (
                quebra["ano_anterior"],
                quebra["ano_atual"],
            )
        )

    segmentos_temporarios: list[
        dict[str, Any]
    ] = []

    for episodio in episodios:
        codigo = limpar(
            episodio.get(
                "codigo_recurso_refinado"
            )
        )

        episodio_origem = limpar(
            episodio.get(
                "id_episodio_interno"
            )
        )

        anos = anos_episodio(
            episodio
        )

        if not anos:
            erros.append(
                "episodio_sem_anos:"
                + episodio_origem
            )

            continue

        segmentos: list[list[str]] = []
        atual: list[str] = []

        for ano in anos:
            if (
                atual
                and (
                    atual[-1],
                    ano,
                )
                in quebras_por_codigo[
                    codigo
                ]
            ):
                segmentos.append(
                    atual
                )

                atual = [
                    ano
                ]

            else:
                atual.append(
                    ano
                )

        if atual:
            segmentos.append(
                atual
            )

        for segmento in segmentos:
            produtos_conhecidos = sorted({
                produtos_por_codigo_ano.get(
                    (
                        codigo,
                        ano,
                    ),
                    "",
                )
                for ano in segmento
                if produtos_por_codigo_ano.get(
                    (
                        codigo,
                        ano,
                    ),
                    "",
                )
                not in {
                    "",
                    "produto_nao_identificado",
                }
            })

            segmentos_temporarios.append({
                "id_episodio_origem": (
                    episodio_origem
                ),
                "codigo_recurso_refinado": (
                    codigo
                ),
                "anos": segmento,
                "produtos_conhecidos": (
                    produtos_conhecidos
                ),
            })

    segmentos_temporarios.sort(
        key=lambda row: (
            numero_codigo(
                row[
                    "codigo_recurso_refinado"
                ]
            ),
            inteiro(
                row["anos"][0]
            ),
            inteiro(
                row["anos"][-1]
            ),
        )
    )

    contador_codigo = Counter()
    episodios_simulados = []
    mapa_ano_episodio = []
    episodio_simulado_por_codigo_ano = {}

    for segmento in segmentos_temporarios:
        codigo = segmento[
            "codigo_recurso_refinado"
        ]

        contador_codigo[
            codigo
        ] += 1

        id_simulado = (
            slug_codigo(codigo)
            + "__sim_e"
            + f"{contador_codigo[codigo]:02d}"
        )

        anos = segmento["anos"]

        produtos = segmento[
            "produtos_conhecidos"
        ]

        episodios_simulados.append({
            "id_episodio_simulado": (
                id_simulado
            ),
            "id_episodio_origem": (
                segmento[
                    "id_episodio_origem"
                ]
            ),
            "codigo_recurso_refinado": (
                codigo
            ),
            "numero_episodio_simulado": str(
                contador_codigo[
                    codigo
                ]
            ),
            "primeiro_ano": anos[0],
            "ultimo_ano": anos[-1],
            "qtd_edicoes_csv": str(
                len(anos)
            ),
            "anos_csv": "|".join(
                anos
            ),
            "qtd_produtos_conhecidos": str(
                len(produtos)
            ),
            "produtos_conhecidos": (
                "|".join(produtos)
            ),
            "fl_produtos_heterogeneos": (
                "1"
                if len(produtos) > 1
                else "0"
            ),
            "status_episodio": (
                "episodio_simulado_"
                "nao_aplicado"
            ),
        })

        for ano in anos:
            chave = (
                codigo,
                ano,
            )

            if (
                chave
                in episodio_simulado_por_codigo_ano
            ):
                erros.append(
                    "ano_mapeado_duas_vezes:"
                    f"{codigo}:{ano}"
                )

            episodio_simulado_por_codigo_ano[
                chave
            ] = id_simulado

            mapa_ano_episodio.append({
                "codigo_recurso_refinado": (
                    codigo
                ),
                "ano_anuario": ano,
                "id_episodio_origem": (
                    segmento[
                        "id_episodio_origem"
                    ]
                ),
                "id_episodio_simulado": (
                    id_simulado
                ),
                "produto_identificado": (
                    produtos_por_codigo_ano.get(
                        chave,
                        "",
                    )
                ),
                "status_mapeamento": (
                    "simulado_nao_aplicado"
                ),
            })

    episodio_simulado_por_id = {
        row[
            "id_episodio_simulado"
        ]: row
        for row in episodios_simulados
    }

    migracoes_remapeadas = []

    for migracao in migracoes:
        codigo_origem = limpar(
            migracao.get(
                "codigo_origem"
            )
        )

        ano_origem = limpar(
            migracao.get(
                "ano_origem"
            )
        )

        codigo_destino = limpar(
            migracao.get(
                "codigo_destino"
            )
        )

        ano_destino = limpar(
            migracao.get(
                "ano_destino"
            )
        )

        id_origem_simulado = (
            episodio_simulado_por_codigo_ano.get(
                (
                    codigo_origem,
                    ano_origem,
                ),
                "",
            )
        )

        id_destino_simulado = (
            episodio_simulado_por_codigo_ano.get(
                (
                    codigo_destino,
                    ano_destino,
                ),
                "",
            )
        )

        if not id_origem_simulado:
            erros.append(
                "episodio_simulado_origem_ausente:"
                f"{codigo_origem}:{ano_origem}"
            )

        if not id_destino_simulado:
            erros.append(
                "episodio_simulado_destino_ausente:"
                f"{codigo_destino}:{ano_destino}"
            )

        episodio_origem = (
            episodio_simulado_por_id.get(
                id_origem_simulado,
                {},
            )
        )

        episodio_destino = (
            episodio_simulado_por_id.get(
                id_destino_simulado,
                {},
            )
        )

        origem_alinhada = (
            limpar(
                episodio_origem.get(
                    "ultimo_ano"
                )
            )
            == ano_origem
        )

        destino_alinhado = (
            limpar(
                episodio_destino.get(
                    "primeiro_ano"
                )
            )
            == ano_destino
        )

        alinhada = (
            origem_alinhada
            and destino_alinhado
            and id_origem_simulado
            != id_destino_simulado
        )

        migracoes_remapeadas.append({
            "codigo_origem": (
                codigo_origem
            ),
            "ano_origem": (
                ano_origem
            ),
            "id_episodio_origem_anterior": (
                limpar(
                    migracao.get(
                        "id_episodio_origem"
                    )
                )
            ),
            "id_episodio_origem_simulado": (
                id_origem_simulado
            ),
            "codigo_destino": (
                codigo_destino
            ),
            "ano_destino": (
                ano_destino
            ),
            "id_episodio_destino_anterior": (
                limpar(
                    migracao.get(
                        "id_episodio_destino"
                    )
                )
            ),
            "id_episodio_destino_simulado": (
                id_destino_simulado
            ),
            "fl_origem_no_fim_episodio": (
                "1"
                if origem_alinhada
                else "0"
            ),
            "fl_destino_no_inicio_episodio": (
                "1"
                if destino_alinhado
                else "0"
            ),
            "fl_migracao_alinhada": (
                "1"
                if alinhada
                else "0"
            ),
            "decisao_original": (
                limpar(
                    migracao.get(
                        "decisao_final"
                    )
                )
            ),
            "status_simulacao": (
                "migracao_preservada"
                if alinhada
                else "revisar_migracao_apos_correcao"
            ),
        })

    ids_simulados = [
        row[
            "id_episodio_simulado"
        ]
        for row in episodios_simulados
    ]

    union_find = UnionFind(
        ids_simulados
    )

    ciclos = 0
    migracoes_alinhadas = [
        row
        for row in migracoes_remapeadas
        if row[
            "fl_migracao_alinhada"
        ]
        == "1"
    ]

    for migracao in migracoes_alinhadas:
        unido = union_find.union(
            migracao[
                "id_episodio_origem_simulado"
            ],
            migracao[
                "id_episodio_destino_simulado"
            ],
        )

        if not unido:
            ciclos += 1

    componentes: dict[
        str,
        list[str],
    ] = defaultdict(list)

    for episodio_id in ids_simulados:
        componentes[
            union_find.find(
                episodio_id
            )
        ].append(
            episodio_id
        )

    componentes_ordenados = sorted(
        componentes.values(),
        key=lambda ids: (
            min(
                inteiro(
                    episodio_simulado_por_id[
                        episodio_id
                    ][
                        "primeiro_ano"
                    ]
                )
                for episodio_id in ids
            ),
            "|".join(
                sorted(ids)
            ),
        ),
    )

    series_simuladas = []
    mapa_episodio_serie = []
    series_com_anos_sobrepostos = 0

    for indice, ids in enumerate(
        componentes_ordenados,
        start=1,
    ):
        id_serie = (
            "serie_semantica_simulada_"
            f"secao_02_{indice:03d}"
        )

        contador_anos = Counter()
        codigos = []

        for episodio_id in ids:
            episodio = (
                episodio_simulado_por_id[
                    episodio_id
                ]
            )

            codigos.append(
                episodio[
                    "codigo_recurso_refinado"
                ]
            )

            anos = [
                limpar(ano)
                for ano in episodio[
                    "anos_csv"
                ].split("|")
                if limpar(ano)
            ]

            contador_anos.update(
                anos
            )

            mapa_episodio_serie.append({
                "id_serie_simulada": (
                    id_serie
                ),
                "id_episodio_simulado": (
                    episodio_id
                ),
                "id_episodio_origem": (
                    episodio[
                        "id_episodio_origem"
                    ]
                ),
                "codigo_recurso_refinado": (
                    episodio[
                        "codigo_recurso_refinado"
                    ]
                ),
                "anos_csv": (
                    episodio[
                        "anos_csv"
                    ]
                ),
                "status_mapeamento": (
                    "simulado_nao_aplicado"
                ),
            })

        anos_unicos = sorted(
            contador_anos,
            key=inteiro,
        )

        anos_sobrepostos = sorted(
            [
                ano
                for ano, quantidade
                in contador_anos.items()
                if quantidade > 1
            ],
            key=inteiro,
        )

        if anos_sobrepostos:
            series_com_anos_sobrepostos += 1

        series_simuladas.append({
            "id_serie_simulada": (
                id_serie
            ),
            "qtd_episodios": str(
                len(ids)
            ),
            "qtd_codigos_editoriais": str(
                len(set(codigos))
            ),
            "primeiro_ano": (
                anos_unicos[0]
                if anos_unicos
                else ""
            ),
            "ultimo_ano": (
                anos_unicos[-1]
                if anos_unicos
                else ""
            ),
            "qtd_anos_unicos": str(
                len(anos_unicos)
            ),
            "episodios_simulados": (
                "|".join(
                    sorted(ids)
                )
            ),
            "codigos_editoriais": (
                "|".join(
                    sorted(
                        set(codigos)
                    )
                )
            ),
            "anos": "|".join(
                anos_unicos
            ),
            "anos_sobrepostos": (
                "|".join(
                    anos_sobrepostos
                )
            ),
            "fl_anos_sobrepostos": (
                "1"
                if anos_sobrepostos
                else "0"
            ),
            "status_serie": (
                "serie_simulada_nao_aplicada"
            ),
        })

    campos_decisoes_fronteiras = [
        "codigo_recurso_refinado",
        "ano_anterior",
        "ano_atual",
        "produto_anterior",
        "produto_atual",
        "fl_detectada_automaticamente",
        "fonte_decisao",
        "decisao",
        "justificativa",
        "status_decisao",
    ]

    campos_decisoes_equiv = [
        "id_relacao",
        "codigo_origem",
        "codigo_destino",
        "sugestao_original",
        "decisao_final",
        "confianca_decisao",
        "justificativa_decisao",
        "status_decisao",
    ]

    campos_episodios = [
        "id_episodio_simulado",
        "id_episodio_origem",
        "codigo_recurso_refinado",
        "numero_episodio_simulado",
        "primeiro_ano",
        "ultimo_ano",
        "qtd_edicoes_csv",
        "anos_csv",
        "qtd_produtos_conhecidos",
        "produtos_conhecidos",
        "fl_produtos_heterogeneos",
        "status_episodio",
    ]

    campos_mapa_ano = [
        "codigo_recurso_refinado",
        "ano_anuario",
        "id_episodio_origem",
        "id_episodio_simulado",
        "produto_identificado",
        "status_mapeamento",
    ]

    campos_migracoes = [
        "codigo_origem",
        "ano_origem",
        "id_episodio_origem_anterior",
        "id_episodio_origem_simulado",
        "codigo_destino",
        "ano_destino",
        "id_episodio_destino_anterior",
        "id_episodio_destino_simulado",
        "fl_origem_no_fim_episodio",
        "fl_destino_no_inicio_episodio",
        "fl_migracao_alinhada",
        "decisao_original",
        "status_simulacao",
    ]

    campos_series = [
        "id_serie_simulada",
        "qtd_episodios",
        "qtd_codigos_editoriais",
        "primeiro_ano",
        "ultimo_ano",
        "qtd_anos_unicos",
        "episodios_simulados",
        "codigos_editoriais",
        "anos",
        "anos_sobrepostos",
        "fl_anos_sobrepostos",
        "status_serie",
    ]

    campos_mapa_serie = [
        "id_serie_simulada",
        "id_episodio_simulado",
        "id_episodio_origem",
        "codigo_recurso_refinado",
        "anos_csv",
        "status_mapeamento",
    ]

    escrever_csv_atomico(
        ARQ_DECISOES_FRONTEIRAS,
        decisoes_fronteiras,
        campos_decisoes_fronteiras,
    )

    escrever_csv_atomico(
        ARQ_DECISOES_EQUIV,
        decisoes_equiv,
        campos_decisoes_equiv,
    )

    escrever_csv_atomico(
        ARQ_EPISODIOS_SIMULADOS,
        episodios_simulados,
        campos_episodios,
    )

    escrever_csv_atomico(
        ARQ_MAPA_ANO_EPISODIO,
        mapa_ano_episodio,
        campos_mapa_ano,
    )

    escrever_csv_atomico(
        ARQ_MIGRACOES_REMAPEADAS,
        migracoes_remapeadas,
        campos_migracoes,
    )

    escrever_csv_atomico(
        ARQ_SERIES_SIMULADAS,
        series_simuladas,
        campos_series,
    )

    escrever_csv_atomico(
        ARQ_MAPA_EPISODIO_SERIE,
        mapa_episodio_serie,
        campos_mapa_serie,
    )

    episodios_heterogeneos = sum(
        1
        for row in episodios_simulados
        if row[
            "fl_produtos_heterogeneos"
        ]
        == "1"
    )

    migracoes_desalinhadas = sum(
        1
        for row in migracoes_remapeadas
        if row[
            "fl_migracao_alinhada"
        ]
        != "1"
    )

    criterios = {
        "152_episodios_originais": (
            len(episodios) == 152
        ),
        "79_ou_80_arquivos_precos_conforme_inventario": (
            len(matriz)
            == universo_precos_esperado
        ),
        "tabela_2_38_2024_ausente_documentada": (
            not tabela_238_2024_presente
        ),
        "8_quebras_aprovadas": (
            len(decisoes_fronteiras)
            == 8
        ),
        "7_quebras_detectadas_e_1_curada_manualmente": (
            sum(
                1
                for row
                in decisoes_fronteiras
                if row[
                    "fl_detectada_automaticamente"
                ]
                == "1"
            )
            == 7
        ),
        "10_equivalencias_rejeitadas": (
            len(decisoes_equiv) == 10
            and all(
                row[
                    "decisao_final"
                ]
                == "nao_unir_series"
                for row in decisoes_equiv
            )
        ),
        "160_episodios_simulados": (
            len(episodios_simulados)
            == 160
        ),
        "512_edicoes_mapeadas": (
            len(mapa_ano_episodio)
            == 512
        ),
        "zero_episodios_com_produtos_conhecidos_heterogeneos": (
            episodios_heterogeneos == 0
        ),
        "39_migracoes_remapeadas": (
            len(migracoes_remapeadas)
            == 39
        ),
        "39_migracoes_permanecem_alinhadas": (
            len(migracoes_alinhadas)
            == 39
            and migracoes_desalinhadas == 0
        ),
        "121_series_simuladas": (
            len(series_simuladas)
            == 121
        ),
        "zero_ciclos": (
            ciclos == 0
        ),
        "zero_series_com_anos_sobrepostos": (
            series_com_anos_sobrepostos
            == 0
        ),
        "nenhum_erro": (
            len(erros) == 0
        ),
    }

    status = (
        "APROVADO_SIMULACAO_PARA_APLICACAO_FINAL_"
        "DOS_EPISODIOS_SECAO_02"
        if all(
            criterios.values()
        )
        else "REVISAR_SIMULACAO_DA_CORRECAO_LOCALIZADA_SECAO_02"
    )

    resumo = [{
        "qtd_episodios_originais": str(
            len(episodios)
        ),
        "qtd_arquivos_precos_matriz": str(
            len(matriz)
        ),
        "fl_tabela_2_38_2024_presente": (
            "1"
            if tabela_238_2024_presente
            else "0"
        ),
        "qtd_quebras_aprovadas": str(
            len(decisoes_fronteiras)
        ),
        "qtd_equivalencias_rejeitadas": str(
            len(decisoes_equiv)
        ),
        "qtd_episodios_simulados": str(
            len(episodios_simulados)
        ),
        "qtd_edicoes_mapeadas": str(
            len(mapa_ano_episodio)
        ),
        "qtd_episodios_heterogeneos": str(
            episodios_heterogeneos
        ),
        "qtd_migracoes_entrada": str(
            len(migracoes)
        ),
        "qtd_migracoes_alinhadas": str(
            len(migracoes_alinhadas)
        ),
        "qtd_migracoes_desalinhadas": str(
            migracoes_desalinhadas
        ),
        "qtd_series_simuladas": str(
            len(series_simuladas)
        ),
        "qtd_ciclos": str(
            ciclos
        ),
        "qtd_series_com_anos_sobrepostos": str(
            series_com_anos_sobrepostos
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
        "# Simulação da Correção Localizada — Seção 2",
        "",
        f"Data UTC: {agora_utc()}",
        "",
        f"Status: **{status}**",
        "",
        "## Resultado",
        "",
        (
            f"- Episódios originais: "
            f"{len(episodios)}"
        ),
        (
            f"- Arquivos de preços na matriz: "
            f"{len(matriz)}"
        ),
        (
            "- Tabela 2.38/2024 presente no inventário: "
            + (
                "sim"
                if tabela_238_2024_presente
                else "não"
            )
        ),
        (
            f"- Quebras semânticas simuladas: "
            f"{len(decisoes_fronteiras)}"
        ),
        (
            f"- Equivalências rejeitadas: "
            f"{len(decisoes_equiv)}"
        ),
        (
            f"- Episódios simulados corrigidos: "
            f"{len(episodios_simulados)}"
        ),
        (
            f"- Edições mapeadas: "
            f"{len(mapa_ano_episodio)}"
        ),
        (
            f"- Episódios ainda heterogêneos: "
            f"{episodios_heterogeneos}"
        ),
        (
            f"- Migrações remapeadas: "
            f"{len(migracoes_remapeadas)}"
        ),
        (
            f"- Migrações alinhadas: "
            f"{len(migracoes_alinhadas)}"
        ),
        (
            f"- Migrações desalinhadas: "
            f"{migracoes_desalinhadas}"
        ),
        (
            f"- Séries semânticas simuladas: "
            f"{len(series_simuladas)}"
        ),
        f"- Ciclos: {ciclos}",
        (
            f"- Séries com anos sobrepostos: "
            f"{series_com_anos_sobrepostos}"
        ),
        f"- Erros: {len(erros)}",
        "",
        "## Interpretação",
        "",
        (
            "A simulação não substitui os catálogos oficiais."
        ),
        (
            "As oito novas quebras corrigem episódios que "
            "misturavam produtos estatísticos distintos."
        ),
        (
            "As dez equivalências sobrepostas foram rejeitadas "
            "e não participaram da construção das séries."
        ),
        (
            "A aplicação final somente deverá ocorrer se todas "
            "as migrações continuarem alinhadas e não houver "
            "ciclos ou sobreposição de anos."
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
            "## Erros",
            "",
        ])

        linhas_qa.extend(
            f"- {erro}"
            for erro in erros[:100]
        )

    linhas_qa.append("")

    escrever_texto_lf(
        ARQ_QA,
        "\n".join(
            linhas_qa
        ),
    )

    relatorio = [
        "BLOCO 02H-E-F — SIMULAÇÃO DA CORREÇÃO LOCALIZADA",
        "=" * 100,
        f"Data UTC: {agora_utc()}",
        f"Status: {status}",
        "",
        f"Episódios originais: {len(episodios)}",
        f"Arquivos de preços: {len(matriz)}",
        (
            "Tabela 2.38/2024 presente: "
            + (
                "SIM"
                if tabela_238_2024_presente
                else "NÃO"
            )
        ),
        f"Quebras simuladas: {len(decisoes_fronteiras)}",
        f"Equivalências rejeitadas: {len(decisoes_equiv)}",
        f"Episódios simulados: {len(episodios_simulados)}",
        f"Migrações alinhadas: {len(migracoes_alinhadas)}",
        f"Migrações desalinhadas: {migracoes_desalinhadas}",
        f"Séries simuladas: {len(series_simuladas)}",
        f"Ciclos: {ciclos}",
        (
            f"Séries com anos sobrepostos: "
            f"{series_com_anos_sobrepostos}"
        ),
        f"Erros: {len(erros)}",
        "",
        "QUEBRAS SIMULADAS",
        "=" * 100,
    ]

    for row in decisoes_fronteiras:
        relatorio.append(
            " | ".join([
                row[
                    "codigo_recurso_refinado"
                ],
                (
                    row["ano_anterior"]
                    + "->"
                    + row["ano_atual"]
                ),
                (
                    row["produto_anterior"]
                    + "=>"
                    + row["produto_atual"]
                ),
                (
                    "detectada="
                    + row[
                        "fl_detectada_automaticamente"
                    ]
                ),
            ])
        )

    relatorio.extend([
        "",
        "MIGRAÇÕES DESALINHADAS",
        "=" * 100,
    ])

    desalinhadas = [
        row
        for row in migracoes_remapeadas
        if row[
            "fl_migracao_alinhada"
        ]
        != "1"
    ]

    if desalinhadas:
        for row in desalinhadas:
            relatorio.append(
                " | ".join([
                    (
                        row["codigo_origem"]
                        + "/"
                        + row["ano_origem"]
                    ),
                    "->",
                    (
                        row["codigo_destino"]
                        + "/"
                        + row["ano_destino"]
                    ),
                    row[
                        "status_simulacao"
                    ],
                ])
            )

    else:
        relatorio.append(
            "Nenhuma migração desalinhada."
        )

    relatorio.extend([
        "",
        "SÉRIES SIMULADAS COM MAIS DE UM EPISÓDIO",
        "=" * 100,
    ])

    for row in series_simuladas:
        if inteiro(
            row[
                "qtd_episodios"
            ]
        ) <= 1:
            continue

        relatorio.append(
            " | ".join([
                row[
                    "id_serie_simulada"
                ],
                (
                    row["primeiro_ano"]
                    + "-"
                    + row["ultimo_ano"]
                ),
                (
                    "episodios="
                    + row[
                        "qtd_episodios"
                    ]
                ),
                row[
                    "episodios_simulados"
                ],
            ])
        )

    escrever_texto_lf(
        ARQ_RELATORIO,
        "\n".join(relatorio) + "\n",
    )

    with ARQ_LOG.open(
        "a",
        encoding="utf-8",
        newline="\n",
    ) as arquivo:
        arquivo.write(
            f"{agora_utc()} | "
            f"episodios_originais={len(episodios)} | "
            f"precos={len(matriz)} | "
            f"quebras={len(decisoes_fronteiras)} | "
            f"equivalencias_rejeitadas="
            f"{len(decisoes_equiv)} | "
            f"episodios_simulados="
            f"{len(episodios_simulados)} | "
            f"migracoes_alinhadas="
            f"{len(migracoes_alinhadas)} | "
            f"migracoes_desalinhadas="
            f"{migracoes_desalinhadas} | "
            f"series={len(series_simuladas)} | "
            f"ciclos={ciclos} | "
            f"sobreposicoes="
            f"{series_com_anos_sobrepostos} | "
            f"erros={len(erros)} | "
            f"status={status}\n"
        )

    print()
    print(
        "[OK] Simulacao concluida."
    )
    print(
        f"[OK] Episodios originais: "
        f"{len(episodios)}"
    )
    print(
        f"[OK] Arquivos de precos: "
        f"{len(matriz)}"
    )
    print(
        "[OK] Tabela 2.38/2024 presente: "
        + (
            "SIM"
            if tabela_238_2024_presente
            else "NAO"
        )
    )
    print(
        f"[OK] Quebras simuladas: "
        f"{len(decisoes_fronteiras)}"
    )
    print(
        f"[OK] Equivalencias rejeitadas: "
        f"{len(decisoes_equiv)}"
    )
    print(
        f"[OK] Episodios simulados: "
        f"{len(episodios_simulados)}"
    )
    print(
        f"[OK] Edicoes mapeadas: "
        f"{len(mapa_ano_episodio)}"
    )
    print(
        f"[OK] Episodios heterogeneos: "
        f"{episodios_heterogeneos}"
    )
    print(
        f"[OK] Migracoes alinhadas: "
        f"{len(migracoes_alinhadas)}"
    )
    print(
        f"[OK] Migracoes desalinhadas: "
        f"{migracoes_desalinhadas}"
    )
    print(
        f"[OK] Series simuladas: "
        f"{len(series_simuladas)}"
    )
    print(
        f"[OK] Ciclos: {ciclos}"
    )
    print(
        f"[OK] Series com anos sobrepostos: "
        f"{series_com_anos_sobrepostos}"
    )
    print(
        f"[OK] Erros: {len(erros)}"
    )
    print(f"[OK] Status: {status}")
    print(
        f"[OK] Episodios simulados: "
        f"{ARQ_EPISODIOS_SIMULADOS}"
    )
    print(
        f"[OK] Migracoes remapeadas: "
        f"{ARQ_MIGRACOES_REMAPEADAS}"
    )
    print(
        f"[OK] Series simuladas: "
        f"{ARQ_SERIES_SIMULADAS}"
    )
    print(
        f"[OK] Relatorio: "
        f"{ARQ_RELATORIO}"
    )
    print(f"[OK] QA: {ARQ_QA}")


if __name__ == "__main__":
    main()
