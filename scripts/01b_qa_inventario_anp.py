from __future__ import annotations

import csv
import os
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path


BASE = Path(os.environ["ANP_BASE_DIR"]).expanduser().resolve()

CATALOGO_DIR = BASE / "30_datasets_tratados" / "anp_anuario_estatistico" / "catalogo"

ARQ_PAGINAS = CATALOGO_DIR / "anp_anuario_paginas_anos.csv"
ARQ_RECURSOS = CATALOGO_DIR / "anp_anuario_links_recursos.csv"

ARQ_QA_MD = CATALOGO_DIR / "anp_anuario_qa_inventario.md"
ARQ_QA_PROBLEMAS = CATALOGO_DIR / "anp_anuario_qa_problemas.csv"
ARQ_QA_RESUMO_CSV = CATALOGO_DIR / "anp_anuario_qa_resumo_tabelas.csv"
ARQ_QA_DUPLICADOS = CATALOGO_DIR / "anp_anuario_qa_urls_repetidas.csv"

ANOS_ESPERADOS = {"2025", "2024", "2023", "2022", "2021", "2020", "2019", "2018"}
SECOES_ESPERADAS = {"1", "2", "3", "4", "5"}


def ler_csv(caminho: Path) -> list[dict[str, str]]:
    with caminho.open("r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f, delimiter=";"))


def escrever_csv(caminho: Path, registros: list[dict[str, str]], campos: list[str] | None = None) -> None:
    if campos is None:
        campos = list(registros[0].keys()) if registros else ["mensagem"]

    with caminho.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=campos, delimiter=";")
        writer.writeheader()
        writer.writerows(registros)


def vazio(valor: str | None) -> bool:
    return valor is None or str(valor).strip() == ""


