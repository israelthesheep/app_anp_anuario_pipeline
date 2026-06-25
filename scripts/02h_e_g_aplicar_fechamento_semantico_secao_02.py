from __future__ import annotations

import csv
import hashlib
import json
import os
import shutil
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

OUTPUT_DIR = (
    APP_DIR
    / "outputs"
    / "diagnosticos"
)

VERSAO = "secao_02_semantica_v0.1.0"

SNAPSHOT_DIR = (
    CATALOGO_DIR
    / "snapshots"
    / VERSAO
)

# -------------------------------------------------------------------
# Entradas aprovadas pela simulação
# -------------------------------------------------------------------

ARQ_DECISOES_FRONTEIRAS_SIM = (
    CATALOGO_DIR
    / "anp_anuario_decisoes_simuladas_fronteiras_latentes_secao_02.csv"
)

ARQ_DECISOES_EQUIV_SIM = (
    CATALOGO_DIR
    / "anp_anuario_decisoes_equivalencias_sobrepostas_secao_02.csv"
)

ARQ_EPISODIOS_SIM = (
    CATALOGO_DIR
    / "anp_anuario_episodios_semanticos_simulados_corrigidos_secao_02.csv"
)

ARQ_MAPA_EDICOES_SIM = (
    CATALOGO_DIR
    / "anp_anuario_mapa_ano_episodio_simulado_secao_02.csv"
)

ARQ_MIGRACOES_SIM = (
    CATALOGO_DIR
    / "anp_anuario_migracoes_remapeadas_simulacao_secao_02.csv"
)

ARQ_SERIES_SIM = (
    CATALOGO_DIR
    / "anp_anuario_series_semanticas_simuladas_secao_02.csv"
)

ARQ_MAPA_SERIES_SIM = (
    CATALOGO_DIR
    / "anp_anuario_mapa_episodio_serie_simulada_secao_02.csv"
)

ARQ_RESUMO_SIM = (
    CATALOGO_DIR
    / "anp_anuario_resumo_simulacao_correcao_localizada_secao_02.csv"
)

# -------------------------------------------------------------------
# Catálogos semânticos finais
# -------------------------------------------------------------------

ARQ_DECISOES_FRONTEIRAS_FINAL = (
    CATALOGO_DIR
    / "anp_anuario_decisoes_finais_fronteiras_latentes_secao_02.csv"
)

ARQ_DECISOES_EQUIV_FINAL = (
    CATALOGO_DIR
    / "anp_anuario_decisoes_finais_equivalencias_sobrepostas_secao_02.csv"
)

ARQ_EPISODIOS_FINAL = (
    CATALOGO_DIR
    / "anp_anuario_episodios_semanticos_finais_secao_02.csv"
)

ARQ_MAPA_EDICOES_FINAL = (
    CATALOGO_DIR
    / "anp_anuario_mapa_edicao_episodio_final_secao_02.csv"
)

ARQ_MIGRACOES_FINAL = (
    CATALOGO_DIR
    / "anp_anuario_migracoes_semanticas_finais_secao_02.csv"
)

ARQ_SERIES_FINAL = (
    CATALOGO_DIR
    / "anp_anuario_series_semanticas_finais_secao_02.csv"
)

ARQ_MAPA_SERIES_FINAL = (
    CATALOGO_DIR
    / "anp_anuario_mapa_episodio_serie_final_secao_02.csv"
)

ARQ_MANIFESTO_CSV = (
    CATALOGO_DIR
    / "anp_anuario_manifesto_fechamento_semantico_secao_02.csv"
)

ARQ_MANIFESTO_JSON = (
    CATALOGO_DIR
    / "anp_anuario_manifesto_fechamento_semantico_secao_02.json"
)

ARQ_RESUMO_FINAL = (
    CATALOGO_DIR
    / "anp_anuario_resumo_fechamento_semantico_secao_02.csv"
)

ARQ_QA = (
    CATALOGO_DIR
    / "anp_anuario_qa_fechamento_semantico_secao_02.md"
)

ARQ_DECISAO = (
    DOCS_DIR
    / "fechamento_semantico_secao_02.md"
)

ARQ_RELATORIO = (
    OUTPUT_DIR
    / "02h_e_g_fechamento_semantico_secao_02.txt"
)

ARQ_LOG = (
    LOG_DIR
    / "bloco_02h_e_g_fechamento_semantico_secao_02.log"
)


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


def sha256(
    caminho: Path,
) -> str:
    digest = hashlib.sha256()

    with caminho.open(
        "rb",
    ) as arquivo:
        while True:
            bloco = arquivo.read(
                1024 * 1024
            )

            if not bloco:
                break

            digest.update(
                bloco
            )

    return digest.hexdigest()


def id_episodio_final(
    valor: str,
) -> str:
    return limpar(valor).replace(
        "__sim_e",
        "__e",
    )


def id_serie_final(
    valor: str,
) -> str:
    return limpar(valor).replace(
        "serie_semantica_simulada_",
        "serie_semantica_",
    )


def detectar_ciclo(
    arestas: dict[str, list[str]],
    nos: set[str],
) -> bool:
    estado: dict[str, int] = {
        no: 0
        for no in nos
    }

    def visitar(
        no: str,
    ) -> bool:
        estado[no] = 1

        for destino in arestas.get(
            no,
            [],
        ):
            if estado.get(
                destino,
                0,
            ) == 1:
                return True

            if (
                estado.get(
                    destino,
                    0,
                )
                == 0
                and visitar(destino)
            ):
                return True

        estado[no] = 2
        return False

    return any(
        estado[no] == 0
        and visitar(no)
        for no in sorted(nos)
    )


