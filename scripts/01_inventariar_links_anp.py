from __future__ import annotations

import csv
import hashlib
import json
import os
import re
import ssl
from collections import Counter
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from typing import Optional
from urllib.error import HTTPError, URLError
from urllib.parse import urldefrag, urljoin, urlparse, unquote
from urllib.request import Request, urlopen


URL_PRINCIPAL = (
    "https://www.gov.br/anp/pt-br/centrais-de-conteudo/dados-abertos/"
    "anuario-estatistico-brasileiro-do-petroleo-gas-natural-e-biocombustiveis"
)

URL_ANO_MODELO = (
    "https://www.gov.br/anp/pt-br/centrais-de-conteudo/dados-abertos/anuario/"
    "anuario-estatistico-{ano}-dados-abertos"
)

ANOS_ESPERADOS = [2025, 2024, 2023, 2022, 2021, 2020, 2019, 2018]

BASE = Path(os.environ["ANP_BASE_DIR"]).expanduser().resolve()
CATALOGO_DIR = BASE / "30_datasets_tratados" / "anp_anuario_estatistico" / "catalogo"
LOG_DIR = BASE / "10_apps_publicaveis" / "app_anp_anuario_pipeline" / "logs"

ARQ_PAGINAS = CATALOGO_DIR / "anp_anuario_paginas_anos.csv"
ARQ_RECURSOS = CATALOGO_DIR / "anp_anuario_links_recursos.csv"
ARQ_RECURSOS_JSON = CATALOGO_DIR / "anp_anuario_links_recursos.json"
ARQ_RESUMO = CATALOGO_DIR / "anp_anuario_resumo_inventario.md"
ARQ_ERROS = CATALOGO_DIR / "anp_anuario_erros_inventario.csv"
ARQ_LOG = LOG_DIR / "bloco_01a_inventario_links_anp.log"

SECOES_NOMES = {
    "1": "Panorama Internacional",
    "2": "Indústria Nacional do Petróleo e do Gás Natural",
    "3": "Comercialização",
    "4": "Biocombustíveis",
    "5": "Rodadas de Licitações",
}

EXTENSOES_ARQUIVO = {
    ".csv", ".txt", ".json", ".xlsx", ".xls", ".ods", ".zip",
    ".pdf", ".doc", ".docx", ".xml", ".html"
}

EXTENSOES_DADOS = {
    ".csv", ".txt", ".json", ".xlsx", ".xls", ".ods", ".zip", ".xml"
}


def agora_utc_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def limpar_texto(valor: Optional[str]) -> str:
    if not valor:
        return ""
    valor = valor.replace("\xa0", " ")
    valor = re.sub(r"\s+", " ", valor)
    return valor.strip()


def sha1_curto(valor: str) -> str:
    return hashlib.sha1(valor.encode("utf-8")).hexdigest()[:16]


def criar_contexto_ssl() -> ssl.SSLContext | None:
    if os.environ.get("ANP_SSL_NO_VERIFY", "").strip() == "1":
        print("[AVISO] ANP_SSL_NO_VERIFY=1 ativo: verificacao SSL desabilitada somente nesta execucao.")
        return ssl._create_unverified_context()
    return None


def fetch_html(url: str) -> tuple[str, str, int, str]:
    req = Request(
        url,
        headers={
            "User-Agent": "israelthesheep-anp-inventario/0.2 (+dados-publicos)",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        },
    )

    contexto_ssl = criar_contexto_ssl()

    with urlopen(req, timeout=60, context=contexto_ssl) as resp:
        status = int(getattr(resp, "status", 200))
        final_url = resp.geturl()
        content_type = resp.headers.get("content-type", "")
        charset = resp.headers.get_content_charset() or "utf-8"
        bruto = resp.read()

    html = bruto.decode(charset, errors="replace")
    return html, final_url, status, content_type


def extrair_ano(texto: str) -> Optional[int]:
    achado = re.search(r"\b(20\d{2})\b", texto or "")
    if not achado:
        return None
    ano = int(achado.group(1))
    return ano if ano in ANOS_ESPERADOS else None


def extrair_nome_extensao(url: str) -> tuple[str, str]:
    caminho = urlparse(url).path
    nome = unquote(caminho.rstrip("/").split("/")[-1])
    if "." not in nome:
        return nome, ""
    ext = "." + nome.split(".")[-1].lower()
    return nome, ext


def extrair_codigo_tabela(texto: str) -> str:
    texto = limpar_texto(texto)
    achado = re.search(r"\b(Tabela|Quadro)\s+(\d+(?:\.\d+)?)\b", texto, flags=re.I)
    if not achado:
        return ""
    return f"{achado.group(1).title()} {achado.group(2)}"


