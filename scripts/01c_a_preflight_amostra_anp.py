from __future__ import annotations

import csv
import os
import ssl
import time
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


BASE = Path(os.environ["ANP_BASE_DIR"]).expanduser().resolve()

CATALOGO_DIR = (
    BASE
    / "30_datasets_tratados"
    / "anp_anuario_estatistico"
    / "catalogo"
)

LOG_DIR = (
    BASE
    / "10_apps_publicaveis"
    / "app_anp_anuario_pipeline"
    / "logs"
)

ARQ_ENTRADA = (
    CATALOGO_DIR
    / "anp_anuario_links_recursos_download_final.csv"
)

ARQ_AMOSTRA = (
    CATALOGO_DIR
    / "anp_anuario_preflight_amostra.csv"
)

ARQ_RESUMO = (
    CATALOGO_DIR
    / "anp_anuario_preflight_amostra_resumo.md"
)

ARQ_LOG = (
    LOG_DIR
    / "bloco_01c_a_preflight_amostra.log"
)

ANOS = [
    "2025",
    "2024",
    "2023",
    "2022",
    "2021",
    "2020",
    "2019",
    "2018",
]

TIPOS = [
    "dataset",
    "metadados",
]

BYTES_TESTE = 4096
TIMEOUT = 45
TENTATIVAS = 2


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


def criar_contexto_ssl() -> ssl.SSLContext | None:
    if os.environ.get(
        "ANP_SSL_NO_VERIFY",
        "",
    ).strip() == "1":
        print(
            "[AVISO] ANP_SSL_NO_VERIFY=1 ativo: "
            "verificacao SSL desabilitada nesta execucao."
        )
        return ssl._create_unverified_context()

    return None


def selecionar_amostra(
    registros: list[dict[str, str]],
) -> list[dict[str, str]]:
    grupos: dict[
        tuple[str, str],
        list[dict[str, str]],
    ] = defaultdict(list)

    for row in registros:
        ano = limpar(row.get("ano_anuario"))
        tipo = limpar(row.get("tipo_recurso_final"))

        grupos[(ano, tipo)].append(row)

    selecionados: list[dict[str, str]] = []
    ids_vistos: set[str] = set()

    def adicionar(row: dict[str, str]) -> None:
        id_recurso = limpar(row.get("id_recurso"))

        if id_recurso in ids_vistos:
            return

        ids_vistos.add(id_recurso)
        selecionados.append(row)

    # Dois representantes por combinação ano/tipo:
    # primeiro e último após ordenação por seção e código.
    for ano in ANOS:
        for tipo in TIPOS:
            grupo = sorted(
                grupos.get((ano, tipo), []),
                key=lambda row: (
                    limpar(row.get("secao_numero_curado")),
                    limpar(row.get("codigo_recurso_curado")),
                    limpar(row.get("url_recurso")),
                ),
            )

            if not grupo:
                continue

            adicionar(grupo[0])

            if len(grupo) > 1:
                adicionar(grupo[-1])

    # Inclui obrigatoriamente todo ZIP existente.
    for row in registros:
        if limpar(row.get("extensao_url")).lower() == ".zip":
            adicionar(row)

    return selecionados


def detectar_assinatura(
    conteudo: bytes,
) -> str:
    if not conteudo:
        return "vazio"

    sem_espacos = conteudo.lstrip(
        b"\xef\xbb\xbf\xff\xfe \t\r\n"
    )

    inicio_lower = sem_espacos[:1024].lower()

    if (
        inicio_lower.startswith(b"<!doctype html")
        or inicio_lower.startswith(b"<html")
        or b"<html" in inicio_lower
    ):
        return "html"

    if conteudo.startswith(b"%PDF"):
        return "pdf"

    if conteudo.startswith(
        (
            b"PK\x03\x04",
            b"PK\x05\x06",
            b"PK\x07\x08",
        )
    ):
        return "zip_container"

    if conteudo.startswith(
        (
            b"\xff\xfe",
            b"\xfe\xff",
        )
    ):
        return "texto_utf16"

    if b"\x00" not in conteudo[:1024]:
        return "texto_ou_csv"

    return "binario_desconhecido"