def main() -> None:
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
        ARQ_DECISOES_FRONTEIRAS_SIM,
        ARQ_DECISOES_EQUIV_SIM,
        ARQ_EPISODIOS_SIM,
        ARQ_MAPA_EDICOES_SIM,
        ARQ_MIGRACOES_SIM,
        ARQ_SERIES_SIM,
        ARQ_MAPA_SERIES_SIM,
        ARQ_RESUMO_SIM,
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

    hashes_entrada_antes = {
        caminho.name: sha256(caminho)
        for caminho in entradas
    }

    decisoes_fronteiras_sim = ler_csv(
        ARQ_DECISOES_FRONTEIRAS_SIM
    )

    decisoes_equiv_sim = ler_csv(
        ARQ_DECISOES_EQUIV_SIM
    )

    episodios_sim = ler_csv(
        ARQ_EPISODIOS_SIM
    )

    mapa_edicoes_sim = ler_csv(
        ARQ_MAPA_EDICOES_SIM
    )

    migracoes_sim = ler_csv(
        ARQ_MIGRACOES_SIM
    )

    series_sim = ler_csv(
        ARQ_SERIES_SIM
    )

    mapa_series_sim = ler_csv(
        ARQ_MAPA_SERIES_SIM
    )

    resumo_sim = ler_csv(
        ARQ_RESUMO_SIM
    )

    erros: list[str] = []

    status_simulacao = (
        limpar(
            resumo_sim[0].get(
                "status"
            )
        )
        if resumo_sim
        else ""
    )

    if (
        status_simulacao
        != "APROVADO_SIMULACAO_PARA_APLICACAO_FINAL_DOS_EPISODIOS_SECAO_02"
    ):
        erros.append(
            "simulacao_nao_aprovada:"
            + status_simulacao
        )

    # ---------------------------------------------------------------
    # Decisões finais
    # ---------------------------------------------------------------

    decisoes_fronteiras_final = []

    for row in decisoes_fronteiras_sim:
        decisoes_fronteiras_final.append({
            "codigo_recurso_refinado": limpar(
                row.get(
                    "codigo_recurso_refinado"
                )
            ),
            "ano_anterior": limpar(
                row.get(
                    "ano_anterior"
                )
            ),
            "ano_atual": limpar(
                row.get(
                    "ano_atual"
                )
            ),
            "produto_anterior": limpar(
                row.get(
                    "produto_anterior"
                )
            ),
            "produto_atual": limpar(
                row.get(
                    "produto_atual"
                )
            ),
            "fl_detectada_automaticamente": limpar(
                row.get(
                    "fl_detectada_automaticamente"
                )
            ),
            "fonte_decisao": limpar(
                row.get(
                    "fonte_decisao"
                )
            ),
            "decisao_final": (
                "inserir_quebra_semantica"
            ),
            "justificativa": limpar(
                row.get(
                    "justificativa"
                )
            ),
            "status_decisao": (
                "decisao_final_aplicada"
            ),
            "versao_fechamento": VERSAO,
        })

    decisoes_equiv_final = []

    for row in decisoes_equiv_sim:
        decisoes_equiv_final.append({
            "id_relacao": limpar(
                row.get(
                    "id_relacao"
                )
            ),
            "codigo_origem": limpar(
                row.get(
                    "codigo_origem"
                )
            ),
            "codigo_destino": limpar(
                row.get(
                    "codigo_destino"
                )
            ),
            "sugestao_original": limpar(
                row.get(
                    "sugestao_original"
                )
            ),
            "decisao_final": (
                "nao_unir_series"
            ),
            "confianca_decisao": limpar(
                row.get(
                    "confianca_decisao"
                )
            ) or "alta",
            "justificativa_decisao": limpar(
                row.get(
                    "justificativa_decisao"
                )
            ),
            "status_decisao": (
                "decisao_final_aplicada"
            ),
            "versao_fechamento": VERSAO,
        })

    # ---------------------------------------------------------------
    # Episódios finais
    # ---------------------------------------------------------------

    episodios_final = []

    for row in episodios_sim:
        episodio_final = id_episodio_final(
            row.get(
                "id_episodio_simulado",
                "",
            )
        )

        episodios_final.append({
            "id_episodio_final": (
                episodio_final
            ),
            "id_episodio_pre_correcao": limpar(
                row.get(
                    "id_episodio_origem"
                )
            ),
            "codigo_recurso_refinado": limpar(
                row.get(
                    "codigo_recurso_refinado"
                )
            ),
            "numero_episodio_final": limpar(
                row.get(
                    "numero_episodio_simulado"
                )
            ),
            "primeiro_ano": limpar(
                row.get(
                    "primeiro_ano"
                )
            ),
            "ultimo_ano": limpar(
                row.get(
                    "ultimo_ano"
                )
            ),
            "qtd_edicoes_csv": limpar(
                row.get(
                    "qtd_edicoes_csv"
                )
            ),
            "anos_csv": limpar(
                row.get(
                    "anos_csv"
                )
            ),
            "qtd_produtos_conhecidos": limpar(
                row.get(
                    "qtd_produtos_conhecidos"
                )
            ),
            "produtos_conhecidos": limpar(
                row.get(
                    "produtos_conhecidos"
                )
            ),
            "status_episodio": (
                "episodio_semantico_final"
            ),
            "versao_fechamento": VERSAO,
        })

    ids_episodios = {
        row["id_episodio_final"]
        for row in episodios_final
    }

    episodio_por_id = {
        row["id_episodio_final"]: row
        for row in episodios_final
    }

    # ---------------------------------------------------------------
    # Mapa edição -> episódio
    # ---------------------------------------------------------------

    mapa_edicoes_final = []

    for row in mapa_edicoes_sim:
        mapa_edicoes_final.append({
            "codigo_recurso_refinado": limpar(
                row.get(
                    "codigo_recurso_refinado"
                )
            ),
            "ano_anuario": limpar(
                row.get(
                    "ano_anuario"
                )
            ),
            "id_episodio_pre_correcao": limpar(
                row.get(
                    "id_episodio_origem"
                )
            ),
            "id_episodio_final": id_episodio_final(
                row.get(
                    "id_episodio_simulado",
                    "",
                )
            ),
            "produto_identificado": limpar(
                row.get(
                    "produto_identificado"
                )
            ),
            "status_mapeamento": (
                "mapeamento_semantico_final"
            ),
            "versao_fechamento": VERSAO,
        })

    # ---------------------------------------------------------------
    # Migrações finais
    # ---------------------------------------------------------------

    migracoes_final = []

    for row in migracoes_sim:
        migracoes_final.append({
            "codigo_origem": limpar(
                row.get(
                    "codigo_origem"
                )
            ),
            "ano_origem": limpar(
                row.get(
                    "ano_origem"
                )
            ),
            "id_episodio_origem_final": id_episodio_final(
                row.get(
                    "id_episodio_origem_simulado",
                    "",
                )
            ),
            "codigo_destino": limpar(
                row.get(
                    "codigo_destino"
                )
            ),
            "ano_destino": limpar(
                row.get(
                    "ano_destino"
                )
            ),
            "id_episodio_destino_final": id_episodio_final(
                row.get(
                    "id_episodio_destino_simulado",
                    "",
                )
            ),
            "tipo_relacao": (
                "continuidade_sequencial_entre_codigos"
            ),
            "decisao_final": (
                "migracao_semantica_aprovada"
            ),
            "status_migracao": (
                "migracao_semantica_final"
            ),
            "versao_fechamento": VERSAO,
        })

    # ---------------------------------------------------------------
    # Séries finais
    # ---------------------------------------------------------------

    series_final = []

    for row in series_sim:
        episodios_da_serie = [
            id_episodio_final(
                episodio
            )
            for episodio in limpar(
                row.get(
                    "episodios_simulados"
                )
            ).split("|")
            if limpar(episodio)
        ]

        series_final.append({
            "id_serie_semantica": id_serie_final(
                row.get(
                    "id_serie_simulada",
                    "",
                )
            ),
            "qtd_episodios": limpar(
                row.get(
                    "qtd_episodios"
                )
            ),
            "qtd_codigos_editoriais": limpar(
                row.get(
                    "qtd_codigos_editoriais"
                )
            ),
            "primeiro_ano": limpar(
                row.get(
                    "primeiro_ano"
                )
            ),
            "ultimo_ano": limpar(
                row.get(
                    "ultimo_ano"
                )
            ),
            "qtd_anos_unicos": limpar(
                row.get(
                    "qtd_anos_unicos"
                )
            ),
            "episodios_finais": "|".join(
                episodios_da_serie
            ),
            "codigos_editoriais": limpar(
                row.get(
                    "codigos_editoriais"
                )
            ),
            "anos": limpar(
                row.get(
                    "anos"
                )
            ),
            "status_serie": (
                "serie_semantica_final"
            ),
            "versao_fechamento": VERSAO,
        })

    ids_series = {
        row["id_serie_semantica"]
        for row in series_final
    }

    # ---------------------------------------------------------------
    # Mapa episódio -> série
    # ---------------------------------------------------------------

    mapa_series_final = []

    for row in mapa_series_sim:
        mapa_series_final.append({
            "id_serie_semantica": id_serie_final(
                row.get(
                    "id_serie_simulada",
                    "",
                )
            ),
            "id_episodio_final": id_episodio_final(
                row.get(
                    "id_episodio_simulado",
                    "",
                )
            ),
            "id_episodio_pre_correcao": limpar(
                row.get(
                    "id_episodio_origem"
                )
            ),
            "codigo_recurso_refinado": limpar(
                row.get(
                    "codigo_recurso_refinado"
                )
            ),
            "anos_csv": limpar(
                row.get(
                    "anos_csv"
                )
            ),
            "status_mapeamento": (
                "mapeamento_semantico_final"
            ),
            "versao_fechamento": VERSAO,
        })

    # ---------------------------------------------------------------
    # Escrita dos catálogos finais
    # ---------------------------------------------------------------

    campos_decisoes_fronteiras = [
        "codigo_recurso_refinado",
        "ano_anterior",
        "ano_atual",
        "produto_anterior",
        "produto_atual",
        "fl_detectada_automaticamente",
        "fonte_decisao",
        "decisao_final",
        "justificativa",
        "status_decisao",
        "versao_fechamento",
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
        "versao_fechamento",
    ]

    campos_episodios = [
        "id_episodio_final",
        "id_episodio_pre_correcao",
        "codigo_recurso_refinado",
        "numero_episodio_final",
        "primeiro_ano",
        "ultimo_ano",
        "qtd_edicoes_csv",
        "anos_csv",
        "qtd_produtos_conhecidos",
        "produtos_conhecidos",
        "status_episodio",
        "versao_fechamento",
    ]

    campos_mapa_edicoes = [
        "codigo_recurso_refinado",
        "ano_anuario",
        "id_episodio_pre_correcao",
        "id_episodio_final",
        "produto_identificado",
        "status_mapeamento",
        "versao_fechamento",
    ]

    campos_migracoes = [
        "codigo_origem",
        "ano_origem",
        "id_episodio_origem_final",
        "codigo_destino",
        "ano_destino",
        "id_episodio_destino_final",
        "tipo_relacao",
        "decisao_final",
        "status_migracao",
        "versao_fechamento",
    ]

    campos_series = [
        "id_serie_semantica",
        "qtd_episodios",
        "qtd_codigos_editoriais",
        "primeiro_ano",
        "ultimo_ano",
        "qtd_anos_unicos",
        "episodios_finais",
        "codigos_editoriais",
        "anos",
        "status_serie",
        "versao_fechamento",
    ]

    campos_mapa_series = [
        "id_serie_semantica",
        "id_episodio_final",
        "id_episodio_pre_correcao",
        "codigo_recurso_refinado",
        "anos_csv",
        "status_mapeamento",
        "versao_fechamento",
    ]

    escrever_csv_atomico(
        ARQ_DECISOES_FRONTEIRAS_FINAL,
        decisoes_fronteiras_final,
        campos_decisoes_fronteiras,
    )

    escrever_csv_atomico(
        ARQ_DECISOES_EQUIV_FINAL,
        decisoes_equiv_final,
        campos_decisoes_equiv,
    )

    escrever_csv_atomico(
        ARQ_EPISODIOS_FINAL,
        episodios_final,
        campos_episodios,
    )

    escrever_csv_atomico(
        ARQ_MAPA_EDICOES_FINAL,
        mapa_edicoes_final,
        campos_mapa_edicoes,
    )

    escrever_csv_atomico(
        ARQ_MIGRACOES_FINAL,
        migracoes_final,
        campos_migracoes,
    )

    escrever_csv_atomico(
        ARQ_SERIES_FINAL,
        series_final,
        campos_series,
    )

    escrever_csv_atomico(
        ARQ_MAPA_SERIES_FINAL,
        mapa_series_final,
        campos_mapa_series,
    )

    # ---------------------------------------------------------------
    # Validação estrutural
    # ---------------------------------------------------------------

    if len(decisoes_fronteiras_final) != 8:
        erros.append(
            "quantidade_decisoes_fronteiras_invalida:"
            + str(
                len(
                    decisoes_fronteiras_final
                )
            )
        )

    if len(decisoes_equiv_final) != 10:
        erros.append(
            "quantidade_decisoes_equivalencias_invalida:"
            + str(
                len(
                    decisoes_equiv_final
                )
            )
        )

    if len(episodios_final) != 160:
        erros.append(
            "quantidade_episodios_invalida:"
            + str(
                len(episodios_final)
            )
        )

    if len(mapa_edicoes_final) != 512:
        erros.append(
            "quantidade_edicoes_invalida:"
            + str(
                len(
                    mapa_edicoes_final
                )
            )
        )

    if len(migracoes_final) != 39:
        erros.append(
            "quantidade_migracoes_invalida:"
            + str(
                len(migracoes_final)
            )
        )

    if len(series_final) != 121:
        erros.append(
            "quantidade_series_invalida:"
            + str(
                len(series_final)
            )
        )

    if len(mapa_series_final) != 160:
        erros.append(
            "quantidade_mapa_series_invalida:"
            + str(
                len(mapa_series_final)
            )
        )

    if len(ids_episodios) != 160:
        erros.append(
            "ids_episodios_nao_unicos"
        )

    if len(ids_series) != 121:
        erros.append(
            "ids_series_nao_unicos"
        )

    chaves_edicao = [
        (
            row[
                "codigo_recurso_refinado"
            ],
            row["ano_anuario"],
        )
        for row in mapa_edicoes_final
    ]

    if len(
        set(chaves_edicao)
    ) != 512:
        erros.append(
            "chaves_codigo_ano_nao_unicas"
        )

    episodios_mapeados_edicao = {
        row["id_episodio_final"]
        for row in mapa_edicoes_final
    }

    if episodios_mapeados_edicao != ids_episodios:
        erros.append(
            "episodios_sem_edicao_ou_edicoes_sem_episodio"
        )

    for row in mapa_edicoes_final:
        if (
            row["id_episodio_final"]
            not in ids_episodios
        ):
            erros.append(
                "referencia_episodio_invalida_no_mapa_edicoes:"
                + row["id_episodio_final"]
            )

    # ---------------------------------------------------------------
    # Validação dos anos de cada episódio
    # ---------------------------------------------------------------

    anos_mapeados_por_episodio: dict[
        str,
        set[str],
    ] = defaultdict(set)

    for row in mapa_edicoes_final:
        anos_mapeados_por_episodio[
            row["id_episodio_final"]
        ].add(
            row["ano_anuario"]
        )

    for episodio in episodios_final:
        episodio_id = episodio[
            "id_episodio_final"
        ]

        anos_catalogo = {
            limpar(ano)
            for ano in episodio[
                "anos_csv"
            ].split("|")
            if limpar(ano)
        }

        anos_mapa = (
            anos_mapeados_por_episodio[
                episodio_id
            ]
        )

        if anos_catalogo != anos_mapa:
            erros.append(
                "anos_episodio_divergentes:"
                + episodio_id
            )

        if inteiro(
            episodio[
                "qtd_produtos_conhecidos"
            ]
        ) > 1:
            erros.append(
                "episodio_com_produtos_heterogeneos:"
                + episodio_id
            )

    # ---------------------------------------------------------------
    # Validação das migrações
    # ---------------------------------------------------------------

    grafo: dict[
        str,
        list[str],
    ] = defaultdict(list)

    saidas_migracao = Counter()
    entradas_migracao = Counter()

    for migracao in migracoes_final:
        origem = migracao[
            "id_episodio_origem_final"
        ]

        destino = migracao[
            "id_episodio_destino_final"
        ]

        if origem not in ids_episodios:
            erros.append(
                "origem_migracao_invalida:"
                + origem
            )

            continue

        if destino not in ids_episodios:
            erros.append(
                "destino_migracao_invalido:"
                + destino
            )

            continue

        episodio_origem = episodio_por_id[
            origem
        ]

        episodio_destino = episodio_por_id[
            destino
        ]

        if (
            episodio_origem[
                "ultimo_ano"
            ]
            != migracao["ano_origem"]
        ):
            erros.append(
                "migracao_origem_desalinhada:"
                + origem
            )

        if (
            episodio_destino[
                "primeiro_ano"
            ]
            != migracao["ano_destino"]
        ):
            erros.append(
                "migracao_destino_desalinhada:"
                + destino
            )

        if origem == destino:
            erros.append(
                "migracao_autorreferente:"
                + origem
            )

        grafo[origem].append(
            destino
        )

        saidas_migracao[
            origem
        ] += 1

        entradas_migracao[
            destino
        ] += 1

    if any(
        quantidade > 1
        for quantidade
        in saidas_migracao.values()
    ):
        erros.append(
            "episodio_com_multiplos_destinos_finais"
        )

    if any(
        quantidade > 1
        for quantidade
        in entradas_migracao.values()
    ):
        erros.append(
            "episodio_com_multiplas_origens_finais"
        )

    possui_ciclo = detectar_ciclo(
        grafo,
        ids_episodios,
    )

    if possui_ciclo:
        erros.append(
            "ciclo_detectado_nas_migracoes_finais"
        )

    # ---------------------------------------------------------------
    # Validação das séries como componentes das migrações
    # ---------------------------------------------------------------

    union_find = UnionFind(
        sorted(
            ids_episodios
        )
    )

    for migracao in migracoes_final:
        origem = migracao[
            "id_episodio_origem_final"
        ]

        destino = migracao[
            "id_episodio_destino_final"
        ]

        if (
            origem in ids_episodios
            and destino in ids_episodios
        ):
            union_find.union(
                origem,
                destino,
            )

    componentes: dict[
        str,
        set[str],
    ] = defaultdict(set)

    for episodio_id in ids_episodios:
        componentes[
            union_find.find(
                episodio_id
            )
        ].add(
            episodio_id
        )

    conjuntos_componentes = {
        frozenset(
            componente
        )
        for componente
        in componentes.values()
    }

    conjuntos_series = set()

    for serie in series_final:
        episodios_da_serie = {
            limpar(episodio)
            for episodio
            in serie[
                "episodios_finais"
            ].split("|")
            if limpar(episodio)
        }

        conjuntos_series.add(
            frozenset(
                episodios_da_serie
            )
        )

        contador_anos = Counter()

        for episodio_id in (
            episodios_da_serie
        ):
            if episodio_id not in episodio_por_id:
                erros.append(
                    "episodio_invalido_na_serie:"
                    + episodio_id
                )

                continue

            anos = [
                limpar(ano)
                for ano in episodio_por_id[
                    episodio_id
                ][
                    "anos_csv"
                ].split("|")
                if limpar(ano)
            ]

            contador_anos.update(
                anos
            )

        anos_sobrepostos = [
            ano
            for ano, quantidade
            in contador_anos.items()
            if quantidade > 1
        ]

        if anos_sobrepostos:
            erros.append(
                "serie_com_anos_sobrepostos:"
                + serie[
                    "id_serie_semantica"
                ]
                + ":"
                + "|".join(
                    sorted(
                        anos_sobrepostos,
                        key=inteiro,
                    )
                )
            )

    if (
        conjuntos_componentes
        != conjuntos_series
    ):
        erros.append(
            "series_nao_correspondem_aos_componentes_das_migracoes"
        )

    mapa_episodios = {
        row[
            "id_episodio_final"
        ]
        for row in mapa_series_final
    }

    mapa_ids_series = {
        row[
            "id_serie_semantica"
        ]
        for row in mapa_series_final
    }

    if mapa_episodios != ids_episodios:
        erros.append(
            "mapa_episodio_serie_incompleto"
        )

    if mapa_ids_series != ids_series:
        erros.append(
            "mapa_episodio_serie_sem_todas_as_series"
        )

    for row in mapa_series_final:
        if (
            row["id_episodio_final"]
            not in ids_episodios
        ):
            erros.append(
                "episodio_invalido_no_mapa_series:"
                + row[
                    "id_episodio_final"
                ]
            )

        if (
            row["id_serie_semantica"]
            not in ids_series
        ):
            erros.append(
                "serie_invalida_no_mapa_series:"
                + row[
                    "id_serie_semantica"
                ]
            )

    # ---------------------------------------------------------------
    # Validação de nomenclatura final
    # ---------------------------------------------------------------

    ids_finais = (
        list(ids_episodios)
        + list(ids_series)
    )

    if any(
        "sim" in identificador.casefold()
        for identificador
        in ids_finais
    ):
        erros.append(
            "identificador_final_ainda_contem_sim"
        )

    if any(
        row[
            "decisao_final"
        ]
        != "inserir_quebra_semantica"
        for row
        in decisoes_fronteiras_final
    ):
        erros.append(
            "decisao_fronteira_final_invalida"
        )

    if any(
        row[
            "decisao_final"
        ]
        != "nao_unir_series"
        for row
        in decisoes_equiv_final
    ):
        erros.append(
            "decisao_equivalencia_final_invalida"
        )

    # ---------------------------------------------------------------
    # Documento de decisão
    # ---------------------------------------------------------------

    linhas_decisao = [
        "# Fechamento Semântico da Seção 2",
        "",
        f"Versão: `{VERSAO}`",
        "",
        f"Data UTC: {agora_utc()}",
        "",
        "## Síntese",
        "",
        (
            "- Episódios semânticos finais: "
            f"{len(episodios_final)}"
        ),
        (
            "- Migrações sequenciais finais: "
            f"{len(migracoes_final)}"
        ),
        (
            "- Séries semânticas finais: "
            f"{len(series_final)}"
        ),
        (
            "- Edições CSV mapeadas: "
            f"{len(mapa_edicoes_final)}"
        ),
        "",
        "## Correções aplicadas",
        "",
        (
            "Foram aplicadas oito novas quebras semânticas "
            "nas tabelas de preços 2.40, 2.41, 2.42, "
            "2.43, 2.44 e 2.46."
        ),
        "",
        (
            "As correções impedem que produtos estatísticos "
            "distintos permaneçam dentro do mesmo episódio."
        ),
        "",
        "## Equivalências sobrepostas",
        "",
        (
            "As dez relações anteriormente investigadas foram "
            "rejeitadas como união de séries."
        ),
        "",
        (
            "Igualdade de estrutura, dimensão ou granularidade "
            "não foi considerada suficiente para determinar "
            "identidade da medida."
        ),
        "",
        "## Ausência editorial documentada",
        "",
        (
            "A Tabela 2.38 não possui CSV correspondente ao ano "
            "de 2024 no inventário refinado da Seção 2."
        ),
        "",
        (
            "A ausência foi preservada como característica da "
            "fonte, sem fabricação ou imputação de arquivo."
        ),
        "",
        "## Limite deste fechamento",
        "",
        (
            "O fechamento é semântico e catalográfico. "
            "Os 512 CSVs ainda não foram transformados "
            "materialmente."
        ),
        "",
    ]

    escrever_texto_lf(
        ARQ_DECISAO,
        "\n".join(
            linhas_decisao
        ),
    )

    # ---------------------------------------------------------------
    # Manifesto dos artefatos finais
    # ---------------------------------------------------------------

    artefatos_base = [
        (
            ARQ_DECISOES_FRONTEIRAS_FINAL,
            "decisoes_fronteiras_latentes",
            len(
                decisoes_fronteiras_final
            ),
        ),
        (
            ARQ_DECISOES_EQUIV_FINAL,
            "decisoes_equivalencias_sobrepostas",
            len(
                decisoes_equiv_final
            ),
        ),
        (
            ARQ_EPISODIOS_FINAL,
            "episodios_semanticos_finais",
            len(
                episodios_final
            ),
        ),
        (
            ARQ_MAPA_EDICOES_FINAL,
            "mapa_edicao_episodio",
            len(
                mapa_edicoes_final
            ),
        ),
        (
            ARQ_MIGRACOES_FINAL,
            "migracoes_semanticas_finais",
            len(
                migracoes_final
            ),
        ),
        (
            ARQ_SERIES_FINAL,
            "series_semanticas_finais",
            len(
                series_final
            ),
        ),
        (
            ARQ_MAPA_SERIES_FINAL,
            "mapa_episodio_serie",
            len(
                mapa_series_final
            ),
        ),
        (
            ARQ_DECISAO,
            "documento_decisao",
            1,
        ),
    ]

    manifesto = []

    for caminho, papel, registros in (
        artefatos_base
    ):
        manifesto.append({
            "versao_fechamento": VERSAO,
            "arquivo": caminho.name,
            "papel": papel,
            "qtd_registros": str(
                registros
            ),
            "tamanho_bytes": str(
                caminho.stat().st_size
            ),
            "sha256": sha256(caminho),
            "data_geracao_utc": (
                agora_utc()
            ),
        })

    campos_manifesto = [
        "versao_fechamento",
        "arquivo",
        "papel",
        "qtd_registros",
        "tamanho_bytes",
        "sha256",
        "data_geracao_utc",
    ]

    escrever_csv_atomico(
        ARQ_MANIFESTO_CSV,
        manifesto,
        campos_manifesto,
    )

    escrever_texto_lf(
        ARQ_MANIFESTO_JSON,
        json.dumps(
            {
                "versao_fechamento": (
                    VERSAO
                ),
                "data_geracao_utc": (
                    agora_utc()
                ),
                "tipo_snapshot": (
                    "fechamento_semantico_secao_02"
                ),
                "materializacao_dados": False,
                "arquivos": manifesto,
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
    )

    # ---------------------------------------------------------------
    # Snapshot controlado
    # ---------------------------------------------------------------

    SNAPSHOT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    arquivos_snapshot = [
        caminho
        for caminho, _, _
        in artefatos_base
    ] + [
        ARQ_MANIFESTO_CSV,
        ARQ_MANIFESTO_JSON,
    ]

    for origem in arquivos_snapshot:
        destino = (
            SNAPSHOT_DIR
            / origem.name
        )

        temporario = destino.with_suffix(
            destino.suffix + ".tmp"
        )

        shutil.copy2(
            origem,
            temporario,
        )

        temporario.replace(
            destino
        )

    linhas_hash = []

    for origem in sorted(
        arquivos_snapshot,
        key=lambda caminho: caminho.name,
    ):
        destino = (
            SNAPSHOT_DIR
            / origem.name
        )

        hash_origem = sha256(
            origem
        )

        hash_destino = sha256(
            destino
        )

        if hash_origem != hash_destino:
            erros.append(
                "hash_snapshot_divergente:"
                + origem.name
            )

        linhas_hash.append(
            f"{hash_destino}  "
            f"{destino.name}"
        )

    ARQ_HASHES_SNAPSHOT = (
        SNAPSHOT_DIR
        / "SHA256SUMS.txt"
    )

    escrever_texto_lf(
        ARQ_HASHES_SNAPSHOT,
        "\n".join(
            linhas_hash
        )
        + "\n",
    )

    arquivos_snapshot_existentes = [
        caminho
        for caminho
        in SNAPSHOT_DIR.iterdir()
        if caminho.is_file()
    ]

    # ---------------------------------------------------------------
    # Integridade das entradas
    # ---------------------------------------------------------------

    hashes_entrada_depois = {
        caminho.name: sha256(caminho)
        for caminho in entradas
    }

    entradas_inalteradas = (
        hashes_entrada_antes
        == hashes_entrada_depois
    )

    if not entradas_inalteradas:
        erros.append(
            "arquivo_de_entrada_foi_alterado"
        )

    # ---------------------------------------------------------------
    # Resultado final
    # ---------------------------------------------------------------

    criterios = {
        "simulacao_aprovada": (
            status_simulacao
            == "APROVADO_SIMULACAO_PARA_APLICACAO_FINAL_DOS_EPISODIOS_SECAO_02"
        ),
        "8_quebras_finais": (
            len(
                decisoes_fronteiras_final
            )
            == 8
        ),
        "10_equivalencias_nao_unidas": (
            len(
                decisoes_equiv_final
            )
            == 10
        ),
        "160_episodios_finais": (
            len(episodios_final)
            == 160
        ),
        "512_edicoes_mapeadas": (
            len(mapa_edicoes_final)
            == 512
        ),
        "39_migracoes_finais": (
            len(migracoes_final)
            == 39
        ),
        "121_series_semanticas_finais": (
            len(series_final)
            == 121
        ),
        "160_episodios_mapeados_em_series": (
            len(mapa_series_final)
            == 160
        ),
        "zero_produtos_heterogeneos": (
            all(
                inteiro(
                    row[
                        "qtd_produtos_conhecidos"
                    ]
                )
                <= 1
                for row
                in episodios_final
            )
        ),
        "zero_ciclos": (
            not possui_ciclo
        ),
        "componentes_iguais_as_series": (
            conjuntos_componentes
            == conjuntos_series
        ),
        "ids_finais_sem_simulacao": (
            not any(
                "sim"
                in identificador.casefold()
                for identificador
                in ids_finais
            )
        ),
        "entradas_inalteradas": (
            entradas_inalteradas
        ),
        "10_artefatos_versionados_no_snapshot": (
            len(
                arquivos_snapshot
            )
            == 10
        ),
        "11_arquivos_totais_no_snapshot": (
            len(
                arquivos_snapshot_existentes
            )
            == 11
        ),
        "nenhum_erro": (
            len(erros) == 0
        ),
    }

    status = (
        "APROVADO_FECHAMENTO_SEMANTICO_SECAO_02_"
        "PARA_PLANEJAMENTO_DA_MATERIALIZACAO"
        if all(
            criterios.values()
        )
        else "REVISAR_FECHAMENTO_SEMANTICO_SECAO_02"
    )

    resumo_final = [{
        "versao_fechamento": VERSAO,
        "qtd_quebras_semanticas_aplicadas": str(
            len(
                decisoes_fronteiras_final
            )
        ),
        "qtd_equivalencias_rejeitadas": str(
            len(
                decisoes_equiv_final
            )
        ),
        "qtd_episodios_semanticos_finais": str(
            len(episodios_final)
        ),
        "qtd_edicoes_csv_mapeadas": str(
            len(
                mapa_edicoes_final
            )
        ),
        "qtd_migracoes_semanticas_finais": str(
            len(migracoes_final)
        ),
        "qtd_series_semanticas_finais": str(
            len(series_final)
        ),
        "qtd_episodios_mapeados_em_series": str(
            len(
                mapa_series_final
            )
        ),
        "qtd_arquivos_snapshot": str(
            len(
                arquivos_snapshot_existentes
            )
        ),
        "qtd_erros": str(
            len(erros)
        ),
        "status": status,
    }]

    escrever_csv_atomico(
        ARQ_RESUMO_FINAL,
        resumo_final,
        list(
            resumo_final[0].keys()
        ),
    )

    linhas_qa = [
        "# Fechamento Semântico da Seção 2",
        "",
        f"Data UTC: {agora_utc()}",
        "",
        f"Versão: `{VERSAO}`",
        "",
        f"Status: **{status}**",
        "",
        "## Resultado final",
        "",
        (
            f"- Quebras semânticas aplicadas: "
            f"{len(decisoes_fronteiras_final)}"
        ),
        (
            f"- Equivalências rejeitadas: "
            f"{len(decisoes_equiv_final)}"
        ),
        (
            f"- Episódios semânticos finais: "
            f"{len(episodios_final)}"
        ),
        (
            f"- Edições CSV mapeadas: "
            f"{len(mapa_edicoes_final)}"
        ),
        (
            f"- Migrações semânticas finais: "
            f"{len(migracoes_final)}"
        ),
        (
            f"- Séries semânticas finais: "
            f"{len(series_final)}"
        ),
        (
            f"- Episódios mapeados em séries: "
            f"{len(mapa_series_final)}"
        ),
        (
            f"- Arquivos no snapshot: "
            f"{len(arquivos_snapshot_existentes)}"
        ),
        f"- Erros: {len(erros)}",
        "",
        "## Interpretação",
        "",
        (
            "A estrutura semântica da Seção 2 está congelada "
            "para a versão atual da fonte."
        ),
        (
            "Os 160 episódios representam períodos internamente "
            "coerentes dentro dos códigos editoriais."
        ),
        (
            "As 39 migrações ligam episódios que formam "
            "continuidade histórica entre códigos diferentes."
        ),
        (
            "O resultado são 121 séries semânticas finais."
        ),
        (
            "Este fechamento não materializou nem alterou os "
            "512 CSVs de origem."
        ),
        (
            "A próxima etapa poderá planejar os modelos de saída, "
            "as regras de transformação e as tabelas tratadas."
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
            for erro in erros[:200]
        )

    linhas_qa.append("")

    escrever_texto_lf(
        ARQ_QA,
        "\n".join(
            linhas_qa
        ),
    )

    linhas_relatorio = [
        "BLOCO 02H-E-G — FECHAMENTO SEMÂNTICO DA SEÇÃO 2",
        "=" * 100,
        f"Data UTC: {agora_utc()}",
        f"Versão: {VERSAO}",
        f"Status: {status}",
        "",
        f"Quebras aplicadas: {len(decisoes_fronteiras_final)}",
        f"Equivalências rejeitadas: {len(decisoes_equiv_final)}",
        f"Episódios finais: {len(episodios_final)}",
        f"Edições mapeadas: {len(mapa_edicoes_final)}",
        f"Migrações finais: {len(migracoes_final)}",
        f"Séries finais: {len(series_final)}",
        f"Mapa episódio-série: {len(mapa_series_final)}",
        f"Arquivos no snapshot: {len(arquivos_snapshot_existentes)}",
        f"Ciclos: {'SIM' if possui_ciclo else 'NÃO'}",
        f"Erros: {len(erros)}",
        "",
        "SNAPSHOT",
        "=" * 100,
        str(SNAPSHOT_DIR),
        "",
        "ARQUIVOS FINAIS",
        "=" * 100,
    ]

    for row in manifesto:
        linhas_relatorio.append(
            " | ".join([
                row["arquivo"],
                row["papel"],
                (
                    "registros="
                    + row["qtd_registros"]
                ),
                (
                    "sha256="
                    + row["sha256"]
                ),
            ])
        )

    linhas_relatorio.extend([
        "",
        "CRITÉRIOS",
        "=" * 100,
    ])

    for criterio, aprovado in (
        criterios.items()
    ):
        linhas_relatorio.append(
            f"{criterio}: "
            f"{'OK' if aprovado else 'REVISAR'}"
        )

    if erros:
        linhas_relatorio.extend([
            "",
            "ERROS",
            "=" * 100,
        ])

        linhas_relatorio.extend(
            erros
        )

    escrever_texto_lf(
        ARQ_RELATORIO,
        "\n".join(
            linhas_relatorio
        )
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
            f"quebras="
            f"{len(decisoes_fronteiras_final)} | "
            f"equivalencias_rejeitadas="
            f"{len(decisoes_equiv_final)} | "
            f"episodios={len(episodios_final)} | "
            f"edicoes={len(mapa_edicoes_final)} | "
            f"migracoes={len(migracoes_final)} | "
            f"series={len(series_final)} | "
            f"snapshot="
            f"{len(arquivos_snapshot_existentes)} | "
            f"erros={len(erros)} | "
            f"status={status}\n"
        )

    print()
    print(
        "[OK] Fechamento semantico processado."
    )
    print(
        f"[OK] Versao: {VERSAO}"
    )
    print(
        f"[OK] Quebras aplicadas: "
        f"{len(decisoes_fronteiras_final)}"
    )
    print(
        f"[OK] Equivalencias rejeitadas: "
        f"{len(decisoes_equiv_final)}"
    )
    print(
        f"[OK] Episodios finais: "
        f"{len(episodios_final)}"
    )
    print(
        f"[OK] Edicoes mapeadas: "
        f"{len(mapa_edicoes_final)}"
    )
    print(
        f"[OK] Migracoes finais: "
        f"{len(migracoes_final)}"
    )
    print(
        f"[OK] Series finais: "
        f"{len(series_final)}"
    )
    print(
        f"[OK] Arquivos no snapshot: "
        f"{len(arquivos_snapshot_existentes)}"
    )
    print(
        f"[OK] Erros: {len(erros)}"
    )
    print(
        f"[OK] Status: {status}"
    )
    print(
        f"[OK] Episodios: "
        f"{ARQ_EPISODIOS_FINAL}"
    )
    print(
        f"[OK] Series: "
        f"{ARQ_SERIES_FINAL}"
    )
    print(
        f"[OK] Manifesto: "
        f"{ARQ_MANIFESTO_CSV}"
    )
    print(
        f"[OK] Snapshot: "
        f"{SNAPSHOT_DIR}"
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
