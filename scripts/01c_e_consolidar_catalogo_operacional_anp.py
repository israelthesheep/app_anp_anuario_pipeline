from __future__ import annotations

import csv
import os
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path


BASE = Path(os.environ["ANP_BASE_DIR"]).expanduser().resolve()

CATALOGO_DIR = (
    BASE
    / "30_datasets_tratados"
    / "anp_anuario_estatistico"
    / "catalogo"
)

ARQ_CATALOGO_FISICO = (
    CATALOGO_DIR
    / "anp_anuario_links_recursos_download_fisico.csv"
)

ARQ_PREFLIGHT = (
    CATALOGO_DIR
    / "anp_anuario_preflight_completo.csv"
)

ARQ_OPERACIONAL = (
    CATALOGO_DIR
    / "anp_anuario_links_recursos_download_operacional.csv"
)

ARQ_INDISPONIVEIS = (
    CATALOGO_DIR
    / "anp_anuario_recursos_indisponiveis_fonte.csv"
)

ARQ_QA = (
    CATALOGO_DIR
    / "anp_anuario_qa_catalogo_operacional.md"
)

ANOS_ESPERADOS = {
    "2025",
    "2024",
    "2023",
    "2022",
    "2021",
    "2020",
    "2019",
    "2018",
}


def agora_utc() -> str:
    return (
        datetime.now(timezone.utc)
        .replace(microsecond=0)
        .isoformat()
    )


def limpar(valor: str | None) -> str:
    return "" if valor is None else str(valor).strip()


def ler_csv(caminho: Path) -> list[dict[str, str]]:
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


def escrever_csv(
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
        )
        writer.writeheader()
        writer.writerows(registros)

    temporario.replace(caminho)


def chave_semantica(
    row: dict[str, str],
) -> tuple[str, str, str]:
    return (
        limpar(row.get("ano_anuario")),
        limpar(row.get("secao_numero_curado")),
        limpar(row.get("codigo_recurso_curado")),
    )


