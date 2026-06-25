from __future__ import annotations

import csv
import os
import re
import unicodedata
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

ARQ_ENTRADA = (
    CATALOGO_DIR
    / "anp_anuario_links_recursos_normalizado.csv"
)

ARQ_FINAL = (
    CATALOGO_DIR
    / "anp_anuario_links_recursos_download_final.csv"
)

ARQ_EXCLUIDOS = (
    CATALOGO_DIR
    / "anp_anuario_links_recursos_excluidos_final.csv"
)

ARQ_DUPLICADOS = (
    CATALOGO_DIR
    / "anp_anuario_decisoes_duplicados_final.csv"
)

ARQ_ALERTAS = (
    CATALOGO_DIR
    / "anp_anuario_alertas_catalogo_final.csv"
)

ARQ_QA = (
    CATALOGO_DIR
    / "anp_anuario_qa_catalogo_download_final.md"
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

SECOES = {
    "1": "Panorama Internacional",
    "2": "Indústria Nacional do Petróleo e do Gás Natural",
    "3": "Comercialização",
    "4": "Biocombustíveis",
    "5": "Rodadas de Licitações",
}

TIPOS_VALIDOS = {
    "dataset",
    "metadados",
}

PADRAO_OFICIAL_GERAL = (
    "/centrais-de-conteudo/dados-abertos/arquivos/"
)

PADRAO_OFICIAL_2021 = (
    "/centrais-de-conteudo/publicacoes/"
    "anuario-estatistico/"
    "arquivos-anuario-estatistico-2021-"
    "metadados-pdf-e-dados-abertos-csv/"
)

PADROES_INSTITUCIONAIS = [
    "/acesso-a-informacao/",
    "/arquivos-lgpd/",
    "agenda-dirigentes",
    "termo-uso",
    "politica-privacidade",
    "governanca-privacidade",
    "/assuntos/tecnologia-meio-ambiente/",
]


def agora_utc() -> str:
    return (
        datetime.now(timezone.utc)
        .replace(microsecond=0)
        .isoformat()
    )


def limpar(valor: str | None) -> str:
    if valor is None:
        return ""

    valor = str(valor).replace("\xa0", " ")
    valor = re.sub(r"\s+", " ", valor)
    return valor.strip()


def normalizar_codigo(valor: str | None) -> str:
    return limpar(valor).casefold()


def slug(valor: str, limite: int = 90) -> str:
    valor = limpar(valor).lower()
    valor = unicodedata.normalize("NFKD", valor)

    valor = "".join(
        caractere
        for caractere in valor
        if not unicodedata.combining(caractere)
    )

    valor = re.sub(r"[^a-z0-9]+", "_", valor)
    valor = re.sub(r"_+", "_", valor).strip("_")

    return valor[:limite].strip("_") or "sem_valor"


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


def extrair_codigo_url(
    nome_arquivo: str,
    url: str,
) -> str:
    texto = f"{nome_arquivo} {url}".lower()

    achado = re.search(
        r"(tabela|quadro)\s*[-_]?"
        r"(\d+)[-_.](\d+)",
        texto,
    )

    if achado:
        tipo = achado.group(1).capitalize()
        capitulo = achado.group(2)
        numero = achado.group(3)
        return f"{tipo} {capitulo}.{numero}"

    achado = re.search(
        r"(tabela|quadro)\s*[-_]?(\d+)",
        texto,
    )

    if achado:
        tipo = achado.group(1).capitalize()
        numero = achado.group(2)
        return f"{tipo} {numero}"

    return ""


def extrair_secao_url(url: str) -> str:
    url_lower = limpar(url).lower()

    padroes = [
        r"/secao[-_]?([1-5])(?:[-_/]|$)",
        r"/cap[-_]?([1-5])(?:[-_/]|$)",
        r"secao[-_]?([1-5])[-_]",
    ]

    for padrao in padroes:
        achado = re.search(
            padrao,
            url_lower,
        )

        if achado:
            return achado.group(1)

    return ""


def identificar_origem_oficial(
    ano: str,
    url: str,
) -> tuple[bool, str]:
    url_lower = limpar(url).lower()

    for padrao in PADROES_INSTITUCIONAIS:
        if padrao in url_lower:
            return (
                False,
                f"url_institucional_ou_rodape:{padrao}",
            )

    if PADRAO_OFICIAL_GERAL in url_lower:
        return True, "dados_abertos_arquivos"

    if (
        ano == "2021"
        and PADRAO_OFICIAL_2021 in url_lower
    ):
        return True, "publicacoes_anuario_2021"

    return False, "url_fora_dos_padroes_oficiais"


def calcular_dados_canonicos(
    row: dict[str, str],
) -> dict[str, str]:
    ano = limpar(row.get("ano_anuario"))
    url = limpar(row.get("url_recurso"))
    nome_arquivo = limpar(row.get("nome_arquivo_url"))
    tipo = limpar(row.get("tipo_recurso_final")).lower()

    secao_original = limpar(
        row.get("secao_numero_norm")
    )

    secao_url = extrair_secao_url(url)

    if secao_original in SECOES:
        secao_final = secao_original
    elif secao_url in SECOES:
        secao_final = secao_url
    else:
        secao_final = ""

    codigo_contexto = limpar(
        row.get("codigo_tabela_ou_quadro_final")
    )

    codigo_url = extrair_codigo_url(
        nome_arquivo,
        url,
    )

    if codigo_url:
        codigo_final = codigo_url
    else:
        codigo_final = codigo_contexto

    extensao = limpar(
        row.get("extensao_url")
    ).lower()

    if (
        not codigo_final
        and extensao == ".zip"
        and secao_final
    ):
        codigo_final = f"Pacote Seção {secao_final}"

    if (
        codigo_contexto
        and codigo_url
        and normalizar_codigo(codigo_contexto)
        == normalizar_codigo(codigo_url)
    ):
        status_codigo = "bate"
    elif codigo_contexto and codigo_url:
        status_codigo = "diverge"
    elif codigo_url:
        status_codigo = "somente_codigo_url"
    elif codigo_contexto:
        status_codigo = "somente_codigo_contexto"
    else:
        status_codigo = "sem_codigo"

    oficial, origem_oficial = identificar_origem_oficial(
        ano,
        url,
    )

    return {
        "ano": ano,
        "url": url,
        "tipo": tipo,
        "extensao": extensao,
        "secao_final": secao_final,
        "secao_url": secao_url,
        "codigo_contexto": codigo_contexto,
        "codigo_url": codigo_url,
        "codigo_final": codigo_final,
        "status_codigo": status_codigo,
        "oficial": "1" if oficial else "0",
        "origem_oficial": origem_oficial,
    }


def avaliar_elegibilidade(
    row: dict[str, str],
    dados: dict[str, str],
) -> tuple[bool, str]:
    if not dados["url"]:
        return False, "sem_url"

    if dados["tipo"] not in TIPOS_VALIDOS:
        return False, "tipo_fora_do_escopo"

    if dados["oficial"] != "1":
        return False, dados["origem_oficial"]

    if not dados["secao_final"]:
        return False, "sem_secao_identificavel"

    if not dados["codigo_final"]:
        return False, "sem_codigo_identificavel"

    return True, "elegivel"


def calcular_pontuacao(
    row: dict[str, str],
    dados: dict[str, str],
) -> int:
    pontos = 0

    if dados["status_codigo"] == "bate":
        pontos += 100

    elif dados["status_codigo"] == "somente_codigo_url":
        pontos += 70

    elif dados["status_codigo"] == "somente_codigo_contexto":
        pontos += 40

    elif dados["status_codigo"] == "diverge":
        pontos += 10

    if dados["codigo_url"]:
        pontos += 30

    if dados["secao_final"]:
        pontos += 20

    if (
        dados["secao_url"]
        and dados["secao_url"]
        == dados["secao_final"]
    ):
        pontos += 10

    rotulo = normalizar_codigo(
        row.get("rotulo_link")
    )

    if (
        dados["codigo_final"]
        and normalizar_codigo(dados["codigo_final"])
        in rotulo
    ):
        pontos += 20

    if limpar(row.get("titulo_recurso_contexto")):
        pontos += 5

    if dados["tipo"] in TIPOS_VALIDOS:
        pontos += 5

    return pontos


def montar_nome_e_pasta(
    row: dict[str, str],
    dados: dict[str, str],
) -> tuple[str, str]:
    ano = dados["ano"]
    secao_numero = dados["secao_final"]
    secao_nome = SECOES[secao_numero]
    tipo = dados["tipo"]
    extensao = dados["extensao"]
    codigo = dados["codigo_final"]

    pasta_tipo = (
        "datasets"
        if tipo == "dataset"
        else "metadados"
    )

    secao_slug = slug(
        secao_nome,
        limite=70,
    )

    codigo_slug = slug(
        codigo,
        limite=50,
    )

    pasta = (
        f"00_original_anp/"
        f"{ano}/"
        f"secao_{int(secao_numero):02d}_"
        f"{secao_slug}/"
        f"{pasta_tipo}"
    )

    nome = (
        f"anp_anuario_"
        f"{ano}_"
        f"secao_{int(secao_numero):02d}_"
        f"{pasta_tipo}_"
        f"{codigo_slug}"
        f"{extensao}"
    )

    return pasta, nome


def main() -> None:
    print(f"[INFO] BASE usada pelo Python: {BASE}")
    print(f"[INFO] Entrada: {ARQ_ENTRADA}")

    if not ARQ_ENTRADA.exists():
        print("[ERRO] Catalogo normalizado nao encontrado.")
        return

    rows = ler_csv(ARQ_ENTRADA)

    elegiveis_por_url: dict[
        tuple[str, str],
        list[tuple[dict[str, str], dict[str, str], int]]
    ] = defaultdict(list)

    excluidos: list[dict[str, str]] = []

    campos_base = list(rows[0].keys())

    campos_extras = [
        "secao_numero_curado",
        "secao_nome_curado",
        "codigo_contexto_original",
        "codigo_extraido_url",
        "codigo_recurso_curado",
        "status_codigo_contexto_url",
        "origem_url_oficial",
        "pontuacao_selecao",
        "qtd_candidatos_mesma_url",
        "fl_selecionado_final",
        "id_recurso_selecionado",
        "motivo_decisao_final",
        "pasta_relativa_destino_final",
        "nome_arquivo_padronizado_final",
    ]

    campos_saida = campos_base + campos_extras

    for row in rows:
        dados = calcular_dados_canonicos(row)
        elegivel, motivo = avaliar_elegibilidade(
            row,
            dados,
        )

        base_saida = {
            **row,
            "secao_numero_curado": dados["secao_final"],
            "secao_nome_curado": (
                SECOES.get(
                    dados["secao_final"],
                    "",
                )
            ),
            "codigo_contexto_original": (
                dados["codigo_contexto"]
            ),
            "codigo_extraido_url": dados["codigo_url"],
            "codigo_recurso_curado": dados["codigo_final"],
            "status_codigo_contexto_url": (
                dados["status_codigo"]
            ),
            "origem_url_oficial": (
                dados["origem_oficial"]
            ),
            "pontuacao_selecao": "",
            "qtd_candidatos_mesma_url": "",
            "fl_selecionado_final": "0",
            "id_recurso_selecionado": "",
            "motivo_decisao_final": motivo,
            "pasta_relativa_destino_final": "",
            "nome_arquivo_padronizado_final": "",
        }

        if not elegivel:
            excluidos.append(base_saida)
            continue

        pontos = calcular_pontuacao(
            row,
            dados,
        )

        chave = (
            dados["ano"],
            dados["url"],
        )

        elegiveis_por_url[chave].append(
            (
                base_saida,
                dados,
                pontos,
            )
        )

    finais: list[dict[str, str]] = []
    decisoes_duplicados: list[dict[str, str]] = []
    alertas: list[dict[str, str]] = []

    for chave, candidatos in sorted(
        elegiveis_por_url.items()
    ):
        candidatos_ordenados = sorted(
            candidatos,
            key=lambda item: (
                item[2],
                item[0].get("id_recurso", ""),
            ),
            reverse=True,
        )

        escolhido, dados_escolhido, pontos_escolhido = (
            candidatos_ordenados[0]
        )

        pasta, nome = montar_nome_e_pasta(
            escolhido,
            dados_escolhido,
        )

        escolhido["pontuacao_selecao"] = str(
            pontos_escolhido
        )
        escolhido["qtd_candidatos_mesma_url"] = str(
            len(candidatos)
        )
        escolhido["fl_selecionado_final"] = "1"
        escolhido["id_recurso_selecionado"] = escolhido.get(
            "id_recurso",
            "",
        )
        escolhido["motivo_decisao_final"] = (
            "melhor_candidato_por_codigo_url"
            if len(candidatos) > 1
            else "unico_candidato_elegivel"
        )
        escolhido["pasta_relativa_destino_final"] = pasta
        escolhido["nome_arquivo_padronizado_final"] = nome

        finais.append(escolhido)

        if (
            dados_escolhido["status_codigo"]
            not in {"bate", "somente_codigo_url"}
        ):
            alertas.append({
                "id_recurso": escolhido.get(
                    "id_recurso",
                    "",
                ),
                "ano_anuario": dados_escolhido["ano"],
                "tipo_alerta": (
                    "codigo_contexto_nao_confirmado"
                ),
                "detalhe": (
                    dados_escolhido["status_codigo"]
                ),
                "codigo_contexto": (
                    dados_escolhido["codigo_contexto"]
                ),
                "codigo_url": (
                    dados_escolhido["codigo_url"]
                ),
                "url_recurso": (
                    dados_escolhido["url"]
                ),
            })

        if len(candidatos) > 1:
            for candidato, dados, pontos in candidatos_ordenados:
                selecionado = (
                    candidato.get("id_recurso", "")
                    == escolhido.get("id_recurso", "")
                )

                decisoes_duplicados.append({
                    "ano_anuario": dados["ano"],
                    "url_recurso": dados["url"],
                    "id_recurso": candidato.get(
                        "id_recurso",
                        "",
                    ),
                    "codigo_contexto": (
                        dados["codigo_contexto"]
                    ),
                    "codigo_url": dados["codigo_url"],
                    "status_codigo": (
                        dados["status_codigo"]
                    ),
                    "pontuacao": str(pontos),
                    "fl_selecionado": (
                        "1" if selecionado else "0"
                    ),
                    "id_recurso_selecionado": (
                        escolhido.get(
                            "id_recurso",
                            "",
                        )
                    ),
                    "rotulo_link": candidato.get(
                        "rotulo_link",
                        "",
                    ),
                    "titulo_recurso_contexto": (
                        candidato.get(
                            "titulo_recurso_contexto",
                            "",
                        )
                    ),
                })

                if not selecionado:
                    candidato["pontuacao_selecao"] = str(
                        pontos
                    )
                    candidato[
                        "qtd_candidatos_mesma_url"
                    ] = str(len(candidatos))
                    candidato[
                        "id_recurso_selecionado"
                    ] = escolhido.get(
                        "id_recurso",
                        "",
                    )
                    candidato[
                        "motivo_decisao_final"
                    ] = (
                        "duplicado_nao_selecionado_"
                        "por_menor_pontuacao"
                    )

                    excluidos.append(candidato)

    # Garante nomes únicos dentro da pasta.
    nomes_vistos: Counter[tuple[str, str]] = Counter()

    for row in finais:
        chave_nome = (
            row["pasta_relativa_destino_final"],
            row["nome_arquivo_padronizado_final"],
        )

        nomes_vistos[chave_nome] += 1

        if nomes_vistos[chave_nome] > 1:
            nome = row["nome_arquivo_padronizado_final"]
            extensao = Path(nome).suffix
            stem = (
                nome[:-len(extensao)]
                if extensao
                else nome
            )

            row["nome_arquivo_padronizado_final"] = (
                f"{stem}_"
                f"{row.get('id_recurso', '')[:8]}"
                f"{extensao}"
            )

    campos_decisoes = [
        "ano_anuario",
        "url_recurso",
        "id_recurso",
        "codigo_contexto",
        "codigo_url",
        "status_codigo",
        "pontuacao",
        "fl_selecionado",
        "id_recurso_selecionado",
        "rotulo_link",
        "titulo_recurso_contexto",
    ]

    campos_alertas = [
        "id_recurso",
        "ano_anuario",
        "tipo_alerta",
        "detalhe",
        "codigo_contexto",
        "codigo_url",
        "url_recurso",
    ]

    escrever_csv(
        ARQ_FINAL,
        finais,
        campos_saida,
    )

    escrever_csv(
        ARQ_EXCLUIDOS,
        excluidos,
        campos_saida,
    )

    escrever_csv(
        ARQ_DUPLICADOS,
        decisoes_duplicados,
        campos_decisoes,
    )

    escrever_csv(
        ARQ_ALERTAS,
        alertas,
        campos_alertas,
    )

    por_ano = Counter(
        row.get("ano_anuario", "")
        for row in finais
    )

    por_tipo = Counter(
        row.get("tipo_recurso_final", "")
        for row in finais
    )

    por_extensao = Counter(
        row.get("extensao_url", "")
        for row in finais
    )

    por_secao = Counter(
        (
            row.get("secao_numero_curado", ""),
            row.get("secao_nome_curado", ""),
        )
        for row in finais
    )

    urls = [
        (
            row.get("ano_anuario", ""),
            row.get("url_recurso", ""),
        )
        for row in finais
    ]

    urls_duplicadas_finais = sum(
        1
        for qtd in Counter(urls).values()
        if qtd > 1
    )

    anos_encontrados = {
        row.get("ano_anuario", "")
        for row in finais
    }

    anos_faltantes = sorted(
        ANOS_ESPERADOS - anos_encontrados,
        reverse=True,
    )

    sem_secao = sum(
        1
        for row in finais
        if not row.get("secao_numero_curado")
    )

    sem_codigo = sum(
        1
        for row in finais
        if not row.get("codigo_recurso_curado")
    )

    fora_padrao_oficial = sum(
        1
        for row in finais
        if row.get("origem_url_oficial")
        not in {
            "dados_abertos_arquivos",
            "publicacoes_anuario_2021",
        }
    )

    linhas = []
    linhas.append(
        "# QA Final do Catálogo para Download — ANP"
    )
    linhas.append("")
    linhas.append(
        f"Data de execução UTC: {agora_utc()}"
    )
    linhas.append("")
    linhas.append("## Totais")
    linhas.append("")
    linhas.append(
        f"- Registros normalizados de entrada: {len(rows)}"
    )
    linhas.append(
        f"- Registros finais para download: {len(finais)}"
    )
    linhas.append(
        f"- Registros excluídos: {len(excluidos)}"
    )
    linhas.append(
        f"- Linhas avaliadas em grupos duplicados: "
        f"{len(decisoes_duplicados)}"
    )
    linhas.append(
        f"- Alertas restantes: {len(alertas)}"
    )
    linhas.append("")
    linhas.append("## Validações críticas")
    linhas.append("")
    linhas.append(
        f"- Anos faltantes: "
        f"{', '.join(anos_faltantes) or 'nenhum'}"
    )
    linhas.append(
        f"- URLs duplicadas no catálogo final: "
        f"{urls_duplicadas_finais}"
    )
    linhas.append(
        f"- Registros sem seção: {sem_secao}"
    )
    linhas.append(
        f"- Registros sem código: {sem_codigo}"
    )
    linhas.append(
        f"- Registros fora dos padrões oficiais: "
        f"{fora_padrao_oficial}"
    )
    linhas.append("")
    linhas.append("## Registros por ano")
    linhas.append("")

    for ano, qtd in sorted(
        por_ano.items(),
        reverse=True,
    ):
        linhas.append(f"- {ano}: {qtd}")

    linhas.append("")
    linhas.append("## Registros por tipo")
    linhas.append("")

    for tipo, qtd in sorted(por_tipo.items()):
        linhas.append(f"- {tipo}: {qtd}")

    linhas.append("")
    linhas.append("## Registros por extensão")
    linhas.append("")

    for extensao, qtd in sorted(
        por_extensao.items()
    ):
        linhas.append(
            f"- {extensao or 'sem_extensao'}: {qtd}"
        )

    linhas.append("")
    linhas.append("## Registros por seção")
    linhas.append("")

    for (numero, nome), qtd in sorted(
        por_secao.items()
    ):
        linhas.append(
            f"- {numero} | {nome}: {qtd}"
        )

    linhas.append("")
    linhas.append("## Critério de seleção")
    linhas.append("")
    linhas.append(
        "Quando a mesma URL apareceu mais de uma vez, "
        "foi selecionado o registro com maior aderência "
        "entre o código do contexto e o código extraído "
        "do nome do arquivo ou da própria URL."
    )
    linhas.append("")
    linhas.append(
        "O padrão oficial alternativo usado pela ANP "
        "em 2021 foi aceito explicitamente."
    )
    linhas.append("")

    ARQ_QA.write_text(
        "\n".join(linhas),
        encoding="utf-8",
    )

    print("[OK] Curadoria final concluida.")
    print(f"[OK] Registros de entrada: {len(rows)}")
    print(f"[OK] Registros finais: {len(finais)}")
    print(f"[OK] Registros excluidos: {len(excluidos)}")
    print(
        f"[OK] Linhas de decisoes duplicadas: "
        f"{len(decisoes_duplicados)}"
    )
    print(f"[OK] Alertas restantes: {len(alertas)}")
    print(f"[OK] Anos faltantes: {anos_faltantes}")
    print(
        f"[OK] URLs duplicadas finais: "
        f"{urls_duplicadas_finais}"
    )
    print(f"[OK] Sem secao: {sem_secao}")
    print(f"[OK] Sem codigo: {sem_codigo}")
    print(f"[OK] Catalogo final: {ARQ_FINAL}")
    print(f"[OK] Excluidos: {ARQ_EXCLUIDOS}")
    print(f"[OK] Decisoes duplicados: {ARQ_DUPLICADOS}")
    print(f"[OK] Alertas: {ARQ_ALERTAS}")
    print(f"[OK] QA: {ARQ_QA}")


if __name__ == "__main__":
    main()