def validar_formato(
    extensao: str,
    assinatura: str,
    status_http: int | None,
    bytes_lidos: int,
) -> tuple[str, str]:
    if status_http not in {200, 206}:
        return (
            "erro",
            f"status_http_inesperado:{status_http}",
        )

    if bytes_lidos == 0:
        return "erro", "resposta_sem_conteudo"

    if assinatura == "html":
        return (
            "erro",
            "html_retornado_no_lugar_do_arquivo",
        )

    extensao = extensao.lower()

    if extensao == ".pdf":
        if assinatura == "pdf":
            return "ok", "assinatura_pdf_confirmada"

        return (
            "alerta",
            f"assinatura_pdf_nao_confirmada:{assinatura}",
        )

    if extensao == ".docx":
        if assinatura == "zip_container":
            return (
                "ok",
                "assinatura_openxml_confirmada",
            )

        return (
            "alerta",
            f"assinatura_docx_nao_confirmada:{assinatura}",
        )

    if extensao == ".zip":
        if assinatura == "zip_container":
            return "ok", "assinatura_zip_confirmada"

        return (
            "alerta",
            f"assinatura_zip_nao_confirmada:{assinatura}",
        )

    if extensao == ".csv":
        if assinatura in {
            "texto_ou_csv",
            "texto_utf16",
        }:
            return "ok", "conteudo_textual_confirmado"

        return (
            "alerta",
            f"assinatura_csv_nao_confirmada:{assinatura}",
        )

    return (
        "alerta",
        f"extensao_sem_regra_especifica:{extensao}",
    )


