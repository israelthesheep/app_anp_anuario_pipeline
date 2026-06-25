from __future__ import annotations

import csv
import os
import ssl
import time
from collections import Counter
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

ARQ_RESULTADO = (
    CATALOGO_DIR
    / "anp_anuario_preflight_docx_completo.csv"
)

ARQ_RESUMO = (
    CATALOGO_DIR
    / "anp_anuario_preflight_docx_resumo.md"
)

ARQ_LOG = (
    LOG_DIR
    / "bloco_01c_b_preflight_docx.log"
)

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
            "[AVISO] Verificacao SSL desabilitada "
            "somente nesta execucao."
        )
        return ssl._create_unverified_context()

    return None


def detectar_assinatura(conteudo: bytes) -> str:
    if not conteudo:
        return "vazio"

    conteudo_sem_espacos = conteudo.lstrip(
        b"\xef\xbb\xbf\xff\xfe \t\r\n"
    )

    inicio_lower = conteudo_sem_espacos[:1024].lower()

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

    if b"\x00" not in conteudo[:1024]:
        return "texto"

    return "binario_desconhecido"


def extensao_sugerida(
    assinatura: str,
    content_type: str,
) -> str:
    content_type_lower = content_type.lower()

    if (
        assinatura == "pdf"
        or "application/pdf" in content_type_lower
    ):
        return ".pdf"

    if assinatura == "zip_container":
        return ".docx"

    return ""


def avaliar(
    assinatura: str,
    content_type: str,
    status_http: int | None,
) -> tuple[str, str]:
    if status_http not in {200, 206}:
        return (
            "erro",
            f"status_http_inesperado:{status_http}",
        )

    if assinatura == "vazio":
        return "erro", "resposta_vazia"

    if assinatura == "html":
        return (
            "erro",
            "html_retornado_no_lugar_do_arquivo",
        )

    if assinatura == "pdf":
        return (
            "corrigir_extensao",
            "url_docx_entrega_pdf",
        )

    if assinatura == "zip_container":
        return (
            "ok_docx",
            "assinatura_openxml_confirmada",
        )

    return (
        "alerta",
        f"formato_nao_identificado:{assinatura}",
    )


