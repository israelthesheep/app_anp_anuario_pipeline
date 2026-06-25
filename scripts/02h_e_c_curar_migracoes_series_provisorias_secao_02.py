from __future__ import annotations

import csv
import json
import os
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

DOCS_DIR = (
    DATASET_DIR
    / "docs"
    / "decisoes"
    / "secao_02"
)

APP_DIR = (
    BASE
    / "10_apps_publicaveis"
    / "app_anp_anuario_pipeline"
)

LOG_DIR = APP_DIR / "logs"

ARQ_DOSSIE = (
    CATALOGO_DIR
    / "anp_anuario_dossie_final_migracoes_prioritarias_secao_02.csv"
)

ARQ_EPISODIOS = (
    CATALOGO_DIR
    / "anp_anuario_episodios_semanticos_internos_curados_secao_02.csv"
)

ARQ_DECISOES = (
    CATALOGO_DIR
    / "anp_anuario_decisoes_migracoes_episodios_secao_02.csv"
)

ARQ_APROVADAS = (
    CATALOGO_DIR
    / "anp_anuario_migracoes_aprovadas_secao_02.csv"
)

ARQ_REJEITADAS = (
    CATALOGO_DIR
    / "anp_anuario_migracoes_rejeitadas_secao_02.csv"
)

ARQ_EQUIVALENCIAS = (
    CATALOGO_DIR
    / "anp_anuario_equivalencias_sobrepostas_candidatas_secao_02.csv"
)

ARQ_SERIES = (
    CATALOGO_DIR
    / "anp_anuario_series_provisorias_pos_migracoes_secao_02.csv"
)

ARQ_MAPA = (
    CATALOGO_DIR
    / "anp_anuario_mapa_episodio_serie_provisoria_secao_02.csv"
)

ARQ_RESUMO = (
    CATALOGO_DIR
    / "anp_anuario_resumo_curadoria_migracoes_secao_02.csv"
)

ARQ_QA = (
    CATALOGO_DIR
    / "anp_anuario_qa_curadoria_migracoes_secao_02.md"
)

ARQ_DECISAO = (
    DOCS_DIR
    / "curadoria_migracoes_episodios_secao_02.md"
)

ARQ_LOG = (
    LOG_DIR
    / "bloco_02h_e_c_curadoria_migracoes_secao_02.log"
)

csv.field_size_limit(
    100 * 1024 * 1024
)


DECISOES_HUMANAS_APROVAR = {
    (
        "Tabela 2.20",
        "2020",
        "Tabela 2.22",
        "2021",
    ): {
        "confianca": "alta",
        "justificativa": (
            "Mesmas dimensões UF e ano, mesmo número de "
            "proprietários regularizados e mesmo pagamento total."
        ),
    },
    (
        "Tabela 2.23",
        "2020",
        "Tabela 2.25",
        "2021",
    ): {
        "confianca": "alta",
        "justificativa": (
            "Mesma série de preços médios de referência do "
            "petróleo em R$/barril e US$/barril."
        ),
    },
    (
        "Tabela 2.27",
        "2020",
        "Tabela 2.29",
        "2021",
    ): {
        "confianca": "alta",
        "justificativa": (
            "Mesma série de volume de carga processada por origem; "
            "as diferenças são apenas redação e notas editoriais."
        ),
    },
    (
        "Tabela 2.28",
        "2020",
        "Tabela 2.30",
        "2021",
    ): {
        "confianca": "alta",
        "justificativa": (
            "Mesma série de carga processada por refinaria e "
            "origem, com domínio categórico compatível."
        ),
    },
    (
        "Tabela 2.32",
        "2020",
        "Tabela 2.34",
        "2021",
    ): {
        "confianca": "alta",
        "justificativa": (
            "Mesma série de processamento de gás natural e "
            "produtos obtidos por polo produtor."
        ),
    },
    (
        "Tabela 2.53",
        "2020",
        "Tabela 2.55",
        "2021",
    ): {
        "confianca": "alta",
        "justificativa": (
            "Mesma exportação de derivados de petróleo por "
            "região, país e produto."
        ),
    },
}


