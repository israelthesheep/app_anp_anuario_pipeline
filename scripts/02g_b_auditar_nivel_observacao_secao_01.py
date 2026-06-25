from __future__ import annotations

import csv
import json
import os
import re
import unicodedata
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path


BASE = Path(os.environ["ANP_BASE_DIR"]).expanduser().resolve()

DATASET_DIR = (
    BASE
    / "30_datasets_tratados"
    / "anp_anuario_estatistico"
)

CURADO_DIR = (
    DATASET_DIR
    / "01_tratado_kaggle"
    / "_curado_secao_01"
)

CATALOGO_DIR = DATASET_DIR / "catalogo"

APP_DIR = (
    BASE
    / "10_apps_publicaveis"
    / "app_anp_anuario_pipeline"
)

LOG_DIR = APP_DIR / "logs"

ARQ_CANDIDATOS = (
    CATALOGO_DIR
    / "anp_anuario_candidatos_nivel_observacao_secao_01.csv"
)

ARQ_OCORRENCIAS = (
    CATALOGO_DIR
    / "anp_anuario_ocorrencias_nivel_observacao_secao_01.csv"
)

ARQ_RESUMO = (
    CATALOGO_DIR
    / "anp_anuario_resumo_auditoria_nivel_observacao_secao_01.csv"
)

ARQ_QA = (
    CATALOGO_DIR
    / "anp_anuario_qa_auditoria_nivel_observacao_secao_01.md"
)

ARQ_LOG = (
    LOG_DIR
    / "bloco_02g_b_auditoria_nivel_observacao_secao_01.log"
)

csv.field_size_limit(
    100 * 1024 * 1024
)

