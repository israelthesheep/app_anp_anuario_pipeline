from __future__ import annotations

import csv
import os
import re
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path


BASE = Path(os.environ["ANP_BASE_DIR"]).expanduser().resolve()

CATALOGO_DIR = BASE / "30_datasets_tratados" / "anp_anuario_estatistico" / "catalogo"

ARQ_NORMALIZADO = CATALOGO_DIR / "anp_anuario_links_recursos_normalizado.csv"
ARQ_CURADO = CATALOGO_DIR / "anp_anuario_links_recursos_download_curado.csv"
ARQ_EXCLUIDOS = CATALOGO_DIR / "anp_anuario_links_recursos_excluidos_curadoria.csv"

ARQ_RESUMO = CATALOGO_DIR / "anp_anuario_diagnostico_curadoria.md"
ARQ_2021 = CATALOGO_DIR / "anp_anuario_diagnostico_2021.csv"
ARQ_DUP_CONFLITOS = CATALOGO_DIR / "anp_anuario_diagnostico_duplicados_conflitos.csv"
ARQ_CANDIDATOS_REINCLUSAO = CATALOGO_DIR / "anp_anuario_diagnostico_candidatos_reinclusao.csv"


def ler_csv(caminho: Path) -> list[dict[str, str]]:
    with caminho.open("r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f, delimiter=";"))


def escrever_csv(caminho: Path, registros: list[dict[str, str]], campos: list[str]) -> None:
    with caminho.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=campos, delimiter=";")
        writer.writeheader()
        writer.writerows(registros)


def limpar(valor: str | None) -> str:
    return "" if valor is None else str(valor).strip()


def codigo_url(nome_arquivo: str, url: str) -> str:
    texto = f"{nome_arquivo} {url}".lower()

    achado = re.search(r"(tabela|quadro)\s*[-_]?(\d+)[-_.](\d+)", texto)
    if achado:
        return f"{achado.group(1).capitalize()} {achado.group(2)}.{achado.group(3)}"

    achado = re.search(r"(tabela|quadro)\s*[-_]?(\d+)", texto)
    if achado:
        return f"{achado.group(1).capitalize()} {achado.group(2)}"

    return ""


def normaliza_codigo(codigo: str) -> str:
    return re.sub(r"\s+", " ", limpar(codigo)).lower()


def bate_codigo(row: dict[str, str]) -> str:
    codigo_final = normaliza_codigo(row.get("codigo_tabela_ou_quadro_final", ""))
    codigo_extraido = normaliza_codigo(row.get("codigo_extraido_nome_arquivo", ""))

    if not codigo_extraido:
        extra = codigo_url(row.get("nome_arquivo_url", ""), row.get("url_recurso", ""))
        codigo_extraido = normaliza_codigo(extra)

    if not codigo_final or not codigo_extraido:
        return "sem_codigo_suficiente"

    return "bate" if codigo_final == codigo_extraido else "diverge"