DECISOES_HUMANAS_REJEITAR = {
    (
        "Tabela 2.58",
        "2020",
        "Tabela 2.62",
        "2021",
    ): {
        "confianca": "alta",
        "justificativa": (
            "A origem mede importação de gás natural e GNL, "
            "com dispêndio e valor médio em US$. O destino mede "
            "exportação de GNL, com receita e valor médio em R$. "
            "São operações, moedas e medidas distintas."
        ),
    },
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
        pai = self.parent[
            elemento
        ]

        if pai != elemento:
            self.parent[
                elemento
            ] = self.find(pai)

        return self.parent[
            elemento
        ]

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

        self.parent[
            raiz_b
        ] = raiz_a

        if (
            self.rank[raiz_a]
            == self.rank[raiz_b]
        ):
            self.rank[
                raiz_a
            ] += 1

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


def chave(
    row: dict[str, str],
) -> tuple[str, str, str, str]:
    return (
        limpar(
            row.get("codigo_origem")
        ),
        limpar(
            row.get("ano_origem")
        ),
        limpar(
            row.get("codigo_destino")
        ),
        limpar(
            row.get("ano_destino")
        ),
    )


def anos_episodio(
    episodio: dict[str, str],
) -> list[str]:
    return [
        limpar(ano)
        for ano in limpar(
            episodio.get("anos_csv")
        ).split("|")
        if limpar(ano)
    ]


def main() -> None:
    CATALOGO_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    DOCS_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    LOG_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    entradas = [
        ARQ_DOSSIE,
        ARQ_EPISODIOS,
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

    dossie = ler_csv(
        ARQ_DOSSIE
    )

    episodios = ler_csv(
        ARQ_EPISODIOS
    )

    episodio_por_id = {
        limpar(
            row.get(
                "id_episodio_interno"
            )
        ): row
        for row in episodios
    }

    erros: list[str] = []
    decisoes = []

    for row in dossie:
        candidato = chave(row)
        sugestao = limpar(
            row.get(
                "sugestao_dossie"
            )
        )

        decisao_final = ""
        tipo_relacao = ""
        confianca = ""
        justificativa = ""
        fonte_decisao = ""

        if (
            sugestao
            == "sugerir_aprovar_migracao"
        ):
            decisao_final = (
                "aprovar_migracao"
            )

            tipo_relacao = (
                "continuidade_sequencial"
            )

            confianca = (
                limpar(
                    row.get(
                        "confianca_sugestao"
                    )
                )
                or "media"
            )

            justificativa = (
                "Candidato alinhado aos limites dos episódios, "
                "com compatibilidade de assunto, dimensões, "
                "medidas e conteúdo confirmada no dossiê final."
            )

            fonte_decisao = (
                "02H-E-B_curadoria_humana_em_lote"
            )

        elif (
            candidato
            in DECISOES_HUMANAS_APROVAR
        ):
            curadoria = (
                DECISOES_HUMANAS_APROVAR[
                    candidato
                ]
            )

            decisao_final = (
                "aprovar_migracao"
            )

            tipo_relacao = (
                "continuidade_sequencial"
            )

            confianca = curadoria[
                "confianca"
            ]

            justificativa = curadoria[
                "justificativa"
            ]

            fonte_decisao = (
                "02H-E-B_curadoria_humana_individual"
            )

        elif (
            candidato
            in DECISOES_HUMANAS_REJEITAR
        ):
            curadoria = (
                DECISOES_HUMANAS_REJEITAR[
                    candidato
                ]
            )

            decisao_final = (
                "rejeitar_migracao"
            )

            tipo_relacao = (
                "series_semanticas_distintas"
            )

            confianca = curadoria[
                "confianca"
            ]

            justificativa = curadoria[
                "justificativa"
            ]

            fonte_decisao = (
                "02H-E-B_curadoria_humana_individual"
            )

        elif (
            sugestao
            == "nao_aprovar_como_migracao_direta"
        ):
            decisao_final = (
                "preservar_para_auditoria"
            )

            tipo_relacao = (
                "equivalencia_sobreposta_candidata"
            )

            confianca = "indefinida"

            justificativa = (
                "A origem ou o destino não coincide com o fim "
                "ou início do episódio. A relação não representa "
                "migração sequencial, mas pode indicar duplicidade, "
                "equivalência sobreposta ou série paralela."
            )

            fonte_decisao = (
                "02H-E-B_classificacao_nao_migracao_direta"
            )

        else:
            erros.append(
                "decisao_nao_resolvida:"
                + "|".join(candidato)
                + ":"
                + sugestao
            )

            continue

        id_origem = limpar(
            row.get(
                "id_episodio_origem"
            )
        )

        id_destino = limpar(
            row.get(
                "id_episodio_destino"
            )
        )

        episodio_origem = (
            episodio_por_id.get(
                id_origem
            )
        )

        episodio_destino = (
            episodio_por_id.get(
                id_destino
            )
        )

        if episodio_origem is None:
            erros.append(
                "episodio_origem_ausente:"
                + id_origem
            )

        if episodio_destino is None:
            erros.append(
                "episodio_destino_ausente:"
                + id_destino
            )

        anos_origem = (
            set(
                anos_episodio(
                    episodio_origem
                )
            )
            if episodio_origem
            else set()
        )

        anos_destino = (
            set(
                anos_episodio(
                    episodio_destino
                )
            )
            if episodio_destino
            else set()
        )

        anos_sobrepostos = sorted(
            anos_origem
            & anos_destino,
            key=inteiro,
        )

        decisoes.append({
            "codigo_origem": (
                candidato[0]
            ),
            "ano_origem": (
                candidato[1]
            ),
            "id_episodio_origem": (
                id_origem
            ),
            "anos_episodio_origem": (
                "|".join(
                    sorted(
                        anos_origem,
                        key=inteiro,
                    )
                )
            ),
            "codigo_destino": (
                candidato[2]
            ),
            "ano_destino": (
                candidato[3]
            ),
            "id_episodio_destino": (
                id_destino
            ),
            "anos_episodio_destino": (
                "|".join(
                    sorted(
                        anos_destino,
                        key=inteiro,
                    )
                )
            ),
            "anos_sobrepostos": (
                "|".join(
                    anos_sobrepostos
                )
            ),
            "qtd_anos_sobrepostos": str(
                len(
                    anos_sobrepostos
                )
            ),
            "sugestao_dossie": (
                sugestao
            ),
            "score_global_original": (
                limpar(
                    row.get(
                        "score_global_original"
                    )
                )
            ),
            "score_semantico_recalculado": (
                limpar(
                    row.get(
                        "score_semantico_recalculado"
                    )
                )
            ),
            "sobreposicao_linhas_dimensoes": (
                limpar(
                    row.get(
                        "sobreposicao_linhas_dimensoes"
                    )
                )
            ),
            "sobreposicao_ancoras": (
                limpar(
                    row.get(
                        "sobreposicao_ancoras"
                    )
                )
            ),
            "tipo_relacao_curada": (
                tipo_relacao
            ),
            "decisao_final": (
                decisao_final
            ),
            "confianca_decisao": (
                confianca
            ),
            "fonte_decisao": (
                fonte_decisao
            ),
            "justificativa_decisao": (
                justificativa
            ),
            "status_decisao": (
                "decisao_curada"
            ),
        })

    aprovadas = [
        row
        for row in decisoes
        if row[
            "decisao_final"
        ]
        == "aprovar_migracao"
    ]

    rejeitadas = [
        row
        for row in decisoes
        if row[
            "decisao_final"
        ]
        == "rejeitar_migracao"
    ]

    equivalencias = [
        row
        for row in decisoes
        if row[
            "tipo_relacao_curada"
        ]
        == "equivalencia_sobreposta_candidata"
    ]

    ids_episodios = sorted(
        episodio_por_id
    )

    union_find = UnionFind(
        ids_episodios
    )

    ciclos = 0

    for row in aprovadas:
        origem = row[
            "id_episodio_origem"
        ]

        destino = row[
            "id_episodio_destino"
        ]

        if (
            origem not in episodio_por_id
            or destino not in episodio_por_id
        ):
            continue

        unido = union_find.union(
            origem,
            destino,
        )

        if not unido:
            ciclos += 1

    componentes: dict[
        str,
        list[str],
    ] = defaultdict(list)

    for episodio_id in ids_episodios:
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
                    episodio_por_id[
                        episodio_id
                    ].get(
                        "primeiro_ano"
                    )
                )
                for episodio_id in ids
            ),
            "|".join(
                sorted(ids)
            ),
        ),
    )

    series = []
    mapa = []
    componentes_com_anos_sobrepostos = 0

    for indice, ids in enumerate(
        componentes_ordenados,
        start=1,
    ):
        id_serie = (
            f"serie_provisoria_secao_02_"
            f"{indice:03d}"
        )

        codigos = []
        todos_anos = []
        anos_counter = Counter()

        for episodio_id in ids:
            episodio = (
                episodio_por_id[
                    episodio_id
                ]
            )

            codigo = limpar(
                episodio.get(
                    "codigo_recurso_refinado"
                )
            )

            codigos.append(
                codigo
            )

            anos = anos_episodio(
                episodio
            )

            todos_anos.extend(
                anos
            )

            anos_counter.update(
                anos
            )

            mapa.append({
                "id_serie_provisoria": (
                    id_serie
                ),
                "id_episodio_interno": (
                    episodio_id
                ),
                "codigo_recurso_refinado": (
                    codigo
                ),
                "primeiro_ano_episodio": (
                    limpar(
                        episodio.get(
                            "primeiro_ano"
                        )
                    )
                ),
                "ultimo_ano_episodio": (
                    limpar(
                        episodio.get(
                            "ultimo_ano"
                        )
                    )
                ),
                "anos_episodio": (
                    limpar(
                        episodio.get(
                            "anos_csv"
                        )
                    )
                ),
                "status_mapeamento": (
                    "mapeado_por_migracoes_curadas"
                ),
            })

        anos_sobrepostos = sorted(
            (
                ano
                for ano, quantidade
                in anos_counter.items()
                if quantidade > 1
            ),
            key=inteiro,
        )

        if anos_sobrepostos:
            componentes_com_anos_sobrepostos += 1

        anos_unicos = sorted(
            set(todos_anos),
            key=inteiro,
        )

        series.append({
            "id_serie_provisoria": (
                id_serie
            ),
            "qtd_episodios": str(
                len(ids)
            ),
            "qtd_codigos_editoriais": str(
                len(
                    set(codigos)
                )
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
                len(
                    anos_unicos
                )
            ),
            "episodios": "|".join(
                sorted(ids)
            ),
            "codigos_editoriais": "|".join(
                codigos
            ),
            "anos": "|".join(
                anos_unicos
            ),
            "anos_sobrepostos_entre_episodios": (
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
                "serie_provisoria_aguarda_"
                "equivalencias_sobrepostas"
            ),
        })

    contagem_decisoes = Counter(
        row["decisao_final"]
        for row in decisoes
    )

    contagem_relacoes = Counter(
        row["tipo_relacao_curada"]
        for row in decisoes
    )

    campos_decisoes = [
        "codigo_origem",
        "ano_origem",
        "id_episodio_origem",
        "anos_episodio_origem",
        "codigo_destino",
        "ano_destino",
        "id_episodio_destino",
        "anos_episodio_destino",
        "anos_sobrepostos",
        "qtd_anos_sobrepostos",
        "sugestao_dossie",
        "score_global_original",
        "score_semantico_recalculado",
        "sobreposicao_linhas_dimensoes",
        "sobreposicao_ancoras",
        "tipo_relacao_curada",
        "decisao_final",
        "confianca_decisao",
        "fonte_decisao",
        "justificativa_decisao",
        "status_decisao",
    ]

    campos_series = [
        "id_serie_provisoria",
        "qtd_episodios",
        "qtd_codigos_editoriais",
        "primeiro_ano",
        "ultimo_ano",
        "qtd_anos_unicos",
        "episodios",
        "codigos_editoriais",
        "anos",
        "anos_sobrepostos_entre_episodios",
        "fl_anos_sobrepostos",
        "status_serie",
    ]

    campos_mapa = [
        "id_serie_provisoria",
        "id_episodio_interno",
        "codigo_recurso_refinado",
        "primeiro_ano_episodio",
        "ultimo_ano_episodio",
        "anos_episodio",
        "status_mapeamento",
    ]

    escrever_csv_atomico(
        ARQ_DECISOES,
        decisoes,
        campos_decisoes,
    )

    escrever_csv_atomico(
        ARQ_APROVADAS,
        aprovadas,
        campos_decisoes,
    )

    escrever_csv_atomico(
        ARQ_REJEITADAS,
        rejeitadas,
        campos_decisoes,
    )

    escrever_csv_atomico(
        ARQ_EQUIVALENCIAS,
        equivalencias,
        campos_decisoes,
    )

    escrever_csv_atomico(
        ARQ_SERIES,
        series,
        campos_series,
    )

    escrever_csv_atomico(
        ARQ_MAPA,
        mapa,
        campos_mapa,
    )

    criterios = {
        "50_candidatos_decididos": (
            len(decisoes) == 50
        ),
        "39_migracoes_aprovadas": (
            len(aprovadas) == 39
        ),
        "1_migracao_rejeitada": (
            len(rejeitadas) == 1
        ),
        "10_equivalencias_sobrepostas_preservadas": (
            len(equivalencias) == 10
        ),
        "152_episodios_mapeados": (
            len(mapa) == 152
        ),
        "113_series_provisorias": (
            len(series) == 113
        ),
        "zero_ciclos": (
            ciclos == 0
        ),
        "zero_sobreposicao_nas_migracoes_aprovadas": (
            componentes_com_anos_sobrepostos
            == 0
        ),
        "nenhum_erro": (
            len(erros) == 0
        ),
    }

    status = (
        "APROVADO_SERIES_PROVISORIAS_PARA_"
        "AUDITORIA_DE_EQUIVALENCIAS_SOBREPOSTAS_SECAO_02"
        if all(
            criterios.values()
        )
        else "REVISAR_CURADORIA_DAS_MIGRACOES_SECAO_02"
    )

    resumo = [{
        "qtd_candidatos_decididos": str(
            len(decisoes)
        ),
        "qtd_migracoes_aprovadas": str(
            len(aprovadas)
        ),
        "qtd_migracoes_rejeitadas": str(
            len(rejeitadas)
        ),
        "qtd_equivalencias_sobrepostas_candidatas": str(
            len(equivalencias)
        ),
        "qtd_episodios": str(
            len(episodios)
        ),
        "qtd_series_provisorias": str(
            len(series)
        ),
        "qtd_ciclos": str(
            ciclos
        ),
        "qtd_series_com_anos_sobrepostos": str(
            componentes_com_anos_sobrepostos
        ),
        "decisoes_json": json.dumps(
            dict(
                sorted(
                    contagem_decisoes.items()
                )
            ),
            ensure_ascii=False,
        ),
        "relacoes_json": json.dumps(
            dict(
                sorted(
                    contagem_relacoes.items()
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
        "# Curadoria das Migrações — Seção 2",
        "",
        f"Data UTC: {agora_utc()}",
        "",
        f"Status: **{status}**",
        "",
        "## Resultado",
        "",
        (
            f"- Candidatos decididos: "
            f"{len(decisoes)}"
        ),
        (
            f"- Migrações aprovadas: "
            f"{len(aprovadas)}"
        ),
        (
            f"- Migrações rejeitadas: "
            f"{len(rejeitadas)}"
        ),
        (
            f"- Equivalências sobrepostas candidatas: "
            f"{len(equivalencias)}"
        ),
        (
            f"- Episódios mapeados: "
            f"{len(mapa)}"
        ),
        (
            f"- Séries provisórias: "
            f"{len(series)}"
        ),
        f"- Ciclos: {ciclos}",
        (
            f"- Séries provisórias com anos sobrepostos: "
            f"{componentes_com_anos_sobrepostos}"
        ),
        f"- Erros: {len(erros)}",
        "",
        "## Interpretação",
        "",
        (
            "As 39 migrações sequenciais conectam episódios "
            "que terminam e começam em anos sucessivos."
        ),
        (
            "A relação Tabela 2.58/2020 → Tabela 2.62/2021 "
            "foi rejeitada por representar importação e "
            "exportação com medidas e moedas distintas."
        ),
        (
            "As dez relações desalinhadas foram preservadas "
            "como candidatas a equivalência sobreposta, e não "
            "como migração."
        ),
        (
            "As 113 séries ainda são provisórias. A próxima "
            "etapa avaliará se episódios sobrepostos pertencem "
            "à mesma série estatística."
        ),
        (
            "Nenhum arquivo bruto ou tratado foi alterado."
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

    linhas_decisao = [
        "# Decisões sobre Migrações entre Episódios — Seção 2",
        "",
        f"Data UTC: {agora_utc()}",
        "",
        "## Síntese",
        "",
        f"- Migrações aprovadas: {len(aprovadas)}",
        f"- Migrações rejeitadas: {len(rejeitadas)}",
        (
            f"- Equivalências sobrepostas pendentes: "
            f"{len(equivalencias)}"
        ),
        f"- Séries provisórias resultantes: {len(series)}",
        "",
        "## Decisões humanas individuais",
        "",
    ]

    for candidato, dados in (
        DECISOES_HUMANAS_APROVAR.items()
    ):
        linhas_decisao.extend([
            (
                f"### {candidato[0]}/{candidato[1]} → "
                f"{candidato[2]}/{candidato[3]}"
            ),
            "",
            "- Decisão: **aprovar migração**",
            (
                f"- Confiança: "
                f"{dados['confianca']}"
            ),
            (
                f"- Justificativa: "
                f"{dados['justificativa']}"
            ),
            "",
        ])

    for candidato, dados in (
        DECISOES_HUMANAS_REJEITAR.items()
    ):
        linhas_decisao.extend([
            (
                f"### {candidato[0]}/{candidato[1]} → "
                f"{candidato[2]}/{candidato[3]}"
            ),
            "",
            "- Decisão: **rejeitar migração**",
            (
                f"- Confiança: "
                f"{dados['confianca']}"
            ),
            (
                f"- Justificativa: "
                f"{dados['justificativa']}"
            ),
            "",
        ])

    linhas_decisao.extend([
        "## Relações não sequenciais",
        "",
        (
            "As dez relações em que a origem ou o destino não "
            "coincidem com as fronteiras dos episódios foram "
            "preservadas para auditoria de equivalência sobreposta."
        ),
        "",
        (
            "Elas não foram utilizadas na construção das "
            "113 séries provisórias."
        ),
        "",
    ])

    escrever_texto_lf(
        ARQ_DECISAO,
        "\n".join(
            linhas_decisao
        ),
    )

    with ARQ_LOG.open(
        "a",
        encoding="utf-8",
        newline="\n",
    ) as arquivo:
        arquivo.write(
            f"{agora_utc()} | "
            f"decisoes={len(decisoes)} | "
            f"aprovadas={len(aprovadas)} | "
            f"rejeitadas={len(rejeitadas)} | "
            f"equivalencias={len(equivalencias)} | "
            f"episodios={len(episodios)} | "
            f"series={len(series)} | "
            f"ciclos={ciclos} | "
            f"sobreposicoes="
            f"{componentes_com_anos_sobrepostos} | "
            f"erros={len(erros)} | "
            f"status={status}\n"
        )

    print()
    print(
        "[OK] Curadoria das migracoes concluida."
    )
    print(
        f"[OK] Candidatos decididos: "
        f"{len(decisoes)}"
    )
    print(
        f"[OK] Migracoes aprovadas: "
        f"{len(aprovadas)}"
    )
    print(
        f"[OK] Migracoes rejeitadas: "
        f"{len(rejeitadas)}"
    )
    print(
        f"[OK] Equivalencias sobrepostas: "
        f"{len(equivalencias)}"
    )
    print(
        f"[OK] Episodios mapeados: "
        f"{len(mapa)}"
    )
    print(
        f"[OK] Series provisorias: "
        f"{len(series)}"
    )
    print(
        f"[OK] Ciclos: {ciclos}"
    )
    print(
        f"[OK] Series com anos sobrepostos: "
        f"{componentes_com_anos_sobrepostos}"
    )
    print(
        f"[OK] Erros: {len(erros)}"
    )
    print(f"[OK] Status: {status}")
    print(
        f"[OK] Decisoes: {ARQ_DECISOES}"
    )
    print(
        f"[OK] Migracoes aprovadas: "
        f"{ARQ_APROVADAS}"
    )
    print(
        f"[OK] Equivalencias pendentes: "
        f"{ARQ_EQUIVALENCIAS}"
    )
    print(
        f"[OK] Series provisorias: "
        f"{ARQ_SERIES}"
    )
    print(
        f"[OK] Mapa episodio-serie: "
        f"{ARQ_MAPA}"
    )
    print(
        f"[OK] Resumo: {ARQ_RESUMO}"
    )
    print(f"[OK] QA: {ARQ_QA}")
    print(
        f"[OK] Documento de decisao: "
        f"{ARQ_DECISAO}"
    )
    print(f"[OK] Log: {ARQ_LOG}")


if __name__ == "__main__":
    main()
