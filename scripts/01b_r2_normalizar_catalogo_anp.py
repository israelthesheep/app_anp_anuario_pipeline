from __future__ import annotations

import csv
import os
import re
import unicodedata
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path


BASE = Path(os.environ["ANP_BASE_DIR"]).expanduser().resolve()

CATALOGO_DIR = BASE / "30_datasets_tratados" / "anp_anuario_estatistico" / "catalogo"

ARQ_ENTRADA = CATALOGO_DIR / "anp_anuario_links_recursos.csv"

ARQ_NORMALIZADO = CATALOGO_DIR / "anp_anuario_links_recursos_normalizado.csv"
ARQ_DOWNLOAD = CATALOGO_DIR / "anp_anuario_links_recursos_para_download.csv"
ARQ_REVISAO = CATALOGO_DIR / "anp_anuario_revisao_manual_catalogo.csv"
ARQ_RESUMO = CATALOGO_DIR / "anp_anuario_resumo_normalizacao.md"

DATASET_EXT = {".csv", ".xlsx", ".xls", ".ods", ".zip", ".json", ".txt", ".xml"}
METADADOS_EXT = {".docx", ".doc", ".pdf"}

SECOES_CANONICAS = {
    "1": "Panorama Internacional",
    "2": "Indústria Nacional do Petróleo e do Gás Natural",
    "3": "Comercialização",
    "4": "Biocombustíveis",
    "5": "Rodadas de Licitações",
}


def agora_utc_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def ler_csv(caminho: Path) -> list[dict[str, str]]:
    with caminho.open("r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f, delimiter=";"))


def escrever_csv(caminho: Path, registros: list[dict[str, str]], campos: list[str]) -> None:
    with caminho.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=campos, delimiter=";")
        writer.writeheader()
        writer.writerows(registros)


def limpar(valor: str | None) -> str:
    if valor is None:
        return ""
    valor = str(valor).replace("\xa0", " ")
    valor = re.sub(r"\s+", " ", valor)
    return valor.strip()


def slug(valor: str, max_len: int = 80) -> str:
    valor = limpar(valor).lower()
    valor = unicodedata.normalize("NFKD", valor)
    valor = "".join(ch for ch in valor if not unicodedata.combining(ch))
    valor = re.sub(r"[^a-z0-9]+", "_", valor)
    valor = re.sub(r"_+", "_", valor).strip("_")
    return valor[:max_len].strip("_") or "sem_valor"


def codigo_por_nome_arquivo(nome: str) -> str:
    nome_lower = limpar(nome).lower()

    achado = re.search(r"(tabela|quadro)\s*[-_]?(\d+)[-_.](\d+)", nome_lower)
    if achado:
        tipo = achado.group(1).capitalize()
        return f"{tipo} {achado.group(2)}.{achado.group(3)}"

    achado = re.search(r"(tabela|quadro)\s*[-_]?(\d+)", nome_lower)
    if achado:
        tipo = achado.group(1).capitalize()
        return f"{tipo} {achado.group(2)}"

    return ""


def inferir_tipo_final(row: dict[str, str]) -> str:
    ext = limpar(row.get("extensao_url")).lower()
    url = limpar(row.get("url_recurso")).lower()
    bloco = limpar(row.get("tipo_bloco_pagina")).lower()
    nome = limpar(row.get("nome_arquivo_url")).lower()
    contexto = limpar(row.get("titulo_recurso_contexto")).lower()

    texto_total = " ".join([url, bloco, nome, contexto])

    # Regra principal: extensão de dado ganha da posição errada na página.
    if ext in DATASET_EXT:
        return "dataset"

    # Metadados podem estar em docx/pdf/doc.
    if ext in METADADOS_EXT and ("metadad" in texto_total or bloco == "metadados"):
        return "metadados"

    if ext == ".pdf":
        return "documento_pdf"

    if ext:
        return "arquivo"

    return "link"


def secao_canonica(secao_numero: str, secao_nome_original: str) -> tuple[str, str, str]:
    secao_numero = limpar(secao_numero)
    secao_nome_original = limpar(secao_nome_original)

    if secao_numero in SECOES_CANONICAS:
        return secao_numero, SECOES_CANONICAS[secao_numero], slug(SECOES_CANONICAS[secao_numero], 60)

    return "sem_secao", "sem_secao", "sem_secao"