def main() -> None:
    print(f"[INFO] BASE usada pelo Python: {BASE}")

    if not ARQ_NORMALIZADO.exists():
        print("[ERRO] Catalogo normalizado nao encontrado.")
        return

    if not ARQ_CURADO.exists():
        print("[ERRO] Catalogo curado nao encontrado.")
        return

    if not ARQ_EXCLUIDOS.exists():
        print("[ERRO] Catalogo de excluidos nao encontrado.")
        return

    normalizados = ler_csv(ARQ_NORMALIZADO)
    curados = ler_csv(ARQ_CURADO)
    excluidos = ler_csv(ARQ_EXCLUIDOS)

    anos_normalizados = Counter(r.get("ano_anuario", "") for r in normalizados)
    anos_curados = Counter(r.get("ano_anuario", "") for r in curados)
    anos_excluidos = Counter(r.get("ano_anuario", "") for r in excluidos)

    motivos_exclusao = Counter(r.get("motivo_curadoria", "") for r in excluidos)
    motivos_exclusao_ano = Counter((r.get("ano_anuario", ""), r.get("motivo_curadoria", "")) for r in excluidos)

    linhas_2021 = []
    for r in normalizados:
        if r.get("ano_anuario") == "2021":
            linhas_2021.append({
                "origem": "normalizado",
                "id_recurso": r.get("id_recurso", ""),
                "ano_anuario": r.get("ano_anuario", ""),
                "tipo_recurso_final": r.get("tipo_recurso_final", ""),
                "extensao_url": r.get("extensao_url", ""),
                "secao_numero_norm": r.get("secao_numero_norm", ""),
                "codigo_tabela_ou_quadro_final": r.get("codigo_tabela_ou_quadro_final", ""),
                "codigo_extraido_nome_arquivo": r.get("codigo_extraido_nome_arquivo", ""),
                "bate_codigo_url": bate_codigo(r),
                "url_recurso": r.get("url_recurso", ""),
                "motivo_curadoria": "",
            })

    ids_curados = {r.get("id_recurso", "") for r in curados}

    for r in excluidos:
        if r.get("ano_anuario") == "2021":
            linhas_2021.append({
                "origem": "excluido",
                "id_recurso": r.get("id_recurso", ""),
                "ano_anuario": r.get("ano_anuario", ""),
                "tipo_recurso_final": r.get("tipo_recurso_final", ""),
                "extensao_url": r.get("extensao_url", ""),
                "secao_numero_norm": r.get("secao_numero_norm", ""),
                "codigo_tabela_ou_quadro_final": r.get("codigo_tabela_ou_quadro_final", ""),
                "codigo_extraido_nome_arquivo": r.get("codigo_extraido_nome_arquivo", ""),
                "bate_codigo_url": bate_codigo(r),
                "url_recurso": r.get("url_recurso", ""),
                "motivo_curadoria": r.get("motivo_curadoria", ""),
            })

    por_chave_url: dict[tuple[str, str], list[dict[str, str]]] = defaultdict(list)
    for r in normalizados:
        chave = (r.get("ano_anuario", ""), r.get("url_recurso", ""))
        por_chave_url[chave].append(r)

    conflitos = []
    candidatos_reinclusao = []

    for (ano, url), grupo in por_chave_url.items():
        if len(grupo) <= 1:
            continue

        codigos = sorted({g.get("codigo_tabela_ou_quadro_final", "") for g in grupo})
        codigos_extraidos = sorted({g.get("codigo_extraido_nome_arquivo", "") for g in grupo})
        status_bate = [bate_codigo(g) for g in grupo]

        tem_divergencia = len(set(codigos)) > 1 or "diverge" in status_bate

        if tem_divergencia:
            for g in grupo:
                conflitos.append({
                    "ano_anuario": ano,
                    "url_recurso": url,
                    "id_recurso": g.get("id_recurso", ""),
                    "tipo_recurso_final": g.get("tipo_recurso_final", ""),
                    "secao_numero_norm": g.get("secao_numero_norm", ""),
                    "codigo_tabela_ou_quadro_final": g.get("codigo_tabela_ou_quadro_final", ""),
                    "codigo_extraido_nome_arquivo": g.get("codigo_extraido_nome_arquivo", ""),
                    "bate_codigo_url": bate_codigo(g),
                    "rotulo_link": g.get("rotulo_link", ""),
                    "titulo_recurso_contexto": g.get("titulo_recurso_contexto", ""),
                    "foi_curado_r3": "1" if g.get("id_recurso", "") in ids_curados else "0",
                })

        # Candidato ideal: código final bate com código extraído do nome/URL.
        candidatos_bons = [g for g in grupo if bate_codigo(g) == "bate"]
        if candidatos_bons:
            escolhido = candidatos_bons[0]
            if escolhido.get("id_recurso", "") not in ids_curados:
                candidatos_reinclusao.append({
                    "motivo": "duplicado_mas_codigo_bate_melhor_que_curado_r3",
                    "ano_anuario": ano,
                    "id_recurso": escolhido.get("id_recurso", ""),
                    "url_recurso": url,
                    "tipo_recurso_final": escolhido.get("tipo_recurso_final", ""),
                    "codigo_tabela_ou_quadro_final": escolhido.get("codigo_tabela_ou_quadro_final", ""),
                    "codigo_extraido_nome_arquivo": escolhido.get("codigo_extraido_nome_arquivo", ""),
                    "rotulo_link": escolhido.get("rotulo_link", ""),
                    "titulo_recurso_contexto": escolhido.get("titulo_recurso_contexto", ""),
                })

    # Candidatos de 2021 excluídos por regra de pasta, mas com cara de recurso de anuário.
    for r in excluidos:
        url = r.get("url_recurso", "").lower()
        if r.get("ano_anuario") == "2021" and r.get("motivo_curadoria") == "fora_da_pasta_oficial_dados_abertos_arquivos":
            if "anuario" in url and r.get("tipo_recurso_final") in {"dataset", "metadados"}:
                candidatos_reinclusao.append({
                    "motivo": "2021_fora_da_pasta_mas_url_contem_anuario",
                    "ano_anuario": r.get("ano_anuario", ""),
                    "id_recurso": r.get("id_recurso", ""),
                    "url_recurso": r.get("url_recurso", ""),
                    "tipo_recurso_final": r.get("tipo_recurso_final", ""),
                    "codigo_tabela_ou_quadro_final": r.get("codigo_tabela_ou_quadro_final", ""),
                    "codigo_extraido_nome_arquivo": r.get("codigo_extraido_nome_arquivo", ""),
                    "rotulo_link": r.get("rotulo_link", ""),
                    "titulo_recurso_contexto": r.get("titulo_recurso_contexto", ""),
                })

    campos_2021 = [
        "origem",
        "id_recurso",
        "ano_anuario",
        "tipo_recurso_final",
        "extensao_url",
        "secao_numero_norm",
        "codigo_tabela_ou_quadro_final",
        "codigo_extraido_nome_arquivo",
        "bate_codigo_url",
        "url_recurso",
        "motivo_curadoria",
    ]

    campos_conflitos = [
        "ano_anuario",
        "url_recurso",
        "id_recurso",
        "tipo_recurso_final",
        "secao_numero_norm",
        "codigo_tabela_ou_quadro_final",
        "codigo_extraido_nome_arquivo",
        "bate_codigo_url",
        "rotulo_link",
        "titulo_recurso_contexto",
        "foi_curado_r3",
    ]

    campos_reinclusao = [
        "motivo",
        "ano_anuario",
        "id_recurso",
        "url_recurso",
        "tipo_recurso_final",
        "codigo_tabela_ou_quadro_final",
        "codigo_extraido_nome_arquivo",
        "rotulo_link",
        "titulo_recurso_contexto",
    ]

    escrever_csv(ARQ_2021, linhas_2021, campos_2021)
    escrever_csv(ARQ_DUP_CONFLITOS, conflitos, campos_conflitos)
    escrever_csv(ARQ_CANDIDATOS_REINCLUSAO, candidatos_reinclusao, campos_reinclusao)

    agora = datetime.now(timezone.utc).replace(microsecond=0).isoformat()

    linhas = []
    linhas.append("# Diagnóstico da Curadoria — ANP Anuário Estatístico")
    linhas.append("")
    linhas.append(f"Data de diagnóstico UTC: {agora}")
    linhas.append("")
    linhas.append("## Totais")
    linhas.append("")
    linhas.append(f"- Registros normalizados: {len(normalizados)}")
    linhas.append(f"- Registros curados R3: {len(curados)}")
    linhas.append(f"- Registros excluídos R3: {len(excluidos)}")
    linhas.append(f"- Conflitos de duplicidade/código: {len(conflitos)}")
    linhas.append(f"- Candidatos à reinclusão ou troca: {len(candidatos_reinclusao)}")
    linhas.append("")
    linhas.append("## Normalizados por ano")
    linhas.append("")
    for ano, qtd in sorted(anos_normalizados.items(), reverse=True):
        linhas.append(f"- {ano}: {qtd}")

    linhas.append("")
    linhas.append("## Curados por ano")
    linhas.append("")
    for ano, qtd in sorted(anos_curados.items(), reverse=True):
        linhas.append(f"- {ano}: {qtd}")

    linhas.append("")
    linhas.append("## Excluídos por ano")
    linhas.append("")
    for ano, qtd in sorted(anos_excluidos.items(), reverse=True):
        linhas.append(f"- {ano}: {qtd}")

    linhas.append("")
    linhas.append("## Motivos de exclusão")
    linhas.append("")
    for motivo, qtd in sorted(motivos_exclusao.items()):
        linhas.append(f"- {motivo}: {qtd}")

    linhas.append("")
    linhas.append("## Motivos de exclusão por ano")
    linhas.append("")
    for (ano, motivo), qtd in sorted(motivos_exclusao_ano.items(), reverse=True):
        linhas.append(f"- {ano} | {motivo}: {qtd}")

    linhas.append("")
    linhas.append("## Interpretação")
    linhas.append("")
    linhas.append("Este diagnóstico não altera o catálogo curado. Ele identifica se a curadoria R3 excluiu anos inteiros por regra de URL e se a deduplicação manteve registros com código divergente do nome do arquivo.")
    linhas.append("")

    ARQ_RESUMO.write_text("\n".join(linhas), encoding="utf-8")

    print("[OK] Diagnostico concluido.")
    print(f"[OK] Registros normalizados: {len(normalizados)}")
    print(f"[OK] Registros curados R3: {len(curados)}")
    print(f"[OK] Registros excluidos R3: {len(excluidos)}")
    print(f"[OK] Conflitos: {len(conflitos)}")
    print(f"[OK] Candidatos reinclusao/troca: {len(candidatos_reinclusao)}")
    print(f"[OK] Resumo: {ARQ_RESUMO}")
    print(f"[OK] Diagnostico 2021: {ARQ_2021}")
    print(f"[OK] Conflitos duplicados: {ARQ_DUP_CONFLITOS}")
    print(f"[OK] Candidatos reinclusao: {ARQ_CANDIDATOS_REINCLUSAO}")


if __name__ == "__main__":
    main()