def limpar_titulo_contexto(texto: str) -> str:
    texto = limpar_texto(texto)
    texto = re.sub(r"^[\s\-–—|:]+", "", texto)
    texto = re.sub(r"\s*\|\s*Voltar ao topo.*$", "", texto, flags=re.I)
    texto = re.sub(r"\s*\|\s*Voltar ao Topo.*$", "", texto, flags=re.I)
    return limpar_texto(texto)


def inferir_tipo_recurso(tipo_bloco: str, url: str, texto: str) -> str:
    url_lower = url.lower()
    texto_lower = texto.lower()
    _, ext = extrair_nome_extensao(url)

    if tipo_bloco == "metadados" or "metadad" in url_lower or "metadad" in texto_lower:
        return "metadados"

    if tipo_bloco == "dados_abertos":
        return "dataset"

    if ext in EXTENSOES_DADOS:
        return "dataset"

    if ext == ".pdf":
        return "documento_pdf"

    if ext in EXTENSOES_ARQUIVO:
        return "arquivo"

    return "link"


def parece_recurso(texto: str, url: str, tipo_bloco: str) -> bool:
    texto = limpar_texto(texto)
    _, ext = extrair_nome_extensao(url)

    if re.search(r"\b(Tabela|Quadro)\s+\d+(?:\.\d+)?\b", texto, flags=re.I):
        return True

    if tipo_bloco in {"metadados", "dados_abertos"} and ext in EXTENSOES_ARQUIVO:
        return True

    return False


class Link:
    def __init__(
        self,
        texto: str,
        url: str,
        titulo_contexto: str,
        secao_numero: str,
        secao_nome: str,
        tipo_bloco: str,
    ) -> None:
        self.texto = texto
        self.url = url
        self.titulo_contexto = titulo_contexto
        self.secao_numero = secao_numero
        self.secao_nome = secao_nome
        self.tipo_bloco = tipo_bloco


class ParserGovBr(HTMLParser):
    def __init__(self, base_url: str) -> None:
        super().__init__(convert_charrefs=True)
        self.base_url = base_url
        self.links: list[Link] = []
        self.titulo_partes: list[str] = []

        self._em_title = False
        self._em_link = False
        self._href_atual = ""
        self._texto_link_partes: list[str] = []

        self._secao_numero = ""
        self._secao_nome = ""
        self._tipo_bloco = ""
        self._pendente: Optional[dict[str, str]] = None

    def _flush_pendente(self) -> None:
        if not self._pendente:
            return

        self.links.append(
            Link(
                texto=limpar_texto(self._pendente.get("texto")),
                url=self._pendente.get("url", ""),
                titulo_contexto=limpar_titulo_contexto(self._pendente.get("titulo_contexto", "")),
                secao_numero=self._pendente.get("secao_numero", ""),
                secao_nome=self._pendente.get("secao_nome", ""),
                tipo_bloco=self._pendente.get("tipo_bloco", ""),
            )
        )
        self._pendente = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, Optional[str]]]) -> None:
        tag = tag.lower()

        if tag == "title":
            self._em_title = True

        if tag == "a":
            self._flush_pendente()
            attr = dict(attrs)
            href = limpar_texto(attr.get("href"))
            if href:
                self._em_link = True
                self._href_atual = urldefrag(urljoin(self.base_url, href))[0]
                self._texto_link_partes = []

    def handle_data(self, data: str) -> None:
        texto = limpar_texto(data)
        if not texto:
            return

        if self._em_title:
            self.titulo_partes.append(texto)

        if self._em_link:
            self._texto_link_partes.append(texto)
            return

        achado_secao = re.search(r"\bSeção\s+([1-5])\s*[–-]\s*([^|]+)", texto, flags=re.I)
        if achado_secao:
            self._flush_pendente()
            self._secao_numero = achado_secao.group(1)
            nome = limpar_titulo_contexto(achado_secao.group(2))
            self._secao_nome = nome or SECOES_NOMES.get(self._secao_numero, "")
            return

        if re.fullmatch(r"Metadados", texto, flags=re.I):
            self._flush_pendente()
            self._tipo_bloco = "metadados"
            return

        if re.fullmatch(r"Dados abertos", texto, flags=re.I):
            self._flush_pendente()
            self._tipo_bloco = "dados_abertos"
            return

        if self._pendente is not None:
            atual = self._pendente.get("titulo_contexto", "")
            self._pendente["titulo_contexto"] = limpar_texto(f"{atual} {texto}")

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()

        if tag == "title":
            self._em_title = False

        if tag == "a" and self._em_link:
            self._pendente = {
                "texto": limpar_texto(" ".join(self._texto_link_partes)),
                "url": self._href_atual,
                "titulo_contexto": "",
                "secao_numero": self._secao_numero,
                "secao_nome": self._secao_nome,
                "tipo_bloco": self._tipo_bloco,
            }

            self._em_link = False
            self._href_atual = ""
            self._texto_link_partes = []

    def close(self) -> None:
        super().close()
        self._flush_pendente()

    @property
    def titulo(self) -> str:
        return limpar_texto(" ".join(self.titulo_partes))