def montar_nome_padronizado(row: dict[str, str], tipo_final: str, secao_numero_norm: str, codigo_final: str) -> str:
    ano = limpar(row.get("ano_anuario")) or "sem_ano"
    ext = limpar(row.get("extensao_url")).lower()
    id_recurso = limpar(row.get("id_recurso"))[:8] or "semid"

    if secao_numero_norm == "sem_secao":
        secao_txt = "sem_secao"
    else:
        secao_txt = f"secao_{int(secao_numero_norm):02d}"

    codigo_txt = slug(codigo_final, 40) if codigo_final else f"sem_codigo_{id_recurso}"

    nome = f"anp_anuario_{ano}_{secao_txt}_{tipo_final}_{codigo_txt}{ext}"
    return nome


def main() -> None:
    print(f"[INFO] BASE usada pelo Python: {BASE}")
    print(f"[INFO] Entrada: {ARQ_ENTRADA}")

    if not ARQ_ENTRADA.exists():
        print("[ERRO] Inventario bruto nao encontrado.")
        return

    rows = ler_csv(ARQ_ENTRADA)

    normalizados: list[dict[str, str]] = []
    revisao: list[dict[str, str]] = []

    for row in rows:
        ano = limpar(row.get("ano_anuario"))
        secao_numero_original = limpar(row.get("secao_numero"))
        secao_nome_original = limpar(row.get("secao_nome"))
        secao_numero_norm, secao_nome_norm, secao_slug = secao_canonica(secao_numero_original, secao_nome_original)

        tipo_final = inferir_tipo_final(row)

        codigo_original = limpar(row.get("codigo_tabela_ou_quadro"))
        codigo_extraido = codigo_por_nome_arquivo(limpar(row.get("nome_arquivo_url")))
        codigo_final = codigo_original or codigo_extraido

        nome_padronizado = montar_nome_padronizado(row, tipo_final, secao_numero_norm, codigo_final)

        if secao_numero_norm == "sem_secao":
            pasta_relativa = f"00_original_anp/{ano}/sem_secao/{tipo_final}"
        else:
            pasta_relativa = f"00_original_anp/{ano}/secao_{int(secao_numero_norm):02d}_{secao_slug}/{tipo_final}"

        fl_baixavel = "1" if tipo_final in {"dataset", "metadados"} and limpar(row.get("url_recurso")) else "0"

        motivos_revisao = []

        if secao_numero_norm == "sem_secao":
            motivos_revisao.append("sem_secao")

        if not codigo_final:
            motivos_revisao.append("sem_codigo_tabela_ou_quadro")

        if tipo_final not in {"dataset", "metadados"}:
            motivos_revisao.append("tipo_fora_do_escopo_inicial")

        novo = {
            **row,
            "secao_numero_original": secao_numero_original,
            "secao_nome_original": secao_nome_original,
            "secao_numero_norm": secao_numero_norm,
            "secao_nome_norm": secao_nome_norm,
            "secao_slug": secao_slug,
            "tipo_recurso_final": tipo_final,
            "codigo_tabela_ou_quadro_final": codigo_final,
            "codigo_extraido_nome_arquivo": codigo_extraido,
            "fl_baixavel": fl_baixavel,
            "pasta_relativa_destino": pasta_relativa,
            "nome_arquivo_padronizado": nome_padronizado,
            "motivos_revisao": "|".join(motivos_revisao),
        }

        normalizados.append(novo)

        if motivos_revisao:
            revisao.append({
                "id_recurso": limpar(row.get("id_recurso")),
                "ano_anuario": ano,
                "secao_numero_original": secao_numero_original,
                "secao_nome_original": secao_nome_original,
                "tipo_bloco_pagina": limpar(row.get("tipo_bloco_pagina")),
                "tipo_recurso_inferido": limpar(row.get("tipo_recurso_inferido")),
                "tipo_recurso_final": tipo_final,
                "codigo_tabela_ou_quadro_original": codigo_original,
                "codigo_tabela_ou_quadro_final": codigo_final,
                "extensao_url": limpar(row.get("extensao_url")),
                "url_recurso": limpar(row.get("url_recurso")),
                "motivos_revisao": "|".join(motivos_revisao),
            })

    # Garante unicidade do nome padronizado dentro da pasta de destino.
    vistos_nome = Counter()
    for row in normalizados:
        chave = (row["pasta_relativa_destino"], row["nome_arquivo_padronizado"])
        vistos_nome[chave] += 1
        if vistos_nome[chave] > 1:
            stem = row["nome_arquivo_padronizado"]
            ext = ""
            if "." in stem:
                partes = stem.rsplit(".", 1)
                stem = partes[0]
                ext = "." + partes[1]
            row["nome_arquivo_padronizado"] = f"{stem}_{row['id_recurso'][:8]}{ext}"

    # Cria lista deduplicada para download.
    vistos_download = set()
    para_download = []

    for row in normalizados:
        if row["fl_baixavel"] != "1":
            continue

        chave = (row["ano_anuario"], row["url_recurso"])
        if chave in vistos_download:
            continue

        vistos_download.add(chave)
        para_download.append(row)

    campos_normalizado = list(normalizados[0].keys()) if normalizados else []
    campos_download = campos_normalizado

    campos_revisao = [
        "id_recurso",
        "ano_anuario",
        "secao_numero_original",
        "secao_nome_original",
        "tipo_bloco_pagina",
        "tipo_recurso_inferido",
        "tipo_recurso_final",
        "codigo_tabela_ou_quadro_original",
        "codigo_tabela_ou_quadro_final",
        "extensao_url",
        "url_recurso",
        "motivos_revisao",
    ]

    escrever_csv(ARQ_NORMALIZADO, normalizados, campos_normalizado)
    escrever_csv(ARQ_DOWNLOAD, para_download, campos_download)
    escrever_csv(ARQ_REVISAO, revisao, campos_revisao)

    por_tipo_bruto = Counter(row.get("tipo_recurso_inferido", "") for row in rows)
    por_tipo_final = Counter(row["tipo_recurso_final"] for row in normalizados)
    por_ext = Counter(row.get("extensao_url", "") for row in normalizados)
    por_secao_norm = Counter((row["secao_numero_norm"], row["secao_nome_norm"]) for row in normalizados)
    por_download_tipo = Counter(row["tipo_recurso_final"] for row in para_download)

    urls_total = [row["url_recurso"] for row in normalizados if row["url_recurso"]]
    qtd_urls_repetidas = sum(1 for _, qtd in Counter(urls_total).items() if qtd > 1)

    agora = agora_utc_iso()

    linhas = []
    linhas.append("# Normalização do Catálogo — ANP Anuário Estatístico")
    linhas.append("")
    linhas.append(f"Data de normalização UTC: {agora}")
    linhas.append("")
    linhas.append("## Totais")
    linhas.append("")
    linhas.append(f"- Registros no inventário bruto: {len(rows)}")
    linhas.append(f"- Registros no catálogo normalizado: {len(normalizados)}")
    linhas.append(f"- Registros baixáveis deduplicados: {len(para_download)}")
    linhas.append(f"- Registros para revisão manual: {len(revisao)}")
    linhas.append(f"- URLs repetidas no catálogo normalizado: {qtd_urls_repetidas}")
    linhas.append("")
    linhas.append("## Tipo inferido originalmente")
    linhas.append("")
    for tipo, qtd in sorted(por_tipo_bruto.items()):
        linhas.append(f"- {tipo or 'sem_tipo'}: {qtd}")

    linhas.append("")
    linhas.append("## Tipo final normalizado")
    linhas.append("")
    for tipo, qtd in sorted(por_tipo_final.items()):
        linhas.append(f"- {tipo}: {qtd}")

    linhas.append("")
    linhas.append("## Registros para download por tipo")
    linhas.append("")
    for tipo, qtd in sorted(por_download_tipo.items()):
        linhas.append(f"- {tipo}: {qtd}")

    linhas.append("")
    linhas.append("## Extensões")
    linhas.append("")
    for ext, qtd in sorted(por_ext.items()):
        linhas.append(f"- {ext or 'sem_extensao'}: {qtd}")

    linhas.append("")
    linhas.append("## Seções normalizadas")
    linhas.append("")
    for (secao_numero, secao_nome), qtd in sorted(por_secao_norm.items()):
        linhas.append(f"- {secao_numero} | {secao_nome}: {qtd}")

    linhas.append("")
    linhas.append("## Observação")
    linhas.append("")
    linhas.append("O inventário bruto foi preservado. Este arquivo cria uma visão normalizada para orientar download, organização em pastas e futura carga no PostgreSQL.")
    linhas.append("")

    ARQ_RESUMO.write_text("\n".join(linhas), encoding="utf-8")

    print("[OK] Normalizacao concluida.")
    print(f"[OK] Registros brutos: {len(rows)}")
    print(f"[OK] Registros normalizados: {len(normalizados)}")
    print(f"[OK] Registros baixaveis deduplicados: {len(para_download)}")
    print(f"[OK] Registros para revisao manual: {len(revisao)}")
    print(f"[OK] Catalogo normalizado: {ARQ_NORMALIZADO}")
    print(f"[OK] Catalogo para download: {ARQ_DOWNLOAD}")
    print(f"[OK] Revisao manual: {ARQ_REVISAO}")
    print(f"[OK] Resumo: {ARQ_RESUMO}")


if __name__ == "__main__":
    main()