def testar_url(
    row: dict[str, str],
    contexto_ssl: ssl.SSLContext | None,
) -> dict[str, str]:
    url = limpar(row.get("url_recurso"))
    extensao = limpar(row.get("extensao_url")).lower()

    ultimo_erro = ""

    for tentativa in range(1, TENTATIVAS + 1):
        inicio = time.perf_counter()

        try:
            requisicao = Request(
                url,
                headers={
                    "User-Agent": (
                        "israelthesheep-anp-preflight/0.1 "
                        "(dados-publicos)"
                    ),
                    "Accept": "*/*",
                    "Range": f"bytes=0-{BYTES_TESTE - 1}",
                    "Connection": "close",
                },
            )

            with urlopen(
                requisicao,
                timeout=TIMEOUT,
                context=contexto_ssl,
            ) as resposta:
                status_http = int(
                    getattr(
                        resposta,
                        "status",
                        200,
                    )
                )

                url_final = resposta.geturl()

                content_type = limpar(
                    resposta.headers.get(
                        "content-type",
                        "",
                    )
                )

                content_length = limpar(
                    resposta.headers.get(
                        "content-length",
                        "",
                    )
                )

                content_range = limpar(
                    resposta.headers.get(
                        "content-range",
                        "",
                    )
                )

                content_disposition = limpar(
                    resposta.headers.get(
                        "content-disposition",
                        "",
                    )
                )

                conteudo = resposta.read(BYTES_TESTE)

            duracao_ms = round(
                (time.perf_counter() - inicio) * 1000
            )

            assinatura = detectar_assinatura(conteudo)

            resultado, detalhe = validar_formato(
                extensao=extensao,
                assinatura=assinatura,
                status_http=status_http,
                bytes_lidos=len(conteudo),
            )

            return {
                "id_recurso": limpar(
                    row.get("id_recurso")
                ),
                "ano_anuario": limpar(
                    row.get("ano_anuario")
                ),
                "secao_numero": limpar(
                    row.get("secao_numero_curado")
                ),
                "tipo_recurso": limpar(
                    row.get("tipo_recurso_final")
                ),
                "codigo_recurso": limpar(
                    row.get("codigo_recurso_curado")
                ),
                "extensao_esperada": extensao,
                "url_original": url,
                "url_final": url_final,
                "status_http": str(status_http),
                "content_type": content_type,
                "content_length": content_length,
                "content_range": content_range,
                "content_disposition": content_disposition,
                "bytes_lidos": str(len(conteudo)),
                "assinatura_detectada": assinatura,
                "resultado_preflight": resultado,
                "detalhe_preflight": detalhe,
                "tentativa_utilizada": str(tentativa),
                "duracao_ms": str(duracao_ms),
                "data_teste_utc": agora_utc(),
            }

        except HTTPError as exc:
            ultimo_erro = (
                f"HTTPError {exc.code}: {exc.reason}"
            )

        except URLError as exc:
            ultimo_erro = f"URLError: {exc.reason}"

        except TimeoutError as exc:
            ultimo_erro = f"TimeoutError: {exc}"

        except Exception as exc:
            ultimo_erro = (
                f"{type(exc).__name__}: {exc}"
            )

        if tentativa < TENTATIVAS:
            time.sleep(1)

    return {
        "id_recurso": limpar(row.get("id_recurso")),
        "ano_anuario": limpar(row.get("ano_anuario")),
        "secao_numero": limpar(
            row.get("secao_numero_curado")
        ),
        "tipo_recurso": limpar(
            row.get("tipo_recurso_final")
        ),
        "codigo_recurso": limpar(
            row.get("codigo_recurso_curado")
        ),
        "extensao_esperada": extensao,
        "url_original": url,
        "url_final": "",
        "status_http": "",
        "content_type": "",
        "content_length": "",
        "content_range": "",
        "content_disposition": "",
        "bytes_lidos": "0",
        "assinatura_detectada": "",
        "resultado_preflight": "erro",
        "detalhe_preflight": ultimo_erro,
        "tentativa_utilizada": str(TENTATIVAS),
        "duracao_ms": "",
        "data_teste_utc": agora_utc(),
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

    print(f"[INFO] BASE: {BASE}")
    print(f"[INFO] Entrada: {ARQ_ENTRADA}")

    if not ARQ_ENTRADA.exists():
        print("[ERRO] Catalogo final nao encontrado.")
        return

    registros = ler_csv(ARQ_ENTRADA)
    amostra = selecionar_amostra(registros)

    print(
        f"[INFO] Registros no catalogo final: "
        f"{len(registros)}"
    )
    print(
        f"[INFO] Registros selecionados para amostra: "
        f"{len(amostra)}"
    )

    contexto_ssl = criar_contexto_ssl()

    resultados: list[dict[str, str]] = []

    for indice, row in enumerate(
        amostra,
        start=1,
    ):
        print(
            f"[TESTE {indice}/{len(amostra)}] "
            f"ano={row.get('ano_anuario')} | "
            f"tipo={row.get('tipo_recurso_final')} | "
            f"ext={row.get('extensao_url')} | "
            f"codigo={row.get('codigo_recurso_curado')}"
        )

        resultado = testar_url(
            row,
            contexto_ssl,
        )

        resultados.append(resultado)

        print(
            f"  -> {resultado['resultado_preflight']} | "
            f"HTTP={resultado['status_http'] or '-'} | "
            f"assinatura="
            f"{resultado['assinatura_detectada'] or '-'}"
        )

        time.sleep(0.15)

    campos = [
        "id_recurso",
        "ano_anuario",
        "secao_numero",
        "tipo_recurso",
        "codigo_recurso",
        "extensao_esperada",
        "url_original",
        "url_final",
        "status_http",
        "content_type",
        "content_length",
        "content_range",
        "content_disposition",
        "bytes_lidos",
        "assinatura_detectada",
        "resultado_preflight",
        "detalhe_preflight",
        "tentativa_utilizada",
        "duracao_ms",
        "data_teste_utc",
    ]

    escrever_csv(
        ARQ_AMOSTRA,
        resultados,
        campos,
    )

    por_resultado = Counter(
        row["resultado_preflight"]
        for row in resultados
    )

    por_ano = Counter(
        (
            row["ano_anuario"],
            row["resultado_preflight"],
        )
        for row in resultados
    )

    por_tipo = Counter(
        (
            row["tipo_recurso"],
            row["resultado_preflight"],
        )
        for row in resultados
    )

    por_extensao = Counter(
        (
            row["extensao_esperada"],
            row["resultado_preflight"],
        )
        for row in resultados
    )

    problemas = [
        row
        for row in resultados
        if row["resultado_preflight"] != "ok"
    ]

    linhas = []
    linhas.append(
        "# Preflight Piloto — Arquivos ANP"
    )
    linhas.append("")
    linhas.append(
        f"Data da execução UTC: {agora_utc()}"
    )
    linhas.append("")
    linhas.append("## Totais")
    linhas.append("")
    linhas.append(
        f"- Recursos no catálogo final: {len(registros)}"
    )
    linhas.append(
        f"- Recursos testados na amostra: {len(resultados)}"
    )
    linhas.append(
        f"- OK: {por_resultado.get('ok', 0)}"
    )
    linhas.append(
        f"- Alertas: {por_resultado.get('alerta', 0)}"
    )
    linhas.append(
        f"- Erros: {por_resultado.get('erro', 0)}"
    )
    linhas.append("")
    linhas.append("## Resultado por ano")
    linhas.append("")

    for (ano, resultado), qtd in sorted(
        por_ano.items(),
        reverse=True,
    ):
        linhas.append(
            f"- {ano} | {resultado}: {qtd}"
        )

    linhas.append("")
    linhas.append("## Resultado por tipo")
    linhas.append("")

    for (tipo, resultado), qtd in sorted(
        por_tipo.items()
    ):
        linhas.append(
            f"- {tipo} | {resultado}: {qtd}"
        )

    linhas.append("")
    linhas.append("## Resultado por extensão")
    linhas.append("")

    for (extensao, resultado), qtd in sorted(
        por_extensao.items()
    ):
        linhas.append(
            f"- {extensao} | {resultado}: {qtd}"
        )

    linhas.append("")
    linhas.append("## Problemas encontrados")
    linhas.append("")

    if not problemas:
        linhas.append(
            "- Nenhum alerta ou erro na amostra."
        )
    else:
        for row in problemas:
            linhas.append(
                f"- {row['ano_anuario']} | "
                f"{row['tipo_recurso']} | "
                f"{row['codigo_recurso']} | "
                f"{row['resultado_preflight']} | "
                f"{row['detalhe_preflight']}"
            )

    linhas.append("")
    linhas.append("## Observação")
    linhas.append("")
    linhas.append(
        "O teste usa requisição parcial e lê somente os "
        "primeiros bytes dos recursos. Nenhum arquivo final "
        "é armazenado nesta etapa."
    )
    linhas.append("")

    ARQ_RESUMO.write_text(
        "\n".join(linhas),
        encoding="utf-8",
    )

    with ARQ_LOG.open(
        "a",
        encoding="utf-8",
    ) as arquivo:
        arquivo.write(
            f"{agora_utc()} | "
            f"amostra={len(resultados)} | "
            f"ok={por_resultado.get('ok', 0)} | "
            f"alertas={por_resultado.get('alerta', 0)} | "
            f"erros={por_resultado.get('erro', 0)}\n"
        )

    print()
    print("[OK] Preflight piloto concluido.")
    print(f"[OK] Amostra testada: {len(resultados)}")
    print(f"[OK] Resultados OK: {por_resultado.get('ok', 0)}")
    print(
        f"[OK] Alertas: "
        f"{por_resultado.get('alerta', 0)}"
    )
    print(
        f"[OK] Erros: "
        f"{por_resultado.get('erro', 0)}"
    )
    print(f"[OK] CSV: {ARQ_AMOSTRA}")
    print(f"[OK] Resumo: {ARQ_RESUMO}")
    print(f"[OK] Log: {ARQ_LOG}")


if __name__ == "__main__":
    main()