def parse_html(html: str, base_url: str) -> ParserGovBr:
    parser = ParserGovBr(base_url)
    parser.feed(html)
    parser.close()
    return parser


def descobrir_paginas_anuais(links: list[Link]) -> dict[int, str]:
    paginas: dict[int, str] = {}

    for link in links:
        combo = f"{link.texto} {link.url}"
        ano = extrair_ano(combo)
        if not ano:
            continue

        url_lower = link.url.lower()
        texto_lower = link.texto.lower()

        if (
            f"anuario-estatistico-{ano}-dados-abertos" in url_lower
            or "veja as tabelas do anuário estatístico" in texto_lower
            or "veja as tabelas do anuario estatistico" in texto_lower
        ):
            paginas[ano] = link.url

    for ano in ANOS_ESPERADOS:
        if ano not in paginas:
            paginas[ano] = URL_ANO_MODELO.format(ano=ano)

    return paginas


def escrever_csv(caminho: Path, registros: list[dict[str, str]], campos: list[str]) -> None:
    with caminho.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=campos, delimiter=";")
        writer.writeheader()
        writer.writerows(registros)


def montar_resumo(data_execucao: str, paginas: list[dict[str, str]], recursos: list[dict[str, str]], erros: list[dict[str, str]]) -> str:
    por_ano = Counter(r["ano_anuario"] for r in recursos)
    por_tipo = Counter(r["tipo_recurso_inferido"] for r in recursos)
    por_secao = Counter(
        f'{r.get("secao_numero") or "sem_secao"} - {r.get("secao_nome") or "sem_secao"}'
        for r in recursos
    )

    linhas: list[str] = []
    linhas.append("# Inventário de links — ANP Anuário Estatístico")
    linhas.append("")
    linhas.append(f"Data de execução UTC: {data_execucao}")
    linhas.append("")
    linhas.append("## Totais")
    linhas.append("")
    linhas.append(f"- Páginas anuais catalogadas: {len(paginas)}")
    linhas.append(f"- Recursos candidatos catalogados: {len(recursos)}")
    linhas.append(f"- Erros registrados: {len(erros)}")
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
    linhas.append("## Recursos por seção identificada")
    linhas.append("")

    for secao, qtd in sorted(por_secao.items()):
        linhas.append(f"- {secao}: {qtd}")

    linhas.append("")
    linhas.append("## Observação")
    linhas.append("")
    linhas.append("Este inventário acessa páginas HTML e cataloga links candidatos. Ele não baixa os arquivos finais de dados.")
    linhas.append("")

    return "\n".join(linhas)


