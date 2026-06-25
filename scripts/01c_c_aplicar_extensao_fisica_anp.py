from __future__ import annotations

import csv
import os
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path


BASE = Path(os.environ["ANP_BASE_DIR"]).expanduser().resolve()

CATALOGO_DIR = (
    BASE
    / "30_datasets_tratados"
    / "anp_anuario_estatistico"
    / "catalogo"
)

ARQ_CATALOGO_FINAL = (
    CATALOGO_DIR
    / "anp_anuario_links_recursos_download_final.csv"
)

ARQ_PREFLIGHT_DOCX = (
    CATALOGO_DIR
    / "anp_anuario_preflight_docx_completo.csv"
)

ARQ_CATALOGO_FISICO = (
    CATALOGO_DIR
    / "anp_anuario_links_recursos_download_fisico.csv"
)

ARQ_INCONSISTENCIAS = (
    CATALOGO_DIR
    / "anp_anuario_inconsistencias_extensao_fisica.csv"
)

ARQ_QA = (
    CATALOGO_DIR
    / "anp_anuario_qa_catalogo_fisico.md"
)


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
    with caminho.open(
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


def substituir_extensao(
    nome_arquivo: str,
    nova_extensao: str,
) -> str:
    nome_arquivo = limpar(nome_arquivo)
    nova_extensao = limpar(nova_extensao)

    if not nome_arquivo:
        return ""

    if not nova_extensao:
        return nome_arquivo

    if not nova_extensao.startswith("."):
        nova_extensao = "." + nova_extensao

    caminho = Path(nome_arquivo)

    if caminho.suffix:
        return str(caminho.with_suffix(nova_extensao))

    return nome_arquivo + nova_extensao


def main() -> None:
    print(f"[INFO] BASE: {BASE}")
    print(f"[INFO] Catalogo final: {ARQ_CATALOGO_FINAL}")
    print(f"[INFO] Preflight DOCX: {ARQ_PREFLIGHT_DOCX}")

    if not ARQ_CATALOGO_FINAL.exists():
        print("[ERRO] Catalogo final nao encontrado.")
        return

    if not ARQ_PREFLIGHT_DOCX.exists():
        print("[ERRO] Preflight DOCX nao encontrado.")
        return

    catalogo = ler_csv(ARQ_CATALOGO_FINAL)
    preflight = ler_csv(ARQ_PREFLIGHT_DOCX)

    preflight_por_id: dict[str, dict[str, str]] = {}
    ids_preflight_duplicados: list[str] = []

    for row in preflight:
        id_recurso = limpar(row.get("id_recurso"))

        if not id_recurso:
            continue

        if id_recurso in preflight_por_id:
            ids_preflight_duplicados.append(id_recurso)

        preflight_por_id[id_recurso] = row

    ids_catalogo = {
        limpar(row.get("id_recurso"))
        for row in catalogo
        if limpar(row.get("id_recurso"))
    }

    inconsistencias: list[dict[str, str]] = []
    catalogo_fisico: list[dict[str, str]] = []

    qtd_docx_catalogo = 0
    qtd_docx_corrigidos = 0

    for row in catalogo:
        id_recurso = limpar(row.get("id_recurso"))
        extensao_origem = limpar(
            row.get("extensao_url")
        ).lower()

        nome_logico = limpar(
            row.get("nome_arquivo_padronizado_final")
        )

        extensao_fisica = extensao_origem
        nome_fisico = nome_logico
        fl_corrigida = "0"
        motivo = "extensao_origem_mantida"

        content_type = ""
        assinatura = ""
        resultado_preflight = ""
        data_preflight = ""

        if extensao_origem == ".docx":
            qtd_docx_catalogo += 1

            teste = preflight_por_id.get(id_recurso)

            if teste is None:
                inconsistencias.append({
                    "tipo_inconsistencia": (
                        "docx_sem_resultado_preflight"
                    ),
                    "id_recurso": id_recurso,
                    "ano_anuario": limpar(
                        row.get("ano_anuario")
                    ),
                    "extensao_origem": extensao_origem,
                    "extensao_fisica_sugerida": "",
                    "resultado_preflight": "",
                    "url_recurso": limpar(
                        row.get("url_recurso")
                    ),
                    "detalhe": (
                        "Recurso DOCX do catalogo final "
                        "nao encontrado no preflight."
                    ),
                })

                motivo = "docx_sem_preflight"

            else:
                extensao_sugerida = limpar(
                    teste.get(
                        "extensao_fisica_sugerida"
                    )
                ).lower()

                resultado_preflight = limpar(
                    teste.get("resultado_preflight")
                )

                content_type = limpar(
                    teste.get("content_type")
                )

                assinatura = limpar(
                    teste.get("assinatura_detectada")
                )

                data_preflight = limpar(
                    teste.get("data_teste_utc")
                )

                if (
                    resultado_preflight
                    == "corrigir_extensao"
                    and extensao_sugerida == ".pdf"
                    and assinatura == "pdf"
                ):
                    extensao_fisica = ".pdf"

                    nome_fisico = substituir_extensao(
                        nome_logico,
                        ".pdf",
                    )

                    fl_corrigida = "1"
                    motivo = (
                        "url_docx_entrega_pdf_confirmado"
                    )

                    qtd_docx_corrigidos += 1

                elif resultado_preflight == "ok_docx":
                    extensao_fisica = ".docx"
                    nome_fisico = nome_logico
                    motivo = "docx_fisico_confirmado"

                else:
                    motivo = (
                        "resultado_preflight_nao_aplicavel"
                    )

                    inconsistencias.append({
                        "tipo_inconsistencia": (
                            "resultado_docx_nao_aplicavel"
                        ),
                        "id_recurso": id_recurso,
                        "ano_anuario": limpar(
                            row.get("ano_anuario")
                        ),
                        "extensao_origem": extensao_origem,
                        "extensao_fisica_sugerida": (
                            extensao_sugerida
                        ),
                        "resultado_preflight": (
                            resultado_preflight
                        ),
                        "url_recurso": limpar(
                            row.get("url_recurso")
                        ),
                        "detalhe": (
                            f"assinatura={assinatura}; "
                            f"content_type={content_type}"
                        ),
                    })

        catalogo_fisico.append({
            **row,
            "extensao_origem_url": extensao_origem,
            "extensao_fisica_final": extensao_fisica,
            "fl_extensao_fisica_corrigida": fl_corrigida,
            "motivo_extensao_fisica": motivo,
            "content_type_preflight_extensao": content_type,
            "assinatura_preflight_extensao": assinatura,
            "resultado_preflight_extensao": (
                resultado_preflight
            ),
            "data_preflight_extensao_utc": (
                data_preflight
            ),
            "nome_arquivo_padronizado_fisico": (
                nome_fisico
            ),
        })

    # Verifica resultados de preflight que não existem
    # no catálogo final.
    for id_recurso, teste in preflight_por_id.items():
        if id_recurso not in ids_catalogo:
            inconsistencias.append({
                "tipo_inconsistencia": (
                    "preflight_sem_recurso_no_catalogo"
                ),
                "id_recurso": id_recurso,
                "ano_anuario": limpar(
                    teste.get("ano_anuario")
                ),
                "extensao_origem": limpar(
                    teste.get("extensao_url")
                ),
                "extensao_fisica_sugerida": limpar(
                    teste.get(
                        "extensao_fisica_sugerida"
                    )
                ),
                "resultado_preflight": limpar(
                    teste.get("resultado_preflight")
                ),
                "url_recurso": limpar(
                    teste.get("url_original")
                ),
                "detalhe": (
                    "Resultado do preflight sem "
                    "correspondencia no catalogo final."
                ),
            })

    for id_recurso in sorted(
        set(ids_preflight_duplicados)
    ):
        inconsistencias.append({
            "tipo_inconsistencia": (
                "id_duplicado_no_preflight"
            ),
            "id_recurso": id_recurso,
            "ano_anuario": "",
            "extensao_origem": "",
            "extensao_fisica_sugerida": "",
            "resultado_preflight": "",
            "url_recurso": "",
            "detalhe": (
                "Mesmo id_recurso apareceu mais de "
                "uma vez no preflight DOCX."
            ),
        })

    campos_extras = [
        "extensao_origem_url",
        "extensao_fisica_final",
        "fl_extensao_fisica_corrigida",
        "motivo_extensao_fisica",
        "content_type_preflight_extensao",
        "assinatura_preflight_extensao",
        "resultado_preflight_extensao",
        "data_preflight_extensao_utc",
        "nome_arquivo_padronizado_fisico",
    ]

    campos_catalogo = (
        list(catalogo[0].keys()) + campos_extras
    )

    campos_inconsistencias = [
        "tipo_inconsistencia",
        "id_recurso",
        "ano_anuario",
        "extensao_origem",
        "extensao_fisica_sugerida",
        "resultado_preflight",
        "url_recurso",
        "detalhe",
    ]

    escrever_csv(
        ARQ_CATALOGO_FISICO,
        catalogo_fisico,
        campos_catalogo,
    )

    escrever_csv(
        ARQ_INCONSISTENCIAS,
        inconsistencias,
        campos_inconsistencias,
    )

    por_extensao_origem = Counter(
        row["extensao_origem_url"]
        for row in catalogo_fisico
    )

    por_extensao_fisica = Counter(
        row["extensao_fisica_final"]
        for row in catalogo_fisico
    )

    por_ano_corrigido = Counter(
        row.get("ano_anuario", "")
        for row in catalogo_fisico
        if row[
            "fl_extensao_fisica_corrigida"
        ] == "1"
    )

    nomes_vazios = sum(
        1
        for row in catalogo_fisico
        if not row[
            "nome_arquivo_padronizado_fisico"
        ]
    )

    extensoes_fisicas_vazias = sum(
        1
        for row in catalogo_fisico
        if not row["extensao_fisica_final"]
    )

    nomes_docx_restantes = sum(
        1
        for row in catalogo_fisico
        if row[
            "nome_arquivo_padronizado_fisico"
        ].lower().endswith(".docx")
    )

    status = (
        "APROVADO"
        if (
            len(catalogo_fisico) == len(catalogo)
            and qtd_docx_catalogo == 258
            and qtd_docx_corrigidos == 258
            and len(inconsistencias) == 0
            and nomes_vazios == 0
            and extensoes_fisicas_vazias == 0
            and nomes_docx_restantes == 0
        )
        else "REVISAR"
    )

    linhas = []
    linhas.append(
        "# QA do Catálogo com Extensão Física — ANP"
    )
    linhas.append("")
    linhas.append(
        f"Data da execução UTC: {agora_utc()}"
    )
    linhas.append("")
    linhas.append(f"Status: **{status}**")
    linhas.append("")
    linhas.append("## Totais")
    linhas.append("")
    linhas.append(
        f"- Registros no catálogo lógico: "
        f"{len(catalogo)}"
    )
    linhas.append(
        f"- Registros no catálogo físico: "
        f"{len(catalogo_fisico)}"
    )
    linhas.append(
        f"- Recursos DOCX no catálogo lógico: "
        f"{qtd_docx_catalogo}"
    )
    linhas.append(
        f"- Recursos corrigidos de DOCX para PDF: "
        f"{qtd_docx_corrigidos}"
    )
    linhas.append(
        f"- Inconsistências: {len(inconsistencias)}"
    )
    linhas.append(
        f"- Nomes físicos vazios: {nomes_vazios}"
    )
    linhas.append(
        f"- Extensões físicas vazias: "
        f"{extensoes_fisicas_vazias}"
    )
    linhas.append(
        f"- Nomes físicos ainda terminando em DOCX: "
        f"{nomes_docx_restantes}"
    )
    linhas.append("")
    linhas.append("## Extensões declaradas na origem")
    linhas.append("")

    for extensao, qtd in sorted(
        por_extensao_origem.items()
    ):
        linhas.append(
            f"- {extensao or 'sem_extensao'}: {qtd}"
        )

    linhas.append("")
    linhas.append("## Extensões físicas finais")
    linhas.append("")

    for extensao, qtd in sorted(
        por_extensao_fisica.items()
    ):
        linhas.append(
            f"- {extensao or 'sem_extensao'}: {qtd}"
        )

    linhas.append("")
    linhas.append("## Correções por ano")
    linhas.append("")

    for ano, qtd in sorted(
        por_ano_corrigido.items(),
        reverse=True,
    ):
        linhas.append(f"- {ano}: {qtd}")

    linhas.append("")
    linhas.append("## Regra de linhagem")
    linhas.append("")
    linhas.append(
        "A URL original, o nome publicado e a extensão "
        "declarada pela ANP permanecem preservados."
    )
    linhas.append(
        "O campo de extensão física e o nome físico "
        "serão utilizados pelo downloader."
    )
    linhas.append("")

    ARQ_QA.write_text(
        "\n".join(linhas),
        encoding="utf-8",
    )

    print("[OK] Aplicacao da extensao fisica concluida.")
    print(
        f"[OK] Registros catalogo fisico: "
        f"{len(catalogo_fisico)}"
    )
    print(
        f"[OK] DOCX encontrados: "
        f"{qtd_docx_catalogo}"
    )
    print(
        f"[OK] DOCX corrigidos para PDF: "
        f"{qtd_docx_corrigidos}"
    )
    print(
        f"[OK] Inconsistencias: "
        f"{len(inconsistencias)}"
    )
    print(f"[OK] Status QA: {status}")
    print(f"[OK] Catalogo fisico: {ARQ_CATALOGO_FISICO}")
    print(f"[OK] Inconsistencias: {ARQ_INCONSISTENCIAS}")
    print(f"[OK] QA: {ARQ_QA}")


if __name__ == "__main__":
    main()