AGREGADOS_EXPLICITOS = {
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

SUBREGIOES_CONSERVADORAS = {
    "africa central",
    "africa ocidental",
    "africa oriental",
    "africa setentrional",
    "africa austral",
    "america central",
    "america do norte",
    "america do sul",
    "americas central e do sul",
    "asia central",
    "asia oriental",
    "asia meridional",
    "asia ocidental",
    "sudeste asiatico",
    "europa central",
    "europa oriental",
    "europa ocidental",
    "europa setentrional",
    "europa meridional",
    "oriente medio",
    "asia pacifico",
    "europa e eurasia",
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


def codigo_por_arquivo(
    caminho: Path,
) -> str:
    match = re.search(
        r"tabela_(\d+)_(\d+)\.csv$",
        caminho.name,
        flags=re.IGNORECASE,
    )

    if not match:
        return caminho.stem

    return (
        f"Tabela {match.group(1)}."
        f"{match.group(2)}"
    )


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
                delimiter=",",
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


def classificar_confianca(
    motivos: set[str],
) -> str:
    motivos_altos = {
        "rotulo_tambem_usado_como_regiao_geografica",
        "rotulo_subregional_explicito",
    }

    if motivos & motivos_altos:
        return "alta"

    if motivos:
        return "media"

    return "baixa"


def main() -> None:
    CATALOGO_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    LOG_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    arquivos = sorted(
        CURADO_DIR.glob(
            "anp_anuario_curado_secao_01_*.csv"
        )
    )

    if not arquivos:
        print(
            f"[ERRO] Nenhum arquivo curado encontrado em: "
            f"{CURADO_DIR}"
        )
        return

    registros = []
    erros = []

    for indice, caminho in enumerate(
        arquivos,
        start=1,
    ):
        codigo = codigo_por_arquivo(
            caminho
        )

        try:
            linhas = ler_csv(
                caminho
            )

        except Exception as exc:
            erros.append(
                f"erro_leitura:{caminho.name}:"
                f"{type(exc).__name__}:{exc}"
            )
            continue

        for numero_linha, row in enumerate(
            linhas,
            start=2,
        ):
            registros.append({
                **row,
                "_codigo_recurso": codigo,
                "_arquivo_curado": caminho.name,
                "_numero_linha": str(
                    numero_linha
                ),
            })

        print(
            f"[PROGRESSO] "
            f"{indice}/{len(arquivos)} | "
            f"{codigo} | "
            f"linhas={len(linhas)}"
        )

    regioes_globais = {
        normalizar(
            row.get("regiao_geografica")
        )
        for row in registros
        if normalizar(
            row.get("regiao_geografica")
        )
    }

    tipos_por_rotulo: dict[
        str,
        set[str],
    ] = defaultdict(set)

    exibicoes_por_rotulo: dict[
        str,
        Counter,
    ] = defaultdict(Counter)

    for row in registros:
        rotulo = (
            limpar(
                row.get(
                    "entidade_observacao"
                )
            )
            or limpar(
                row.get("pais")
            )
        )

        rotulo_norm = normalizar(
            rotulo
        )

        if not rotulo_norm:
            continue

        tipos_por_rotulo[
            rotulo_norm
        ].add(
            limpar(
                row.get(
                    "tipo_identidade"
                )
            )
        )

        exibicoes_por_rotulo[
            rotulo_norm
        ][rotulo] += 1

    ocorrencias = []

    for row in registros:
        tipo_identidade = limpar(
            row.get("tipo_identidade")
        )

        nivel_observacao = limpar(
            row.get("nivel_observacao")
        )

        if (
            tipo_identidade != "pais_ano"
            and nivel_observacao != "pais"
        ):
            continue

        rotulo = (
            limpar(
                row.get(
                    "entidade_observacao"
                )
            )
            or limpar(
                row.get("pais")
            )
        )

        rotulo_norm = normalizar(
            rotulo
        )

        motivos = set()

        if (
            rotulo_norm
            in regioes_globais
        ):
            motivos.add(
                "rotulo_tambem_usado_como_regiao_geografica"
            )

        if (
            rotulo_norm
            in SUBREGIOES_CONSERVADORAS
        ):
            motivos.add(
                "rotulo_subregional_explicito"
            )

        if (
            rotulo_norm
            in AGREGADOS_EXPLICITOS
        ):
            motivos.add(
                "rotulo_agregado_explicito"
            )

        tipos_observados = (
            tipos_por_rotulo.get(
                rotulo_norm,
                set(),
            )
        )

        if len(tipos_observados) > 1:
            motivos.add(
                "rotulo_com_multiplos_tipos_identidade"
            )

        if not motivos:
            continue

        ocorrencias.append({
            "codigo_recurso": row[
                "_codigo_recurso"
            ],
            "arquivo_curado": row[
                "_arquivo_curado"
            ],
            "numero_linha": row[
                "_numero_linha"
            ],
            "id_identidade_observacao": (
                limpar(
                    row.get(
                        "id_identidade_observacao"
                    )
                )
            ),
            "tipo_identidade_atual": (
                tipo_identidade
            ),
            "nivel_observacao_atual": (
                nivel_observacao
            ),
            "entidade_observacao": (
                rotulo
            ),
            "entidade_normalizada": (
                rotulo_norm
            ),
            "bloco": limpar(
                row.get("bloco")
            ),
            "regiao_geografica": limpar(
                row.get(
                    "regiao_geografica"
                )
            ),
            "pais": limpar(
                row.get("pais")
            ),
            "ano": limpar(
                row.get("ano")
            ),
            "ano_anuario_selecionado": (
                limpar(
                    row.get(
                        "ano_anuario_selecionado"
                    )
                )
            ),
            "motivos_candidatura": (
                "|".join(
                    sorted(motivos)
                )
            ),
            "confianca_candidatura": (
                classificar_confianca(
                    motivos
                )
            ),
            "tipos_identidade_observados_rotulo": (
                "|".join(
                    sorted(
                        tipos_observados
                    )
                )
            ),
            "decisao_proposta": (
                "revisar_como_agregado_"
                "regional_ou_subregional"
            ),
            "status": (
                "diagnostico_sem_alteracao"
            ),
        })

    agregados: dict[
        str,
        dict[str, object],
    ] = {}

    for row in ocorrencias:
        rotulo_norm = row[
            "entidade_normalizada"
        ]

        if rotulo_norm not in agregados:
            agregados[
                rotulo_norm
            ] = {
                "rotulos": Counter(),
                "series": set(),
                "arquivos": set(),
                "anos": set(),
                "regioes": set(),
                "motivos": set(),
                "confiancas": set(),
                "ids": set(),
            }

        grupo = agregados[
            rotulo_norm
        ]

        grupo["rotulos"][
            row["entidade_observacao"]
        ] += 1

        grupo["series"].add(
            row["codigo_recurso"]
        )

        grupo["arquivos"].add(
            row["arquivo_curado"]
        )

        grupo["anos"].add(
            row["ano"]
        )

        if row["regiao_geografica"]:
            grupo["regioes"].add(
                row["regiao_geografica"]
            )

        grupo["motivos"].update(
            filtro
            for filtro in row[
                "motivos_candidatura"
            ].split("|")
            if filtro
        )

        grupo["confiancas"].add(
            row[
                "confianca_candidatura"
            ]
        )

        grupo["ids"].add(
            row[
                "id_identidade_observacao"
            ]
        )

    candidatos = []

    for rotulo_norm, grupo in sorted(
        agregados.items()
    ):
        rotulo_principal = (
            grupo["rotulos"]
            .most_common(1)[0][0]
        )

        confianca = (
            "alta"
            if "alta"
            in grupo["confiancas"]
            else "media"
        )

        candidatos.append({
            "entidade_normalizada": (
                rotulo_norm
            ),
            "entidade_principal": (
                rotulo_principal
            ),
            "variantes_exibicao_json": (
                json.dumps(
                    dict(
                        sorted(
                            grupo[
                                "rotulos"
                            ].items()
                        )
                    ),
                    ensure_ascii=False,
                )
            ),
            "qtd_identidades": str(
                len(
                    grupo["ids"]
                )
            ),
            "qtd_series": str(
                len(
                    grupo["series"]
                )
            ),
            "series": "|".join(
                sorted(
                    grupo["series"]
                )
            ),
            "arquivos": "|".join(
                sorted(
                    grupo["arquivos"]
                )
            ),
            "anos": "|".join(
                sorted(
                    grupo["anos"],
                    key=inteiro,
                )
            ),
            "regioes_pai": "|".join(
                sorted(
                    grupo["regioes"]
                )
            ),
            "motivos_candidatura": (
                "|".join(
                    sorted(
                        grupo["motivos"]
                    )
                )
            ),
            "confianca_candidatura": (
                confianca
            ),
            "nivel_atual": "pais",
            "nivel_candidato": (
                "agregado_subregional"
            ),
            "status_decisao": (
                "pendente_revisao_semantica"
            ),
        })

    resumo_por_serie: dict[
        str,
        Counter,
    ] = defaultdict(Counter)

    rotulos_por_serie: dict[
        str,
        set[str],
    ] = defaultdict(set)

    for row in registros:
        codigo = row[
            "_codigo_recurso"
        ]

        resumo_por_serie[
            codigo
        ]["linhas"] += 1

        if (
            limpar(
                row.get("tipo_identidade")
            )
            == "pais_ano"
        ):
            resumo_por_serie[
                codigo
            ]["pais_ano"] += 1

    for row in ocorrencias:
        codigo = row[
            "codigo_recurso"
        ]

        resumo_por_serie[
            codigo
        ]["ocorrencias_candidatas"] += 1

        if (
            row[
                "confianca_candidatura"
            ]
            == "alta"
        ):
            resumo_por_serie[
                codigo
            ]["alta"] += 1
        else:
            resumo_por_serie[
                codigo
            ]["media"] += 1

        rotulos_por_serie[
            codigo
        ].add(
            row[
                "entidade_normalizada"
            ]
        )

    resumo = []

    for codigo in sorted(
        resumo_por_serie
    ):
        contagem = resumo_por_serie[
            codigo
        ]

        resumo.append({
            "codigo_recurso": codigo,
            "qtd_linhas_curadas": str(
                contagem["linhas"]
            ),
            "qtd_pais_ano": str(
                contagem["pais_ano"]
            ),
            "qtd_ocorrencias_candidatas": str(
                contagem[
                    "ocorrencias_candidatas"
                ]
            ),
            "qtd_rotulos_candidatos": str(
                len(
                    rotulos_por_serie[
                        codigo
                    ]
                )
            ),
            "qtd_alta_confianca": str(
                contagem["alta"]
            ),
            "qtd_media_confianca": str(
                contagem["media"]
            ),
        })

    ids = [
        limpar(
            row.get(
                "id_identidade_observacao"
            )
        )
        for row in registros
    ]

    ids_validos = [
        valor
        for valor in ids
        if valor
    ]

    duplicidades_id = {
        valor: quantidade
        for valor, quantidade
        in Counter(
            ids_validos
        ).items()
        if quantidade > 1
    }

    criterios = {
        "oito_arquivos_curados": (
            len(arquivos) == 8
        ),
        "8520_linhas_curadas": (
            len(registros) == 8520
        ),
        "8520_ids_preenchidos": (
            len(ids_validos) == 8520
        ),
        "zero_ids_duplicados": (
            len(duplicidades_id)
            == 0
        ),
        "nenhum_erro": (
            len(erros) == 0
        ),
    }

    if not all(
        criterios.values()
    ):
        status = (
            "REVISAR_EXECUCAO_AUDITORIA"
        )

    elif candidatos:
        status = (
            "APROVADO_DIAGNOSTICO_COM_"
            "CANDIDATOS_SEMANTICOS"
        )

    else:
        status = (
            "APROVADO_SEM_CANDIDATOS_"
            "SEMANTICOS"
        )

    campos_candidatos = [
        "entidade_normalizada",
        "entidade_principal",
        "variantes_exibicao_json",
        "qtd_identidades",
        "qtd_series",
        "series",
        "arquivos",
        "anos",
        "regioes_pai",
        "motivos_candidatura",
        "confianca_candidatura",
        "nivel_atual",
        "nivel_candidato",
        "status_decisao",
    ]

    campos_ocorrencias = [
        "codigo_recurso",
        "arquivo_curado",
        "numero_linha",
        "id_identidade_observacao",
        "tipo_identidade_atual",
        "nivel_observacao_atual",
        "entidade_observacao",
        "entidade_normalizada",
        "bloco",
        "regiao_geografica",
        "pais",
        "ano",
        "ano_anuario_selecionado",
        "motivos_candidatura",
        "confianca_candidatura",
        "tipos_identidade_observados_rotulo",
        "decisao_proposta",
        "status",
    ]

    campos_resumo = [
        "codigo_recurso",
        "qtd_linhas_curadas",
        "qtd_pais_ano",
        "qtd_ocorrencias_candidatas",
        "qtd_rotulos_candidatos",
        "qtd_alta_confianca",
        "qtd_media_confianca",
    ]

    escrever_csv_atomico(
        ARQ_CANDIDATOS,
        candidatos,
        campos_candidatos,
    )

    escrever_csv_atomico(
        ARQ_OCORRENCIAS,
        ocorrencias,
        campos_ocorrencias,
    )

    escrever_csv_atomico(
        ARQ_RESUMO,
        resumo,
        campos_resumo,
    )

    linhas = []
    linhas.append(
        "# Auditoria Semântica do Nível da Observação — Seção 1"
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
        f"- Arquivos curados analisados: "
        f"{len(arquivos)}"
    )
    linhas.append(
        f"- Linhas curadas analisadas: "
        f"{len(registros)}"
    )
    linhas.append(
        f"- Rótulos candidatos: "
        f"{len(candidatos)}"
    )
    linhas.append(
        f"- Ocorrências candidatas: "
        f"{len(ocorrencias)}"
    )
    linhas.append(
        f"- IDs duplicados: "
        f"{len(duplicidades_id)}"
    )
    linhas.append(
        f"- Erros: {len(erros)}"
    )
    linhas.append("")
    linhas.append(
        "## Candidatos encontrados"
    )
    linhas.append("")

    for row in candidatos:
        linhas.append(
            f"- `{row['entidade_principal']}` | "
            f"identidades: {row['qtd_identidades']} | "
            f"séries: {row['series']} | "
            f"regiões-pai: "
            f"{row['regioes_pai'] or 'não informado'} | "
            f"confiança: "
            f"{row['confianca_candidatura']}"
        )

    linhas.append("")
    linhas.append("## Interpretação")
    linhas.append("")
    linhas.append(
        "Os candidatos permanecem classificados como "
        "país nos arquivos atuais."
    )
    linhas.append(
        "Nenhuma correção foi aplicada nesta etapa."
    )
    linhas.append(
        "Rótulos de alta confiança devem ser revisados "
        "antes da publicação da Seção 1."
    )
    linhas.append(
        "A correção futura deverá preservar os valores "
        "originais e alterar apenas a representação curada."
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

    if duplicidades_id:
        linhas.append("")
        linhas.append(
            "## IDs duplicados"
        )
        linhas.append("")

        for valor, quantidade in sorted(
            duplicidades_id.items()
        ):
            linhas.append(
                f"- {valor}: {quantidade}"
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
            f"arquivos={len(arquivos)} | "
            f"linhas={len(registros)} | "
            f"rotulos_candidatos={len(candidatos)} | "
            f"ocorrencias={len(ocorrencias)} | "
            f"ids_duplicados={len(duplicidades_id)} | "
            f"erros={len(erros)} | "
            f"status={status}\n"
        )

    print()
    print(
        "[OK] Auditoria semantica concluida."
    )
    print(
        f"[OK] Arquivos analisados: "
        f"{len(arquivos)}"
    )
    print(
        f"[OK] Linhas analisadas: "
        f"{len(registros)}"
    )
    print(
        f"[OK] Rotulos candidatos: "
        f"{len(candidatos)}"
    )
    print(
        f"[OK] Ocorrencias candidatas: "
        f"{len(ocorrencias)}"
    )
    print(
        f"[OK] IDs duplicados: "
        f"{len(duplicidades_id)}"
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
        f"[OK] Ocorrencias: "
        f"{ARQ_OCORRENCIAS}"
    )
    print(
        f"[OK] Resumo: "
        f"{ARQ_RESUMO}"
    )
    print(f"[OK] QA: {ARQ_QA}")
    print(f"[OK] Log: {ARQ_LOG}")


if __name__ == "__main__":
    main()