def testar_recurso(
    row: dict[str, str],
    contexto_ssl: ssl.SSLContext | None,
) -> dict[str, str]:
    url = limpar(row.get("url_recurso"))
    ultimo_erro = ""

    for tentativa in range(1, TENTATIVAS + 1):
        inicio = time.perf_counter()

        try:
            requisicao = Request(
                url,
                headers={
                    "User-Agent": (
                        "israelthesheep-anp-docx-preflight/0.1"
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
                    getattr(resposta, "status", 200)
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

                conteudo = resposta.read(BYTES_TESTE)

            duracao_ms = round(
                (time.perf_counter() - inicio) * 1000
            )

            assinatura = detectar_assinatura(conteudo)

            resultado, detalhe = avaliar(
                assinatura=assinatura,
                content_type=content_type,
                status_http=status_http,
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
                "codigo_recurso": limpar(
                    row.get("codigo_recurso_curado")
                ),
                "url_original": url,
                "url_final": url_final,
                "extensao_url": limpar(
                    row.get("extensao_url")
                ),
                "content_type": content_type,
                "content_length": content_length,
                "content_range": content_range,
                "bytes_lidos": str(len(conteudo)),
                "assinatura_detectada": assinatura,
                "extensao_fisica_sugerida": (
                    extensao_sugerida(
                        assinatura,
                        content_type,
                    )
                ),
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
        "codigo_recurso": limpar(
            row.get("codigo_recurso_curado")
        ),
        "url_original": url,
        "url_final": "",
        "extensao_url": limpar(
            row.get("extensao_url")
        ),
        "content_type": "",
        "content_length": "",
        "content_range": "",
        "bytes_lidos": "0",
        "assinatura_detectada": "",
        "extensao_fisica_sugerida": "",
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

    catalogo = ler_csv(ARQ_ENTRADA)

    recursos_docx = [
        row
        for row in catalogo
        if limpar(row.get("extensao_url")).lower()
        == ".docx"
    ]

    print(
        f"[INFO] Registros no catalogo: {len(catalogo)}"
    )
    print(
        f"[INFO] Recursos .docx selecionados: "
        f"{len(recursos_docx)}"
    )

    contexto_ssl = criar_contexto_ssl()
    resultados: list[dict[str, str]] = []

    for indice, row in enumerate(
        recursos_docx,
        start=1,
    ):
        print(
            f"[TESTE {indice}/{len(recursos_docx)}] "
            f"ano={row.get('ano_anuario')} | "
            f"secao={row.get('secao_numero_curado')} | "
            f"codigo={row.get('codigo_recurso_curado')}"
        )

        resultado = testar_recurso(
            row,
            contexto_ssl,
        )

        resultados.append(resultado)

        print(
            f"  -> {resultado['resultado_preflight']} | "
            f"HTTP={resultado['content_type'] or '-'} | "
            f"assinatura="
            f"{resultado['assinatura_detectada'] or '-'} | "
            f"sugerida="
            f"{resultado['extensao_fisica_sugerida'] or '-'}"
        )

        time.sleep(0.10)

    campos = [
        "id_recurso",
        "ano_anuario",
        "secao_numero",
        "codigo_recurso",
        "url_original",
        "url_final",
        "extensao_url",
        "content_type",
        "content_length",
        "content_range",
        "bytes_lidos",
        "assinatura_detectada",
        "extensao_fisica_sugerida",
        "resultado_preflight",
        "detalhe_preflight",
        "tentativa_utilizada",
        "duracao_ms",
        "data_teste_utc",
    ]

    escrever_csv(
        ARQ_RESULTADO,
        resultados,
        campos,
    )

    por_resultado = Counter(
        row["resultado_preflight"]
        for row in resultados
    )

    por_assinatura = Counter(
        row["assinatura_detectada"]
        for row in resultados
    )

    por_content_type = Counter(
        row["content_type"]
        for row in resultados
    )

    por_ano_resultado = Counter(
        (
            row["ano_anuario"],
            row["resultado_preflight"],
        )
        for row in resultados
    )

    por_extensao_sugerida = Counter(
        row["extensao_fisica_sugerida"]
        or "sem_sugestao"
        for row in resultados
    )

    problemas = [
        row
        for row in resultados
        if row["resultado_preflight"]
        in {"erro", "alerta"}
    ]

    linhas = []
    linhas.append(
        "# Preflight Completo dos Recursos DOCX — ANP"
    )
    linhas.append("")
    linhas.append(
        f"Data da execução UTC: {agora_utc()}"
    )
    linhas.append("")
    linhas.append("## Totais")
    linhas.append("")
    linhas.append(
        f"- Recursos DOCX testados: {len(resultados)}"
    )
    linhas.append(
        f"- DOCX verdadeiros: "
        f"{por_resultado.get('ok_docx', 0)}"
    )
    linhas.append(
        f"- PDFs publicados com URL DOCX: "
        f"{por_resultado.get('corrigir_extensao', 0)}"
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
        por_ano_resultado.items(),
        reverse=True,
    ):
        linhas.append(
            f"- {ano} | {resultado}: {qtd}"
        )

    linhas.append("")
    linhas.append("## Assinaturas detectadas")
    linhas.append("")

    for assinatura, qtd in sorted(
        por_assinatura.items()
    ):
        linhas.append(
            f"- {assinatura or 'vazio'}: {qtd}"
        )

    linhas.append("")
    linhas.append("## Extensões físicas sugeridas")
    linhas.append("")

    for extensao, qtd in sorted(
        por_extensao_sugerida.items()
    ):
        linhas.append(f"- {extensao}: {qtd}")

    linhas.append("")
    linhas.append("## Content types")
    linhas.append("")

    for content_type, qtd in sorted(
        por_content_type.items()
    ):
        linhas.append(
            f"- {content_type or 'vazio'}: {qtd}"
        )

    linhas.append("")
    linhas.append("## Problemas")
    linhas.append("")

    if not problemas:
        linhas.append(
            "- Nenhum erro ou formato desconhecido."
        )
    else:
        for row in problemas:
            linhas.append(
                f"- {row['ano_anuario']} | "
                f"{row['codigo_recurso']} | "
                f"{row['resultado_preflight']} | "
                f"{row['detalhe_preflight']}"
            )

    linhas.append("")
    linhas.append("## Interpretação")
    linhas.append("")
    linhas.append(
        "A URL original e sua extensão declarada serão "
        "preservadas para fins de linhagem."
    )
    linhas.append(
        "A extensão física detectada será usada somente "
        "no nome do arquivo salvo localmente."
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
            f"testados={len(resultados)} | "
            f"docx={por_resultado.get('ok_docx', 0)} | "
            f"pdf_em_url_docx="
            f"{por_resultado.get('corrigir_extensao', 0)} | "
            f"alertas={por_resultado.get('alerta', 0)} | "
            f"erros={por_resultado.get('erro', 0)}\n"
        )

    print()
    print("[OK] Preflight DOCX concluido.")
    print(f"[OK] Testados: {len(resultados)}")
    print(
        f"[OK] DOCX verdadeiros: "
        f"{por_resultado.get('ok_docx', 0)}"
    )
    print(
        f"[OK] PDFs em URLs DOCX: "
        f"{por_resultado.get('corrigir_extensao', 0)}"
    )
    print(
        f"[OK] Alertas: "
        f"{por_resultado.get('alerta', 0)}"
    )
    print(
        f"[OK] Erros: "
        f"{por_resultado.get('erro', 0)}"
    )
    print(f"[OK] CSV: {ARQ_RESULTADO}")
    print(f"[OK] Resumo: {ARQ_RESUMO}")
    print(f"[OK] Log: {ARQ_LOG}")


if __name__ == "__main__":
    main()