def main() -> None:
    CATALOGO_DIR.mkdir(parents=True, exist_ok=True)
    LOG_DIR.mkdir(parents=True, exist_ok=True)

    data_execucao = agora_utc_iso()
    paginas_reg: list[dict[str, str]] = []
    recursos_reg: list[dict[str, str]] = []
    erros_reg: list[dict[str, str]] = []

    print(f"[INFO] Inicio do inventario: {data_execucao}")
    print(f"[INFO] URL principal: {URL_PRINCIPAL}")

    try:
        html_principal, url_final_principal, status_principal, content_type_principal = fetch_html(URL_PRINCIPAL)
        parser_principal = parse_html(html_principal, url_final_principal)
        paginas_anuais = descobrir_paginas_anuais(parser_principal.links)
    except Exception as exc:
        print(f"[ERRO] Falha ao acessar pagina principal: {type(exc).__name__}: {exc}")
        paginas_anuais = {}
        status_principal = ""
        content_type_principal = ""
        url_final_principal = URL_PRINCIPAL
        erros_reg.append({
            "momento": "pagina_principal",
            "ano_anuario": "",
            "url": URL_PRINCIPAL,
            "erro": f"{type(exc).__name__}: {exc}",
            "data_inventario_utc": data_execucao,
        })

    for ano in ANOS_ESPERADOS:
        url_ano = paginas_anuais.get(ano, URL_ANO_MODELO.format(ano=ano))
        print(f"[INFO] Lendo ano {ano}: {url_ano}")

        status_ano = ""
        content_type_ano = ""
        titulo_pagina = ""
        url_final_ano = url_ano
        erro_ano = ""
        qtd_links_extraidos = 0
        qtd_recursos = 0

        try:
            html_ano, url_final_ano, status_ano_int, content_type_ano = fetch_html(url_ano)
            status_ano = str(status_ano_int)
            parser_ano = parse_html(html_ano, url_final_ano)
            titulo_pagina = parser_ano.titulo
            qtd_links_extraidos = len(parser_ano.links)

            for link in parser_ano.links:
                if not parece_recurso(link.texto, link.url, link.tipo_bloco):
                    continue

                nome_arquivo_url, extensao_url = extrair_nome_extensao(link.url)
                codigo = extrair_codigo_tabela(link.texto)
                contexto_total = limpar_texto(f"{link.texto} {link.titulo_contexto}")
                tipo_recurso = inferir_tipo_recurso(link.tipo_bloco, link.url, contexto_total)

                recursos_reg.append({
                    "id_recurso": sha1_curto(f"{ano}|{link.tipo_bloco}|{link.url}|{link.texto}"),
                    "ano_anuario": str(ano),
                    "secao_numero": link.secao_numero,
                    "secao_nome": link.secao_nome,
                    "tipo_bloco_pagina": link.tipo_bloco,
                    "tipo_recurso_inferido": tipo_recurso,
                    "codigo_tabela_ou_quadro": codigo,
                    "rotulo_link": link.texto,
                    "titulo_recurso_contexto": link.titulo_contexto,
                    "url_pagina_ano": url_final_ano,
                    "url_recurso": link.url,
                    "nome_arquivo_url": nome_arquivo_url,
                    "extensao_url": extensao_url,
                    "data_inventario_utc": data_execucao,
                })
                qtd_recursos += 1

        except Exception as exc:
            erro_ano = f"{type(exc).__name__}: {exc}"
            print(f"[ERRO] Falha no ano {ano}: {erro_ano}")
            erros_reg.append({
                "momento": "pagina_anual",
                "ano_anuario": str(ano),
                "url": url_ano,
                "erro": erro_ano,
                "data_inventario_utc": data_execucao,
            })

        paginas_reg.append({
            "ano_anuario": str(ano),
            "url_pagina_original": url_ano,
            "url_pagina_final": url_final_ano,
            "titulo_pagina": titulo_pagina,
            "status_http": str(status_ano),
            "content_type": content_type_ano,
            "erro": erro_ano,
            "qtd_links_extraidos": str(qtd_links_extraidos),
            "qtd_recursos_catalogados": str(qtd_recursos),
            "data_inventario_utc": data_execucao,
            "url_principal": url_final_principal,
            "status_http_principal": str(status_principal),
            "content_type_principal": content_type_principal,
        })

    campos_paginas = [
        "ano_anuario",
        "url_pagina_original",
        "url_pagina_final",
        "titulo_pagina",
        "status_http",
        "content_type",
        "erro",
        "qtd_links_extraidos",
        "qtd_recursos_catalogados",
        "data_inventario_utc",
        "url_principal",
        "status_http_principal",
        "content_type_principal",
    ]

    campos_recursos = [
        "id_recurso",
        "ano_anuario",
        "secao_numero",
        "secao_nome",
        "tipo_bloco_pagina",
        "tipo_recurso_inferido",
        "codigo_tabela_ou_quadro",
        "rotulo_link",
        "titulo_recurso_contexto",
        "url_pagina_ano",
        "url_recurso",
        "nome_arquivo_url",
        "extensao_url",
        "data_inventario_utc",
    ]

    campos_erros = [
        "momento",
        "ano_anuario",
        "url",
        "erro",
        "data_inventario_utc",
    ]

    escrever_csv(ARQ_PAGINAS, paginas_reg, campos_paginas)
    escrever_csv(ARQ_RECURSOS, recursos_reg, campos_recursos)
    escrever_csv(ARQ_ERROS, erros_reg, campos_erros)

    with ARQ_RECURSOS_JSON.open("w", encoding="utf-8") as f:
        json.dump(recursos_reg, f, ensure_ascii=False, indent=2)

    ARQ_RESUMO.write_text(montar_resumo(data_execucao, paginas_reg, recursos_reg, erros_reg), encoding="utf-8")

    with ARQ_LOG.open("a", encoding="utf-8") as f:
        f.write(f"{data_execucao} | paginas={len(paginas_reg)} | recursos={len(recursos_reg)} | erros={len(erros_reg)}\n")

    print()
    print("[OK] Inventario finalizado.")
    print(f"[OK] Paginas catalogadas: {len(paginas_reg)}")
    print(f"[OK] Recursos catalogados: {len(recursos_reg)}")
    print(f"[OK] Erros registrados: {len(erros_reg)}")
    print(f"[OK] CSV paginas: {ARQ_PAGINAS}")
    print(f"[OK] CSV recursos: {ARQ_RECURSOS}")
    print(f"[OK] JSON recursos: {ARQ_RECURSOS_JSON}")
    print(f"[OK] CSV erros: {ARQ_ERROS}")
    print(f"[OK] Resumo: {ARQ_RESUMO}")
    print(f"[OK] Log: {ARQ_LOG}")


if __name__ == "__main__":
    main()
