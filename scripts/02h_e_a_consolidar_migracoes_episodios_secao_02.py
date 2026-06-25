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

ARQ_EPISODIOS = (
    CATALOGO_DIR
    / "anp_anuario_episodios_semanticos_internos_curados_secao_02.csv"
)

ARQ_CALIBRADAS = (
    CATALOGO_DIR
    / "anp_anuario_continuidades_entre_codigos_calibradas_secao_02.csv"
)

ARQ_DIRIGIDAS = (
    CATALOGO_DIR
    / "anp_anuario_migracoes_dirigidas_dossie_secao_02.csv"
)

ARQ_CANDIDATOS = (
    CATALOGO_DIR
    / "anp_anuario_candidatos_migracao_consolidados_secao_02.csv"
)

ARQ_PRIORITARIOS = (
    CATALOGO_DIR
    / "anp_anuario_candidatos_migracao_prioritarios_secao_02.csv"
)

ARQ_CONFLITOS = (
    CATALOGO_DIR
    / "anp_anuario_conflitos_migracao_episodios_secao_02.csv"
)

ARQ_CADEIAS = (
    CATALOGO_DIR
    / "anp_anuario_cadeias_migracao_candidatas_secao_02.csv"
)

ARQ_RESUMO = (
    CATALOGO_DIR
    / "anp_anuario_resumo_consolidacao_migracoes_secao_02.csv"
)

ARQ_QA = (
    CATALOGO_DIR
    / "anp_anuario_qa_consolidacao_migracoes_secao_02.md"
)

ARQ_RELATORIO = (
    OUTPUT_DIR
    / "02h_e_a_consolidacao_migracoes_secao_02.txt"
)

ARQ_LOG = (
    LOG_DIR
    / "bloco_02h_e_a_consolidacao_migracoes_secao_02.log"
)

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


def decimal(
    valor: str | None,
) -> float:
    try:
        return float(
            limpar(valor)
        )

    except Exception:
        return 0.0


def fmt(
    valor: float,
) -> str:
    return f"{valor:.6f}"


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


def chave_migracao(
    codigo_origem: str,
    ano_origem: str,
    codigo_destino: str,
    ano_destino: str,
) -> tuple[str, str, str, str]:
    return (
        limpar(codigo_origem),
        limpar(ano_origem),
        limpar(codigo_destino),
        limpar(ano_destino),
    )


def nova_candidatura(
    chave: tuple[str, str, str, str],
) -> dict[str, Any]:
    return {
        "codigo_origem": chave[0],
        "ano_origem": chave[1],
        "codigo_destino": chave[2],
        "ano_destino": chave[3],
        "fontes": set(),
        "classificacao_calibrada": "",
        "score_migracao": 0.0,
        "margem_melhor_segundo": 0.0,
        "sobreposicao_linhas": 0.0,
        "similaridade_dimensional": 0.0,
        "similaridade_header": 0.0,
        "fl_header_canonico_igual": "0",
        "tema_dirigido": "",
        "confianca_dirigida": "",
        "evidencia_dirigida": "",
    }