def main() -> None:
    print(f"[INFO] BASE usada pelo Python: {BASE}")
    print(f"[INFO] Catalogo: {CATALOGO_DIR}")

    problemas: list[dict[str, str]] = []

    if not ARQ_PAGINAS.exists():
        print(f"[ERRO] Arquivo de paginas nao encontrado: {ARQ_PAGINAS}")
        return

    if not ARQ_RECURSOS.exists():
        print(f"[ERRO] Arquivo de recursos nao encontrado: {ARQ_RECURSOS}")
        return

    paginas = ler_csv(ARQ_PAGINAS)
    recursos = ler_csv(ARQ_RECURSOS)

    anos_paginas = {p.get("ano_anuario", "").strip() for p in paginas if p.get("ano_anuario")}
    anos_recursos = {r.get("ano_anuario", "").strip() for r in recursos if r.get("ano_anuario")}

    faltando_paginas = sorted(ANOS_ESPERADOS - anos_paginas, reverse=True)
    faltando_recursos = sorted(ANOS_ESPERADOS - anos_recursos, reverse=True)

    por_ano = Counter(r.get("ano_anuario", "").strip() or "sem_ano" for r in recursos)
    por_tipo = Counter(r.get("tipo_recurso_inferido", "").strip() or "sem_tipo" for r in recursos)
    por_bloco = Counter(r.get("tipo_bloco_pagina", "").strip() or "sem_bloco" for r in recursos)
    por_extensao = Counter(r.get("extensao_url", "").strip() or "sem_extensao" for r in recursos)

    por_ano_tipo = Counter(
        (
            r.get("ano_anuario", "").strip() or "sem_ano",
            r.get("tipo_recurso_inferido", "").strip() or "sem_tipo",
        )
        for r in recursos
    )

    por_ano_secao = Counter(
        (
            r.get("ano_anuario", "").strip() or "sem_ano",
            r.get("secao_numero", "").strip() or "sem_secao",
            r.get("secao_nome", "").strip() or "sem_secao",
        )
        for r in recursos
    )

    por_secao_nome = Counter(
        (
            r.get("secao_numero", "").strip() or "sem_secao",
            r.get("secao_nome", "").strip() or "sem_secao",
        )
        for r in recursos
    )

    por_codigo_tipo = Counter(
        (
            r.get("ano_anuario", "").strip() or "sem_ano",
            r.get("codigo_tabela_ou_quadro", "").strip() or "sem_codigo",
            r.get("tipo_recurso_inferido", "").strip() or "sem_tipo",
        )
        for r in recursos
    )

    campos_importantes = [
        "ano_anuario",
        "secao_numero",
        "secao_nome",
        "tipo_bloco_pagina",
        "tipo_recurso_inferido",
        "codigo_tabela_ou_quadro",
        "rotulo_link",
        "url_recurso",
        "extensao_url",
    ]

    for ano in sorted(ANOS_ESPERADOS, reverse=True):
        if ano not in anos_paginas:
            problemas.append({
                "nivel": "ano",
                "ano_anuario": ano,
                "tipo_problema": "pagina_anual_esperada_nao_catalogada",
                "detalhe": "Ano esperado nao apareceu no catalogo de paginas.",
            })

        if ano not in anos_recursos:
            problemas.append({
                "nivel": "ano",
                "ano_anuario": ano,
                "tipo_problema": "ano_sem_recursos",
                "detalhe": "Ano esperado nao apareceu no catalogo de recursos.",
            })

    for i, r in enumerate(recursos, start=2):
        for campo in campos_importantes:
            if vazio(r.get(campo)):
                problemas.append({
                    "nivel": "recurso",
                    "ano_anuario": r.get("ano_anuario", ""),
                    "tipo_problema": f"campo_vazio_{campo}",
                    "detalhe": f"Linha {i} com campo vazio: {campo}",
                })

    urls = [r.get("url_recurso", "").strip() for r in recursos if r.get("url_recurso")]
    contagem_urls = Counter(urls)

    duplicados = []
    for url, qtd in contagem_urls.items():
        if qtd > 1:
            duplicados.append({
                "url_recurso": url,
                "qtd_ocorrencias": str(qtd),
            })
            problemas.append({
                "nivel": "url",
                "ano_anuario": "",
                "tipo_problema": "url_repetida",
                "detalhe": f"{qtd} ocorrencias | {url}",
            })

    resumo_tabelas = []
    for (ano, codigo, tipo), qtd in sorted(por_codigo_tipo.items()):
        resumo_tabelas.append({
            "ano_anuario": ano,
            "codigo_tabela_ou_quadro": codigo,
            "tipo_recurso_inferido": tipo,
            "qtd": str(qtd),
        })

    escrever_csv(
        ARQ_QA_PROBLEMAS,
        problemas,
        ["nivel", "ano_anuario", "tipo_problema", "detalhe"],
    )

    escrever_csv(
        ARQ_QA_DUPLICADOS,
        duplicados,
        ["url_recurso", "qtd_ocorrencias"],
    )

    escrever_csv(
        ARQ_QA_RESUMO_CSV,
        resumo_tabelas,
        ["ano_anuario", "codigo_tabela_ou_quadro", "tipo_recurso_inferido", "qtd"],
    )

    agora = datetime.now(timezone.utc).replace(microsecond=0).isoformat()

    linhas = []
    linhas.append("# QA do Inventário — ANP Anuário Estatístico")
    linhas.append("")
    linhas.append(f"Data de validação UTC: {agora}")
    linhas.append("")
    linhas.append("## Totais")
    linhas.append("")
    linhas.append(f"- Páginas anuais catalogadas: {len(paginas)}")
    linhas.append(f"- Recursos catalogados: {len(recursos)}")
    linhas.append(f"- Problemas/alertas registrados: {len(problemas)}")
    linhas.append(f"- URLs repetidas: {len(duplicados)}")
    linhas.append("")
    linhas.append("## Anos")
    linhas.append("")
    linhas.append(f"- Esperados: {', '.join(sorted(ANOS_ESPERADOS, reverse=True))}")
    linhas.append(f"- Encontrados nas páginas: {', '.join(sorted(anos_paginas, reverse=True)) or 'nenhum'}")
    linhas.append(f"- Encontrados nos recursos: {', '.join(sorted(anos_recursos, reverse=True)) or 'nenhum'}")
    linhas.append(f"- Faltando em páginas: {', '.join(faltando_paginas) or 'nenhum'}")
    linhas.append(f"- Faltando em recursos: {', '.join(faltando_recursos) or 'nenhum'}")
    linhas.append("")
    linhas.append("## Recursos por ano")
    linhas.append("")
    for ano, qtd in sorted(por_ano.items(), reverse=True):
        linhas.append(f"- {ano}: {qtd}")

    linhas.append("")
    linhas.append("## Recursos por tipo inferido")
    linhas.append("")
    for tipo, qtd in sorted(por_tipo.items()):
        linhas.append(f"- {tipo}: {qtd}")

    linhas.append("")
    linhas.append("## Recursos por bloco da página")
    linhas.append("")
    for bloco, qtd in sorted(por_bloco.items()):
        linhas.append(f"- {bloco}: {qtd}")

    linhas.append("")
    linhas.append("## Recursos por extensão")
    linhas.append("")
    for ext, qtd in sorted(por_extensao.items()):
        linhas.append(f"- {ext}: {qtd}")

    linhas.append("")
    linhas.append("## Recursos por ano e tipo")
    linhas.append("")
    for (ano, tipo), qtd in sorted(por_ano_tipo.items(), reverse=True):
        linhas.append(f"- {ano} | {tipo}: {qtd}")

    linhas.append("")
    linhas.append("## Variações de nomes de seção")
    linhas.append("")
    for (secao_numero, secao_nome), qtd in sorted(por_secao_nome.items()):
        linhas.append(f"- {secao_numero} | {secao_nome}: {qtd}")

    linhas.append("")
    linhas.append("## Recursos por ano, seção e nome")
    linhas.append("")
    for (ano, secao_numero, secao_nome), qtd in sorted(por_ano_secao.items(), reverse=True):
        linhas.append(f"- {ano} | {secao_numero} | {secao_nome}: {qtd}")

    linhas.append("")
    linhas.append("## Interpretação")
    linhas.append("")
    linhas.append("Este QA não corrige o inventário. Ele apenas mede a qualidade do catálogo gerado.")
    linhas.append("Os alertas servem para decidir se o parser deve ser ajustado antes da etapa de download.")
    linhas.append("")

    ARQ_QA_MD.write_text("\n".join(linhas), encoding="utf-8")

    print("[OK] QA concluido.")
    print(f"[OK] Paginas anuais: {len(paginas)}")
    print(f"[OK] Recursos catalogados: {len(recursos)}")
    print(f"[OK] Problemas/alertas: {len(problemas)}")
    print(f"[OK] URLs repetidas: {len(duplicados)}")
    print(f"[OK] Relatorio QA: {ARQ_QA_MD}")
    print(f"[OK] Problemas CSV: {ARQ_QA_PROBLEMAS}")
    print(f"[OK] Resumo tabelas CSV: {ARQ_QA_RESUMO_CSV}")
    print(f"[OK] URLs repetidas CSV: {ARQ_QA_DUPLICADOS}")


if __name__ == "__main__":
    main()
