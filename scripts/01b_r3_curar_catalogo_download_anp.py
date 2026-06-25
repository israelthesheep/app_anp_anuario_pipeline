from __future__ import annotations

import csv
import os
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path


BASE = Path(os.environ["ANP_BASE_DIR"]).expanduser().resolve()

CATALOGO_DIR = BASE / "30_datasets_tratados" / "anp_anuario_estatistico" / "catalogo"

ARQ_ENTRADA = CATALOGO_DIR / "anp_anuario_links_recursos_normalizado.csv"

ARQ_CURADO = CATALOGO_DIR / "anp_anuario_links_recursos_download_curado.csv"
ARQ_EXCLUIDOS = CATALOGO_DIR / "anp_anuario_links_recursos_excluidos_curadoria.csv"
ARQ_RESUMO = CATALOGO_DIR / "anp_anuario_resumo_curadoria_download.md"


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
    return "" if valor is None else str(valor).strip()


def avaliar_escopo(row: dict[str, str]) -> tuple[bool, str]:
    url = limpar(row.get("url_recurso")).lower()
    tipo = limpar(row.get("tipo_recurso_final")).lower()
    ext = limpar(row.get("extensao_url")).lower()
    secao = limpar(row.get("secao_numero_norm")).lower()
    codigo = limpar(row.get("codigo_tabela_ou_quadro_final"))

    if not url:
        return False, "sem_url"

    if tipo not in {"dataset", "metadados"}:
        return False, "tipo_fora_do_escopo"

    # Remove claramente links institucionais/rodape.
    padroes_excluir = [
        "/acesso-a-informacao/",
        "/arquivos-lgpd/",
        "agenda-dirigentes",
        "termo-uso",
        "politica-privacidade",
        "governanca-privacidade",
        "/assuntos/tecnologia-meio-ambiente/",
    ]

    for padrao in padroes_excluir:
        if padrao in url:
            return False, f"url_institucional_ou_rodape:{padrao}"

    # Escopo principal do projeto: arquivos oficiais de dados abertos da ANP.
    if "/centrais-de-conteudo/dados-abertos/arquivos/" not in url:
        return False, "fora_da_pasta_oficial_dados_abertos_arquivos"

    # Para a maior parte dos arquivos, exigimos seção normalizada.
    # Exceção: alguns pacotes zip antigos podem vir sem seção capturada, mas ainda sob /dados-abertos/arquivos/.
    if secao == "sem_secao" and ext != ".zip":
        return False, "sem_secao_fora_de_excecao_zip"

    # Se não há código, só aceitamos ZIP como exceção de pacote consolidado.
    if not codigo and ext != ".zip":
        return False, "sem_codigo_fora_de_excecao_zip"

    return True, "incluido"


def main() -> None:
    print(f"[INFO] BASE usada pelo Python: {BASE}")
    print(f"[INFO] Entrada: {ARQ_ENTRADA}")

    if not ARQ_ENTRADA.exists():
        print("[ERRO] Catalogo normalizado nao encontrado.")
        return

    rows = ler_csv(ARQ_ENTRADA)

    curados: list[dict[str, str]] = []
    excluidos: list[dict[str, str]] = []

    vistos = set()

    for row in rows:
        incluir, motivo = avaliar_escopo(row)

        row_saida = {
            **row,
            "fl_curado_download": "1" if incluir else "0",
            "motivo_curadoria": motivo,
        }

        if incluir:
            chave = (row.get("ano_anuario", ""), row.get("url_recurso", ""))
            if chave in vistos:
                row_saida["fl_curado_download"] = "0"
                row_saida["motivo_curadoria"] = "duplicado_pos_curadoria"
                excluidos.append(row_saida)
                continue

            vistos.add(chave)
            curados.append(row_saida)
        else:
            excluidos.append(row_saida)

    campos_saida = list(curados[0].keys()) if curados else list(rows[0].keys()) + ["fl_curado_download", "motivo_curadoria"]

    escrever_csv(ARQ_CURADO, curados, campos_saida)
    escrever_csv(ARQ_EXCLUIDOS, excluidos, campos_saida)

    por_tipo_curado = Counter(row.get("tipo_recurso_final", "") for row in curados)
    por_ano_curado = Counter(row.get("ano_anuario", "") for row in curados)
    por_secao_curado = Counter((row.get("secao_numero_norm", ""), row.get("secao_nome_norm", "")) for row in curados)
    por_motivo_exclusao = Counter(row.get("motivo_curadoria", "") for row in excluidos)
    por_ext_curado = Counter(row.get("extensao_url", "") for row in curados)

    agora = agora_utc_iso()

    linhas = []
    linhas.append("# Curadoria do Catálogo para Download — ANP Anuário Estatístico")
    linhas.append("")
    linhas.append(f"Data de curadoria UTC: {agora}")
    linhas.append("")
    linhas.append("## Totais")
    linhas.append("")
    linhas.append(f"- Registros normalizados de entrada: {len(rows)}")
    linhas.append(f"- Registros curados para download: {len(curados)}")
    linhas.append(f"- Registros excluídos da curadoria: {len(excluidos)}")
    linhas.append("")
    linhas.append("## Curados por tipo")
    linhas.append("")
    for tipo, qtd in sorted(por_tipo_curado.items()):
        linhas.append(f"- {tipo}: {qtd}")

    linhas.append("")
    linhas.append("## Curados por extensão")
    linhas.append("")
    for ext, qtd in sorted(por_ext_curado.items()):
        linhas.append(f"- {ext or 'sem_extensao'}: {qtd}")

    linhas.append("")
    linhas.append("## Curados por ano")
    linhas.append("")
    for ano, qtd in sorted(por_ano_curado.items(), reverse=True):
        linhas.append(f"- {ano}: {qtd}")

    linhas.append("")
    linhas.append("## Curados por seção")
    linhas.append("")
    for (secao_numero, secao_nome), qtd in sorted(por_secao_curado.items()):
        linhas.append(f"- {secao_numero} | {secao_nome}: {qtd}")

    linhas.append("")
    linhas.append("## Motivos de exclusão")
    linhas.append("")
    for motivo, qtd in sorted(por_motivo_exclusao.items()):
        linhas.append(f"- {motivo}: {qtd}")

    linhas.append("")
    linhas.append("## Regra aplicada")
    linhas.append("")
    linhas.append("Foram mantidos apenas recursos classificados como dataset ou metadados, dentro da pasta oficial /centrais-de-conteudo/dados-abertos/arquivos/.")
    linhas.append("Links institucionais, rodapé, LGPD, agenda, governança, termo de uso e páginas fora do escopo foram excluídos.")
    linhas.append("O inventário bruto e o catálogo normalizado foram preservados.")
    linhas.append("")

    ARQ_RESUMO.write_text("\n".join(linhas), encoding="utf-8")

    print("[OK] Curadoria concluida.")
    print(f"[OK] Registros entrada: {len(rows)}")
    print(f"[OK] Registros curados: {len(curados)}")
    print(f"[OK] Registros excluidos: {len(excluidos)}")
    print(f"[OK] Catalogo curado: {ARQ_CURADO}")
    print(f"[OK] Excluidos: {ARQ_EXCLUIDOS}")
    print(f"[OK] Resumo: {ARQ_RESUMO}")


if __name__ == "__main__":
    main()