def main() -> None:
    CATALOGO_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    LOG_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    entradas = [
        ARQ_EPISODIOS,
        ARQ_CALIBRADAS,
        ARQ_DIRIGIDAS,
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

    episodios = ler_csv(
        ARQ_EPISODIOS
    )

    calibradas = ler_csv(
        ARQ_CALIBRADAS
    )

    dirigidas = ler_csv(
        ARQ_DIRIGIDAS
    )

    erros: list[str] = []

    episodio_por_id = {
        limpar(
            row.get(
                "id_episodio_interno"
            )
        ): row
        for row in episodios
    }

    episodio_por_codigo_ano: dict[
        tuple[str, str],
        dict[str, str],
    ] = {}

    for episodio in episodios:
        codigo = limpar(
            episodio.get(
                "codigo_recurso_refinado"
            )
        )

        anos = [
            limpar(ano)
            for ano in limpar(
                episodio.get("anos_csv")
            ).split("|")
            if limpar(ano)
        ]

        for ano in anos:
            chave = (
                codigo,
                ano,
            )

            if chave in episodio_por_codigo_ano:
                erros.append(
                    "ano_em_mais_de_um_episodio:"
                    f"{codigo}:{ano}"
                )

                continue

            episodio_por_codigo_ano[
                chave
            ] = episodio

    consolidados: dict[
        tuple[str, str, str, str],
        dict[str, Any],
    ] = {}

    for row in calibradas:
        chave = chave_migracao(
            row.get("codigo_origem", ""),
            row.get("ano_origem", ""),
            row.get("codigo_destino", ""),
            row.get("ano_destino", ""),
        )

        candidato = consolidados.setdefault(
            chave,
            nova_candidatura(chave),
        )

        candidato["fontes"].add(
            "02H-D-C_calibracao_global"
        )

        score = decimal(
            row.get("score_migracao")
        )

        if score >= candidato[
            "score_migracao"
        ]:
            candidato[
                "classificacao_calibrada"
            ] = limpar(
                row.get(
                    "classificacao_calibrada"
                )
            )

            candidato[
                "score_migracao"
            ] = score

            candidato[
                "margem_melhor_segundo"
            ] = decimal(
                row.get(
                    "margem_melhor_segundo"
                )
            )

            candidato[
                "sobreposicao_linhas"
            ] = decimal(
                row.get(
                    "sobreposicao_linhas"
                )
            )

            candidato[
                "similaridade_dimensional"
            ] = decimal(
                row.get(
                    "similaridade_dimensional_conteudo"
                )
            )

            candidato[
                "similaridade_header"
            ] = decimal(
                row.get(
                    "similaridade_header_calibrada"
                )
            )

            candidato[
                "fl_header_canonico_igual"
            ] = (
                limpar(
                    row.get(
                        "fl_header_canonico_igual"
                    )
                )
                or "0"
            )

    for row in dirigidas:
        chave = chave_migracao(
            row.get("codigo_origem", ""),
            row.get("ano_origem", ""),
            row.get("codigo_destino", ""),
            row.get("ano_destino", ""),
        )

        candidato = consolidados.setdefault(
            chave,
            nova_candidatura(chave),
        )

        candidato["fontes"].add(
            "02H-D-F_dossie_dirigido"
        )

        candidato[
            "tema_dirigido"
        ] = limpar(
            row.get("tema")
        )

        candidato[
            "confianca_dirigida"
        ] = limpar(
            row.get("confianca")
        )

        candidato[
            "evidencia_dirigida"
        ] = limpar(
            row.get("evidencia")
        )

    registros = []

    for chave, candidato in sorted(
        consolidados.items()
    ):
        episodio_origem = (
            episodio_por_codigo_ano.get(
                (
                    candidato[
                        "codigo_origem"
                    ],
                    candidato[
                        "ano_origem"
                    ],
                )
            )
        )

        episodio_destino = (
            episodio_por_codigo_ano.get(
                (
                    candidato[
                        "codigo_destino"
                    ],
                    candidato[
                        "ano_destino"
                    ],
                )
            )
        )

        if episodio_origem is None:
            erros.append(
                "episodio_origem_ausente:"
                + "|".join(chave)
            )

        if episodio_destino is None:
            erros.append(
                "episodio_destino_ausente:"
                + "|".join(chave)
            )

        id_origem = (
            limpar(
                episodio_origem.get(
                    "id_episodio_interno"
                )
            )
            if episodio_origem
            else ""
        )

        id_destino = (
            limpar(
                episodio_destino.get(
                    "id_episodio_interno"
                )
            )
            if episodio_destino
            else ""
        )

        origem_na_fronteira = (
            episodio_origem is not None
            and limpar(
                episodio_origem.get(
                    "ultimo_ano"
                )
            )
            == candidato["ano_origem"]
        )

        destino_na_fronteira = (
            episodio_destino is not None
            and limpar(
                episodio_destino.get(
                    "primeiro_ano"
                )
            )
            == candidato["ano_destino"]
        )

        anos_crescentes = (
            inteiro(
                candidato["ano_destino"]
            )
            > inteiro(
                candidato["ano_origem"]
            )
        )

        mesma_unidade = (
            id_origem != ""
            and id_origem == id_destino
        )

        fontes = candidato[
            "fontes"
        ]

        classificacao = candidato[
            "classificacao_calibrada"
        ]

        confianca_dirigida = candidato[
            "confianca_dirigida"
        ]

        if (
            "02H-D-F_dossie_dirigido"
            in fontes
            and "02H-D-C_calibracao_global"
            in fontes
        ):
            prioridade = (
                "prioridade_1_dirigido_e_global"
            )

        elif (
            "02H-D-F_dossie_dirigido"
            in fontes
            and confianca_dirigida
            in {
                "alta",
                "media_alta",
            }
        ):
            prioridade = (
                "prioridade_1_dirigido"
            )

        elif (
            classificacao
            == "candidato_forte_unico"
        ):
            prioridade = (
                "prioridade_2_forte_unico"
            )

        elif (
            classificacao
            == "candidato_forte_ambiguo"
        ):
            prioridade = (
                "prioridade_3_forte_ambiguo"
            )

        else:
            prioridade = (
                "prioridade_4_evidencia_fraca"
            )

        qualificado = (
            prioridade
            in {
                "prioridade_1_dirigido_e_global",
                "prioridade_1_dirigido",
                "prioridade_2_forte_unico",
            }
        )

        alinhado = (
            origem_na_fronteira
            and destino_na_fronteira
            and anos_crescentes
            and not mesma_unidade
        )

        registros.append({
            "codigo_origem": (
                candidato["codigo_origem"]
            ),
            "ano_origem": (
                candidato["ano_origem"]
            ),
            "id_episodio_origem": (
                id_origem
            ),
            "primeiro_ano_episodio_origem": (
                limpar(
                    episodio_origem.get(
                        "primeiro_ano"
                    )
                )
                if episodio_origem
                else ""
            ),
            "ultimo_ano_episodio_origem": (
                limpar(
                    episodio_origem.get(
                        "ultimo_ano"
                    )
                )
                if episodio_origem
                else ""
            ),
            "codigo_destino": (
                candidato["codigo_destino"]
            ),
            "ano_destino": (
                candidato["ano_destino"]
            ),
            "id_episodio_destino": (
                id_destino
            ),
            "primeiro_ano_episodio_destino": (
                limpar(
                    episodio_destino.get(
                        "primeiro_ano"
                    )
                )
                if episodio_destino
                else ""
            ),
            "ultimo_ano_episodio_destino": (
                limpar(
                    episodio_destino.get(
                        "ultimo_ano"
                    )
                )
                if episodio_destino
                else ""
            ),
            "fontes_candidatura": "|".join(
                sorted(fontes)
            ),
            "classificacao_calibrada": (
                classificacao
            ),
            "score_migracao": fmt(
                candidato[
                    "score_migracao"
                ]
            ),
            "margem_melhor_segundo": fmt(
                candidato[
                    "margem_melhor_segundo"
                ]
            ),
            "sobreposicao_linhas": fmt(
                candidato[
                    "sobreposicao_linhas"
                ]
            ),
            "similaridade_dimensional": fmt(
                candidato[
                    "similaridade_dimensional"
                ]
            ),
            "similaridade_header": fmt(
                candidato[
                    "similaridade_header"
                ]
            ),
            "fl_header_canonico_igual": (
                candidato[
                    "fl_header_canonico_igual"
                ]
            ),
            "tema_dirigido": (
                candidato[
                    "tema_dirigido"
                ]
            ),
            "confianca_dirigida": (
                confianca_dirigida
            ),
            "evidencia_dirigida": (
                candidato[
                    "evidencia_dirigida"
                ]
            ),
            "prioridade_revisao": (
                prioridade
            ),
            "fl_origem_no_fim_episodio": (
                "1"
                if origem_na_fronteira
                else "0"
            ),
            "fl_destino_no_inicio_episodio": (
                "1"
                if destino_na_fronteira
                else "0"
            ),
            "fl_anos_crescentes": (
                "1"
                if anos_crescentes
                else "0"
            ),
            "fl_mesmo_episodio": (
                "1"
                if mesma_unidade
                else "0"
            ),
            "fl_candidato_qualificado": (
                "1"
                if qualificado
                else "0"
            ),
            "fl_alinhado_aos_episodios": (
                "1"
                if alinhado
                else "0"
            ),
        })

    candidatos_qualificados = [
        row
        for row in registros
        if (
            row[
                "fl_candidato_qualificado"
            ]
            == "1"
            and row[
                "fl_alinhado_aos_episodios"
            ]
            == "1"
        )
    ]

    saidas_por_origem = Counter(
        row["id_episodio_origem"]
        for row in candidatos_qualificados
    )

    entradas_por_destino = Counter(
        row["id_episodio_destino"]
        for row in candidatos_qualificados
    )

    for row in registros:
        qtd_origem = saidas_por_origem[
            row["id_episodio_origem"]
        ]

        qtd_destino = entradas_por_destino[
            row["id_episodio_destino"]
        ]

        conflito_origem = (
            row[
                "fl_candidato_qualificado"
            ]
            == "1"
            and qtd_origem > 1
        )

        conflito_destino = (
            row[
                "fl_candidato_qualificado"
            ]
            == "1"
            and qtd_destino > 1
        )

        row[
            "qtd_candidatos_mesma_origem"
        ] = str(qtd_origem)

        row[
            "qtd_candidatos_mesmo_destino"
        ] = str(qtd_destino)

        row[
            "fl_conflito_origem"
        ] = (
            "1"
            if conflito_origem
            else "0"
        )

        row[
            "fl_conflito_destino"
        ] = (
            "1"
            if conflito_destino
            else "0"
        )

        if (
            row[
                "fl_alinhado_aos_episodios"
            ]
            != "1"
        ):
            status = (
                "revisar_desalinhamento_com_episodios"
            )

        elif (
            row[
                "fl_candidato_qualificado"
            ]
            != "1"
        ):
            status = (
                "evidencia_insuficiente_para_priorizacao"
            )

        elif conflito_origem and conflito_destino:
            status = (
                "revisar_conflito_origem_e_destino"
            )

        elif conflito_origem:
            status = (
                "revisar_conflito_de_origem"
            )

        elif conflito_destino:
            status = (
                "revisar_conflito_de_destino"
            )

        else:
            status = (
                "apto_para_revisao_final_sem_conflito"
            )

        row[
            "status_validacao"
        ] = status

        row[
            "status_decisao"
        ] = (
            "candidato_nao_aprovado"
        )

    prioritarios = [
        row
        for row in registros
        if row[
            "fl_candidato_qualificado"
        ]
        == "1"
    ]

    conflitos = [
        row
        for row in registros
        if (
            row[
                "status_validacao"
            ]
            != "apto_para_revisao_final_sem_conflito"
            and row[
                "status_validacao"
            ]
            != "evidencia_insuficiente_para_priorizacao"
        )
    ]

    arestas_limpas = [
        row
        for row in registros
        if row[
            "status_validacao"
        ]
        == "apto_para_revisao_final_sem_conflito"
    ]

    proximo = {
        row["id_episodio_origem"]: row
        for row in arestas_limpas
    }

    anterior = {
        row["id_episodio_destino"]: row
        for row in arestas_limpas
    }

    nos_arestas = {
        row["id_episodio_origem"]
        for row in arestas_limpas
    } | {
        row["id_episodio_destino"]
        for row in arestas_limpas
    }

    inicios = sorted(
        no
        for no in nos_arestas
        if no not in anterior
    )

    cadeias = []
    visitados = set()
    numero_cadeia = 0

    for inicio in inicios:
        numero_cadeia += 1
        atual = inicio
        episodios_cadeia = []
        arestas_cadeia = []
        ciclo = False

        while atual:
            if atual in episodios_cadeia:
                ciclo = True
                break

            episodios_cadeia.append(
                atual
            )

            visitados.add(
                atual
            )

            aresta = proximo.get(
                atual
            )

            if aresta is None:
                break

            arestas_cadeia.append(
                (
                    aresta[
                        "id_episodio_origem"
                    ]
                    + "->"
                    + aresta[
                        "id_episodio_destino"
                    ]
                )
            )

            atual = aresta[
                "id_episodio_destino"
            ]

        anos_inicio = []
        anos_fim = []
        codigos = []

        for episodio_id in episodios_cadeia:
            episodio = episodio_por_id.get(
                episodio_id,
                {},
            )

            anos_inicio.append(
                inteiro(
                    episodio.get(
                        "primeiro_ano"
                    )
                )
            )

            anos_fim.append(
                inteiro(
                    episodio.get(
                        "ultimo_ano"
                    )
                )
            )

            codigos.append(
                limpar(
                    episodio.get(
                        "codigo_recurso_refinado"
                    )
                )
            )

        cadeias.append({
            "id_cadeia_candidata": (
                f"cadeia_candidata_{numero_cadeia:03d}"
            ),
            "qtd_episodios": str(
                len(
                    episodios_cadeia
                )
            ),
            "qtd_migracoes": str(
                len(
                    arestas_cadeia
                )
            ),
            "primeiro_ano": str(
                min(anos_inicio)
                if anos_inicio
                else ""
            ),
            "ultimo_ano": str(
                max(anos_fim)
                if anos_fim
                else ""
            ),
            "episodios": "|".join(
                episodios_cadeia
            ),
            "codigos_editoriais": "|".join(
                codigos
            ),
            "arestas": "|".join(
                arestas_cadeia
            ),
            "fl_ciclo_detectado": (
                "1" if ciclo else "0"
            ),
            "status_cadeia": (
                "candidata_aguarda_aprovacao_humana"
            ),
        })

    nos_nao_visitados = (
        nos_arestas
        - visitados
    )

    if nos_nao_visitados:
        erros.append(
            "nos_de_arestas_sem_cadeia:"
            + "|".join(
                sorted(
                    nos_nao_visitados
                )
            )
        )

    campos_candidatos = [
        "codigo_origem",
        "ano_origem",
        "id_episodio_origem",
        "primeiro_ano_episodio_origem",
        "ultimo_ano_episodio_origem",
        "codigo_destino",
        "ano_destino",
        "id_episodio_destino",
        "primeiro_ano_episodio_destino",
        "ultimo_ano_episodio_destino",
        "fontes_candidatura",
        "classificacao_calibrada",
        "score_migracao",
        "margem_melhor_segundo",
        "sobreposicao_linhas",
        "similaridade_dimensional",
        "similaridade_header",
        "fl_header_canonico_igual",
        "tema_dirigido",
        "confianca_dirigida",
        "evidencia_dirigida",
        "prioridade_revisao",
        "fl_origem_no_fim_episodio",
        "fl_destino_no_inicio_episodio",
        "fl_anos_crescentes",
        "fl_mesmo_episodio",
        "fl_candidato_qualificado",
        "fl_alinhado_aos_episodios",
        "qtd_candidatos_mesma_origem",
        "qtd_candidatos_mesmo_destino",
        "fl_conflito_origem",
        "fl_conflito_destino",
        "status_validacao",
        "status_decisao",
    ]

    campos_cadeias = [
        "id_cadeia_candidata",
        "qtd_episodios",
        "qtd_migracoes",
        "primeiro_ano",
        "ultimo_ano",
        "episodios",
        "codigos_editoriais",
        "arestas",
        "fl_ciclo_detectado",
        "status_cadeia",
    ]

    escrever_csv_atomico(
        ARQ_CANDIDATOS,
        registros,
        campos_candidatos,
    )

    escrever_csv_atomico(
        ARQ_PRIORITARIOS,
        prioritarios,
        campos_candidatos,
    )

    escrever_csv_atomico(
        ARQ_CONFLITOS,
        conflitos,
        campos_candidatos,
    )

    escrever_csv_atomico(
        ARQ_CADEIAS,
        cadeias,
        campos_cadeias,
    )

    contagem_prioridades = Counter(
        row["prioridade_revisao"]
        for row in registros
    )

    contagem_status = Counter(
        row["status_validacao"]
        for row in registros
    )

    duplicados_fontes = sum(
        1
        for row in registros
        if (
            "02H-D-C_calibracao_global"
            in row[
                "fontes_candidatura"
            ]
            and "02H-D-F_dossie_dirigido"
            in row[
                "fontes_candidatura"
            ]
        )
    )

    ciclos = sum(
        1
        for row in cadeias
        if row[
            "fl_ciclo_detectado"
        ]
        == "1"
    )

    criterios = {
        "152_episodios_carregados": (
            len(episodios) == 152
        ),
        "80_candidatos_calibrados_lidos": (
            len(calibradas) == 80
        ),
        "6_migracoes_dirigidas_lidas": (
            len(dirigidas) == 6
        ),
        "todos_candidatos_mapeados_para_episodios": (
            all(
                row[
                    "id_episodio_origem"
                ]
                and row[
                    "id_episodio_destino"
                ]
                for row in registros
            )
        ),
        "nenhuma_migracao_aprovada_automaticamente": (
            all(
                row[
                    "status_decisao"
                ]
                == "candidato_nao_aprovado"
                for row in registros
            )
        ),
        "zero_ciclos_nas_cadeias": (
            ciclos == 0
        ),
        "nenhum_erro": (
            len(erros) == 0
        ),
    }

    status = (
        "APROVADO_INVENTARIO_DE_MIGRACOES_PARA_CURADORIA_FINAL_SECAO_02"
        if all(
            criterios.values()
        )
        else "REVISAR_CONSOLIDACAO_DAS_MIGRACOES_SECAO_02"
    )

    resumo = [{
        "qtd_episodios": str(
            len(episodios)
        ),
        "qtd_candidatos_calibrados_entrada": str(
            len(calibradas)
        ),
        "qtd_migracoes_dirigidas_entrada": str(
            len(dirigidas)
        ),
        "qtd_candidatos_unicos_consolidados": str(
            len(registros)
        ),
        "qtd_candidatos_presentes_nas_duas_fontes": str(
            duplicados_fontes
        ),
        "qtd_candidatos_prioritarios": str(
            len(prioritarios)
        ),
        "qtd_candidatos_sem_conflito": str(
            len(arestas_limpas)
        ),
        "qtd_candidatos_com_conflito_ou_desalinhamento": str(
            len(conflitos)
        ),
        "qtd_cadeias_candidatas": str(
            len(cadeias)
        ),
        "qtd_ciclos": str(
            ciclos
        ),
        "prioridades_json": json.dumps(
            dict(
                sorted(
                    contagem_prioridades.items()
                )
            ),
            ensure_ascii=False,
        ),
        "status_validacao_json": json.dumps(
            dict(
                sorted(
                    contagem_status.items()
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
        "# Consolidação Global das Migrações — Seção 2",
        "",
        f"Data UTC: {agora_utc()}",
        "",
        f"Status: **{status}**",
        "",
        "## Resultado",
        "",
        f"- Episódios internos: {len(episodios)}",
        (
            f"- Candidatos calibrados recebidos: "
            f"{len(calibradas)}"
        ),
        (
            f"- Migrações dirigidas recebidas: "
            f"{len(dirigidas)}"
        ),
        (
            f"- Candidatos únicos consolidados: "
            f"{len(registros)}"
        ),
        (
            f"- Candidatos presentes nas duas fontes: "
            f"{duplicados_fontes}"
        ),
        (
            f"- Candidatos prioritários: "
            f"{len(prioritarios)}"
        ),
        (
            f"- Candidatos prioritários sem conflito: "
            f"{len(arestas_limpas)}"
        ),
        (
            f"- Conflitos ou desalinhamentos: "
            f"{len(conflitos)}"
        ),
        (
            f"- Cadeias candidatas: "
            f"{len(cadeias)}"
        ),
        f"- Ciclos: {ciclos}",
        f"- Erros: {len(erros)}",
        "",
        "## Interpretação",
        "",
        (
            "Os candidatos foram ligados aos 152 episódios "
            "semânticos internos."
        ),
        (
            "Uma migração somente foi priorizada quando veio "
            "do dossiê dirigido ou foi classificada como "
            "candidato forte único pela calibração global."
        ),
        (
            "Conflitos de origem e destino permanecem separados "
            "para análise humana."
        ),
        (
            "As cadeias são apenas propostas de séries históricas."
        ),
        (
            "Nenhuma migração foi aprovada automaticamente."
        ),
        (
            "Nenhum CSV bruto ou tratado foi alterado."
        ),
        "",
        "## Prioridades",
        "",
    ]

    for nome, quantidade in sorted(
        contagem_prioridades.items()
    ):
        linhas_qa.append(
            f"- {nome}: {quantidade}"
        )

    linhas_qa.extend([
        "",
        "## Status de validação",
        "",
    ])

    for nome, quantidade in sorted(
        contagem_status.items()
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
        "BLOCO 02H-E-A — CONSOLIDAÇÃO GLOBAL DAS MIGRAÇÕES",
        "=" * 90,
        f"Data UTC: {agora_utc()}",
        f"Status: {status}",
        "",
        "RESUMO",
        "-" * 90,
        f"Episódios: {len(episodios)}",
        f"Candidatos únicos: {len(registros)}",
        f"Prioritários: {len(prioritarios)}",
        f"Sem conflito: {len(arestas_limpas)}",
        f"Conflitos/desalinhamentos: {len(conflitos)}",
        f"Cadeias candidatas: {len(cadeias)}",
        f"Erros: {len(erros)}",
        "",
        "CANDIDATOS PRIORITÁRIOS",
        "=" * 90,
    ]

    for row in sorted(
        prioritarios,
        key=lambda item: (
            item["prioridade_revisao"],
            inteiro(
                item["ano_origem"]
            ),
            item["codigo_origem"],
            item["codigo_destino"],
        ),
    ):
        relatorio.extend([
            "",
            (
                f"{row['id_episodio_origem']} "
                f"({row['codigo_origem']}/{row['ano_origem']})"
            ),
            "  ->",
            (
                f"{row['id_episodio_destino']} "
                f"({row['codigo_destino']}/{row['ano_destino']})"
            ),
            (
                f"  prioridade: "
                f"{row['prioridade_revisao']}"
            ),
            (
                f"  status: "
                f"{row['status_validacao']}"
            ),
            (
                f"  fontes: "
                f"{row['fontes_candidatura']}"
            ),
            (
                f"  score: "
                f"{row['score_migracao']}"
            ),
            (
                f"  margem: "
                f"{row['margem_melhor_segundo']}"
            ),
            (
                f"  sobreposição de linhas: "
                f"{row['sobreposicao_linhas']}"
            ),
            (
                f"  tema dirigido: "
                f"{row['tema_dirigido'] or '-'}"
            ),
            (
                f"  evidência dirigida: "
                f"{row['evidencia_dirigida'] or '-'}"
            ),
        ])

    relatorio.extend([
        "",
        "",
        "CONFLITOS E DESALINHAMENTOS",
        "=" * 90,
    ])

    if conflitos:
        for row in conflitos:
            relatorio.extend([
                "",
                (
                    f"{row['id_episodio_origem']} -> "
                    f"{row['id_episodio_destino']}"
                ),
                (
                    f"  {row['codigo_origem']}/"
                    f"{row['ano_origem']} -> "
                    f"{row['codigo_destino']}/"
                    f"{row['ano_destino']}"
                ),
                (
                    f"  status: "
                    f"{row['status_validacao']}"
                ),
                (
                    f"  candidatos mesma origem: "
                    f"{row['qtd_candidatos_mesma_origem']}"
                ),
                (
                    f"  candidatos mesmo destino: "
                    f"{row['qtd_candidatos_mesmo_destino']}"
                ),
            ])

    else:
        relatorio.append(
            "Nenhum conflito ou desalinhamento."
        )

    relatorio.extend([
        "",
        "",
        "CADEIAS CANDIDATAS",
        "=" * 90,
    ])

    for row in cadeias:
        relatorio.extend([
            "",
            (
                f"{row['id_cadeia_candidata']} | "
                f"{row['primeiro_ano']}–{row['ultimo_ano']}"
            ),
            (
                f"  episódios: "
                f"{row['episodios']}"
            ),
            (
                f"  códigos: "
                f"{row['codigos_editoriais']}"
            ),
            (
                f"  arestas: "
                f"{row['arestas']}"
            ),
        ])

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
            f"episodios={len(episodios)} | "
            f"calibradas={len(calibradas)} | "
            f"dirigidas={len(dirigidas)} | "
            f"unicas={len(registros)} | "
            f"prioritarias={len(prioritarios)} | "
            f"sem_conflito={len(arestas_limpas)} | "
            f"conflitos={len(conflitos)} | "
            f"cadeias={len(cadeias)} | "
            f"erros={len(erros)} | "
            f"status={status}\n"
        )

    print()
    print(
        "[OK] Consolidacao global concluida."
    )
    print(
        f"[OK] Episodios: {len(episodios)}"
    )
    print(
        f"[OK] Candidatos calibrados: "
        f"{len(calibradas)}"
    )
    print(
        f"[OK] Migracoes dirigidas: "
        f"{len(dirigidas)}"
    )
    print(
        f"[OK] Candidatos unicos: "
        f"{len(registros)}"
    )
    print(
        f"[OK] Candidatos prioritarios: "
        f"{len(prioritarios)}"
    )
    print(
        f"[OK] Sem conflito: "
        f"{len(arestas_limpas)}"
    )
    print(
        f"[OK] Conflitos/desalinhamentos: "
        f"{len(conflitos)}"
    )
    print(
        f"[OK] Cadeias candidatas: "
        f"{len(cadeias)}"
    )
    print(
        f"[OK] Erros: {len(erros)}"
    )
    print(f"[OK] Status: {status}")
    print(
        f"[OK] Candidatos: "
        f"{ARQ_CANDIDATOS}"
    )
    print(
        f"[OK] Prioritarios: "
        f"{ARQ_PRIORITARIOS}"
    )
    print(
        f"[OK] Conflitos: "
        f"{ARQ_CONFLITOS}"
    )
    print(
        f"[OK] Cadeias: "
        f"{ARQ_CADEIAS}"
    )
    print(
        f"[OK] Relatorio: "
        f"{ARQ_RELATORIO}"
    )
    print(f"[OK] QA: {ARQ_QA}")


if __name__ == "__main__":
    main()