def main() -> None:
    print(f"[INFO] BASE: {BASE}")
    print(f"[INFO] Catalogo fisico: {ARQ_CATALOGO_FISICO}")
    print(f"[INFO] Preflight: {ARQ_PREFLIGHT}")

    if not ARQ_CATALOGO_FISICO.exists():
        print("[ERRO] Catalogo fisico nao encontrado.")
        return

    if not ARQ_PREFLIGHT.exists():
        print("[ERRO] Preflight completo nao encontrado.")
        return

    catalogo = ler_csv(ARQ_CATALOGO_FISICO)
    preflight = ler_csv(ARQ_PREFLIGHT)

    preflight_por_id = {
        limpar(row.get("id_recurso")): row
        for row in preflight
        if limpar(row.get("id_recurso"))
    }

    metadados_por_chave: dict[
        tuple[str, str, str],
        list[dict[str, str]],
    ] = defaultdict(list)

    for row in catalogo:
        if limpar(
            row.get("tipo_recurso_final")
        ) == "metadados":
            metadados_por_chave[
                chave_semantica(row)
            ].append(row)

    operacionais: list[dict[str, str]] = []
    indisponiveis: list[dict[str, str]] = []
    inconsistencias: list[str] = []

    campos_preflight_operacional = [
        "status_disponibilidade_download",
        "resultado_preflight_operacional",
        "status_http_preflight",
        "content_type_preflight",
        "assinatura_preflight",
        "encoding_amostra_preflight",
        "tamanho_total_estimado_bytes",
        "hash_sha256_amostra_preflight",
        "url_final_preflight",
        "data_preflight_utc",
    ]

    campos_indisponibilidade = [
        "tipo_indisponibilidade",
        "motivo_indisponibilidade",
        "resultado_preflight",
        "detalhe_preflight",
        "status_http_preflight",
        "content_type_preflight",
        "assinatura_preflight",
        "tamanho_total_estimado_bytes",
        "hash_sha256_amostra",
        "id_metadado_correspondente",
        "url_metadado_correspondente",
        "hash_amostra_metadado",
        "tamanho_metadado_bytes",
        "fl_hash_amostra_igual_metadado",
        "fl_tamanho_igual_metadado",
    ]

    for row in catalogo:
        id_recurso = limpar(
            row.get("id_recurso")
        )

        teste = preflight_por_id.get(
            id_recurso
        )

        if teste is None:
            inconsistencias.append(
                f"sem_preflight:{id_recurso}"
            )
            continue

        resultado = limpar(
            teste.get("resultado_preflight")
        )

        if resultado == "ok":
            operacionais.append({
                **row,
                "status_disponibilidade_download": (
                    "disponivel"
                ),
                "resultado_preflight_operacional": (
                    resultado
                ),
                "status_http_preflight": limpar(
                    teste.get("status_http")
                ),
                "content_type_preflight": limpar(
                    teste.get("content_type")
                ),
                "assinatura_preflight": limpar(
                    teste.get(
                        "assinatura_detectada"
                    )
                ),
                "encoding_amostra_preflight": limpar(
                    teste.get("encoding_amostra")
                ),
                "tamanho_total_estimado_bytes": limpar(
                    teste.get(
                        "tamanho_total_estimado_bytes"
                    )
                ),
                "hash_sha256_amostra_preflight": limpar(
                    teste.get(
                        "hash_sha256_amostra"
                    )
                ),
                "url_final_preflight": limpar(
                    teste.get("url_final")
                ),
                "data_preflight_utc": limpar(
                    teste.get("data_teste_utc")
                ),
            })
            continue

        ano = limpar(row.get("ano_anuario"))
        secao = limpar(
            row.get("secao_numero_curado")
        )
        tipo = limpar(
            row.get("tipo_recurso_final")
        )
        extensao = limpar(
            row.get("extensao_fisica_final")
        ).lower()
        assinatura = limpar(
            teste.get("assinatura_detectada")
        )
        content_type = limpar(
            teste.get("content_type")
        ).lower()

        defeito_csv_pdf = (
            ano == "2021"
            and secao == "4"
            and tipo == "dataset"
            and extensao == ".csv"
            and assinatura == "pdf"
            and "application/pdf" in content_type
        )

        if defeito_csv_pdf:
            chave = chave_semantica(row)

            candidatos_metadados = (
                metadados_por_chave.get(
                    chave,
                    [],
                )
            )

            metadado = (
                candidatos_metadados[0]
                if candidatos_metadados
                else None
            )

            id_metadado = ""
            url_metadado = ""
            hash_metadado = ""
            tamanho_metadado = ""
            hash_igual = ""
            tamanho_igual = ""

            if metadado is not None:
                id_metadado = limpar(
                    metadado.get("id_recurso")
                )
                url_metadado = limpar(
                    metadado.get("url_recurso")
                )

                teste_metadado = (
                    preflight_por_id.get(
                        id_metadado
                    )
                )

                if teste_metadado is not None:
                    hash_metadado = limpar(
                        teste_metadado.get(
                            "hash_sha256_amostra"
                        )
                    )

                    tamanho_metadado = limpar(
                        teste_metadado.get(
                            "tamanho_total_estimado_bytes"
                        )
                    )

                    hash_dataset = limpar(
                        teste.get(
                            "hash_sha256_amostra"
                        )
                    )

                    tamanho_dataset = limpar(
                        teste.get(
                            "tamanho_total_estimado_bytes"
                        )
                    )

                    hash_igual = (
                        "1"
                        if (
                            hash_dataset
                            and hash_metadado
                            and hash_dataset
                            == hash_metadado
                        )
                        else "0"
                    )

                    tamanho_igual = (
                        "1"
                        if (
                            tamanho_dataset
                            and tamanho_metadado
                            and tamanho_dataset
                            == tamanho_metadado
                        )
                        else "0"
                    )

            indisponiveis.append({
                **row,
                "tipo_indisponibilidade": (
                    "defeito_publicacao_fonte"
                ),
                "motivo_indisponibilidade": (
                    "url_declarada_csv_entrega_pdf"
                ),
                "resultado_preflight": resultado,
                "detalhe_preflight": limpar(
                    teste.get("detalhe_preflight")
                ),
                "status_http_preflight": limpar(
                    teste.get("status_http")
                ),
                "content_type_preflight": limpar(
                    teste.get("content_type")
                ),
                "assinatura_preflight": assinatura,
                "tamanho_total_estimado_bytes": limpar(
                    teste.get(
                        "tamanho_total_estimado_bytes"
                    )
                ),
                "hash_sha256_amostra": limpar(
                    teste.get(
                        "hash_sha256_amostra"
                    )
                ),
                "id_metadado_correspondente": (
                    id_metadado
                ),
                "url_metadado_correspondente": (
                    url_metadado
                ),
                "hash_amostra_metadado": (
                    hash_metadado
                ),
                "tamanho_metadado_bytes": (
                    tamanho_metadado
                ),
                "fl_hash_amostra_igual_metadado": (
                    hash_igual
                ),
                "fl_tamanho_igual_metadado": (
                    tamanho_igual
                ),
            })

        else:
            inconsistencias.append(
                (
                    f"erro_nao_classificado:"
                    f"{id_recurso}:"
                    f"{resultado}:"
                    f"{teste.get('detalhe_preflight')}"
                )
            )

    campos_operacional = (
        list(catalogo[0].keys())
        + campos_preflight_operacional
    )

    campos_indisponiveis = (
        list(catalogo[0].keys())
        + campos_indisponibilidade
    )

    escrever_csv(
        ARQ_OPERACIONAL,
        operacionais,
        campos_operacional,
    )

    escrever_csv(
        ARQ_INDISPONIVEIS,
        indisponiveis,
        campos_indisponiveis,
    )

    por_ano_operacional = Counter(
        row.get("ano_anuario", "")
        for row in operacionais
    )

    por_tipo_operacional = Counter(
        row.get("tipo_recurso_final", "")
        for row in operacionais
    )

    por_extensao_operacional = Counter(
        row.get("extensao_fisica_final", "")
        for row in operacionais
    )

    por_ano_indisponivel = Counter(
        row.get("ano_anuario", "")
        for row in indisponiveis
    )

    tabelas_indisponiveis = sorted(
        row.get("codigo_recurso_curado", "")
        for row in indisponiveis
    )

    hashes_iguais = sum(
        1
        for row in indisponiveis
        if row[
            "fl_hash_amostra_igual_metadado"
        ] == "1"
    )

    tamanhos_iguais = sum(
        1
        for row in indisponiveis
        if row[
            "fl_tamanho_igual_metadado"
        ] == "1"
    )

    metadados_correspondentes = sum(
        1
        for row in indisponiveis
        if row[
            "id_metadado_correspondente"
        ]
    )

    anos_operacionais = {
        row.get("ano_anuario", "")
        for row in operacionais
    }

    anos_faltantes = sorted(
        ANOS_ESPERADOS - anos_operacionais,
        reverse=True,
    )

    total_reconciliado = (
        len(operacionais)
        + len(indisponiveis)
    )

    status = (
        "APROVADO"
        if (
            len(catalogo) == 2009
            and len(preflight) == 2009
            and len(operacionais) == 1994
            and len(indisponiveis) == 15
            and total_reconciliado == 2009
            and len(inconsistencias) == 0
            and len(anos_faltantes) == 0
            and por_tipo_operacional.get(
                "metadados",
                0,
            )
            == 1005
            and por_tipo_operacional.get(
                "dataset",
                0,
            )
            == 989
        )
        else "REVISAR"
    )

    tamanho_operacional = sum(
        int(
            row.get(
                "tamanho_total_estimado_bytes",
                "0",
            )
        )
        for row in operacionais
        if row.get(
            "tamanho_total_estimado_bytes",
            "",
        ).isdigit()
    )

    linhas = []
    linhas.append(
        "# QA do Catálogo Operacional — ANP"
    )
    linhas.append("")
    linhas.append(
        f"Data de execução UTC: {agora_utc()}"
    )
    linhas.append("")
    linhas.append(f"Status: **{status}**")
    linhas.append("")
    linhas.append("## Reconciliação")
    linhas.append("")
    linhas.append(
        f"- Recursos no catálogo físico: "
        f"{len(catalogo)}"
    )
    linhas.append(
        f"- Resultados no preflight: "
        f"{len(preflight)}"
    )
    linhas.append(
        f"- Recursos disponíveis para download: "
        f"{len(operacionais)}"
    )
    linhas.append(
        f"- Recursos indisponíveis na fonte: "
        f"{len(indisponiveis)}"
    )
    linhas.append(
        f"- Total reconciliado: "
        f"{total_reconciliado}"
    )
    linhas.append(
        f"- Inconsistências não classificadas: "
        f"{len(inconsistencias)}"
    )
    linhas.append("")
    linhas.append("## Catálogo operacional por tipo")
    linhas.append("")

    for tipo, qtd in sorted(
        por_tipo_operacional.items()
    ):
        linhas.append(f"- {tipo}: {qtd}")

    linhas.append("")
    linhas.append(
        "## Catálogo operacional por extensão física"
    )
    linhas.append("")

    for extensao, qtd in sorted(
        por_extensao_operacional.items()
    ):
        linhas.append(
            f"- {extensao}: {qtd}"
        )

    linhas.append("")
    linhas.append("## Catálogo operacional por ano")
    linhas.append("")

    for ano, qtd in sorted(
        por_ano_operacional.items(),
        reverse=True,
    ):
        linhas.append(f"- {ano}: {qtd}")

    linhas.append("")
    linhas.append("## Recursos indisponíveis")
    linhas.append("")
    linhas.append(
        f"- Indisponíveis por ano: "
        f"{dict(sorted(por_ano_indisponivel.items()))}"
    )
    linhas.append(
        f"- Metadados correspondentes encontrados: "
        f"{metadados_correspondentes}"
    )
    linhas.append(
        f"- Hashes iniciais iguais aos metadados: "
        f"{hashes_iguais}"
    )
    linhas.append(
        f"- Tamanhos iguais aos metadados: "
        f"{tamanhos_iguais}"
    )
    linhas.append("")
    linhas.append("### Tabelas afetadas")
    linhas.append("")

    for codigo in tabelas_indisponiveis:
        linhas.append(f"- {codigo}")

    linhas.append("")
    linhas.append("## Volume estimado")
    linhas.append("")
    linhas.append(
        f"- Tamanho estimado dos recursos disponíveis: "
        f"{tamanho_operacional} bytes"
    )
    linhas.append("")
    linhas.append("## Regra aplicada")
    linhas.append("")
    linhas.append(
        "Somente recursos aprovados no preflight completo "
        "foram incluídos no catálogo operacional."
    )
    linhas.append(
        "As URLs CSV da seção 4 de 2021 que entregam PDF "
        "foram mantidas no catálogo de indisponíveis, "
        "preservando sua linhagem e o defeito da fonte."
    )
    linhas.append(
        "Os PDFs correspondentes de metadados permanecem "
        "disponíveis normalmente no catálogo operacional."
    )
    linhas.append("")

    if inconsistencias:
        linhas.append("## Inconsistências")
        linhas.append("")

        for item in inconsistencias:
            linhas.append(f"- {item}")

        linhas.append("")

    ARQ_QA.write_text(
        "\n".join(linhas),
        encoding="utf-8",
    )

    print("[OK] Consolidacao concluida.")
    print(
        f"[OK] Recursos catalogo fisico: "
        f"{len(catalogo)}"
    )
    print(
        f"[OK] Recursos operacionais: "
        f"{len(operacionais)}"
    )
    print(
        f"[OK] Recursos indisponiveis: "
        f"{len(indisponiveis)}"
    )
    print(
        f"[OK] Inconsistencias: "
        f"{len(inconsistencias)}"
    )
    print(f"[OK] Status QA: {status}")
    print(f"[OK] Catalogo operacional: {ARQ_OPERACIONAL}")
    print(f"[OK] Indisponiveis: {ARQ_INDISPONIVEIS}")
    print(f"[OK] QA: {ARQ_QA}")


if __name__ == "__main__":
    main()
