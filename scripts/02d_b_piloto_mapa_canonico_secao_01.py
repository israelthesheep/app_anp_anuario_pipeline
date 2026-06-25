from __future__ import annotations

import csv
import json
import os
import re
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path


BASE = Path(os.environ["ANP_BASE_DIR"]).expanduser().resolve()

DATASET_DIR = (
    BASE
    / "30_datasets_tratados"
    / "anp_anuario_estatistico"
)

CATALOGO_DIR = DATASET_DIR / "catalogo"

APP_DIR = (
    BASE
    / "10_apps_publicaveis"
    / "app_anp_anuario_pipeline"
)

LOG_DIR = APP_DIR / "logs"

ARQ_ESTRUTURA = (
    CATALOGO_DIR
    / "anp_anuario_estrutura_efetiva_arquivos.csv"
)

ARQ_MAPA = (
    CATALOGO_DIR
    / "anp_anuario_mapa_canonico_piloto_secao_01.csv"
)

ARQ_PERFIL = (
    CATALOGO_DIR
    / "anp_anuario_perfil_colunas_piloto_secao_01.csv"
)

ARQ_PENDENCIAS = (
    CATALOGO_DIR
    / "anp_anuario_pendencias_mapa_piloto_secao_01.csv"
)

ARQ_QA = (
    CATALOGO_DIR
    / "anp_anuario_qa_mapa_canonico_secao_01.md"
)

ARQ_LOG = (
    LOG_DIR
    / "bloco_02d_b_mapa_canonico_secao_01.log"
)

MARCADORES_AUSENCIA = {
    "",
    "-",
    "--",
    "...",
    "..",
    "n.d.",
    "nd",
    "n/a",
    "na",
    "s/d",
    "sd",
    "não disponível",
    "nao disponivel",
}

ESQUEMAS_CANONICOS = {
    "Tabela 1.1": {
        "colunas": [
            "bloco",
            "regiao_geografica",
            "pais",
            "reservas_provadas_petroleo",
            "ano",
        ],
        "medida": "reservas_provadas_petroleo",
        "unidade_candidata": "bilhoes_barris",
    },
    "Tabela 1.2": {
        "colunas": [
            "bloco",
            "regiao_geografica",
            "pais",
            "producao_petroleo",
            "ano",
        ],
        "medida": "producao_petroleo",
        "unidade_candidata": "mil_barris_dia",
    },
    "Tabela 1.3": {
        "colunas": [
            "regiao_geografica",
            "pais",
            "consumo_petroleo",
            "ano",
        ],
        "medida": "consumo_petroleo",
        "unidade_candidata": "mil_barris_dia",
    },
    "Tabela 1.4": {
        "colunas": [
            "regiao_geografica",
            "pais",
            "capacidade_refino",
            "ano",
        ],
        "medida": "capacidade_refino",
        "unidade_candidata": "mil_barris_dia",
    },
    "Tabela 1.5": {
        "colunas": [
            "tipo_petroleo",
            "preco_medio_spot_petroleo",
            "ano",
        ],
        "medida": "preco_medio_spot_petroleo",
        "unidade_candidata": "usd_barril",
    },
    "Tabela 1.6": {
        "colunas": [
            "bloco",
            "regiao_geografica",
            "pais",
            "reservas_provadas_gas_natural",
            "ano",
        ],
        "medida": "reservas_provadas_gas_natural",
        "unidade_candidata": "trilhoes_m3",
    },
    "Tabela 1.7": {
        "colunas": [
            "bloco",
            "regiao_geografica",
            "pais",
            "producao_gas_natural",
            "ano",
        ],
        "medida": "producao_gas_natural",
        "unidade_candidata": "bilhoes_m3",
    },
    "Tabela 1.8": {
        "colunas": [
            "regiao_geografica",
            "pais",
            "consumo_gas_natural",
            "ano",
        ],
        "medida": "consumo_gas_natural",
        "unidade_candidata": "bilhoes_m3",
    },
}


def agora_utc() -> str:
    return (
        datetime.now(timezone.utc)
        .replace(microsecond=0)
        .isoformat()
    )


def limpar(valor: str | None) -> str:
    if valor is None:
        return ""

    return re.sub(
        r"\s+",
        " ",
        str(valor).replace("\xa0", " "),
    ).strip()


def inteiro(valor: str | None) -> int:
    texto = limpar(valor)

    return int(texto) if texto.isdigit() else 0


def ler_csv(
    caminho: Path,
) -> list[dict[str, str]]:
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


def escrever_csv_atomico(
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


def carregar_lista_json(
    valor: str,
) -> list[str]:
    try:
        resultado = json.loads(valor)

        if isinstance(resultado, list):
            return [
                limpar(item)
                for item in resultado
            ]

    except Exception:
        pass

    return []


def eh_ausente(valor: str) -> bool:
    return (
        limpar(valor).casefold()
        in MARCADORES_AUSENCIA
    )


def eh_ano(valor: str) -> bool:
    texto = limpar(valor)

    if not re.fullmatch(
        r"\d{4}",
        texto,
    ):
        return False

    numero = int(texto)

    return 1900 <= numero <= 2100


def eh_numero(valor: str) -> bool:
    texto = limpar(valor)

    if eh_ausente(texto):
        return False

    texto = texto.replace(
        "R$",
        "",
    ).replace(
        "US$",
        "",
    ).replace(
        "%",
        "",
    )

    texto = texto.replace(
        " ",
        "",
    )

    texto = texto.strip("<>")

    negativo = (
        texto.startswith("(")
        and texto.endswith(")")
    )

    if negativo:
        texto = texto[1:-1]

    if "," in texto and "." in texto:
        if texto.rfind(",") > texto.rfind("."):
            texto = texto.replace(".", "")
            texto = texto.replace(",", ".")
        else:
            texto = texto.replace(",", "")

    elif "," in texto:
        texto = texto.replace(",", ".")

    return bool(
        re.fullmatch(
            r"[-+]?\d+(?:\.\d+)?",
            texto,
        )
    )


def percentual(
    numerador: int,
    denominador: int,
) -> float:
    if denominador == 0:
        return 0.0

    return numerador / denominador


def corresponde_dimensao(
    nome: str,
    canonica: str,
) -> bool:
    nome = limpar(nome).casefold()

    if canonica == "bloco":
        return "bloco" in nome

    if canonica == "regiao_geografica":
        return "regiao" in nome

    if canonica == "pais":
        return "pais" in nome

    if canonica == "tipo_petroleo":
        return (
            "tipo" in nome
            and "petroleo" in nome
        )

    return False


def perfilar_arquivo(
    row: dict[str, str],
) -> tuple[
    list[dict[str, str]],
    list[list[str]],
]:
    caminho = (
        DATASET_DIR
        / Path(
            limpar(
                row.get("caminho_relativo")
            )
        )
    )

    encoding = limpar(
        row.get("encoding_detectado")
    )

    cabecalho_original = carregar_lista_json(
        row.get(
            "cabecalho_efetivo_original_json",
            "",
        )
    )

    cabecalho_normalizado = carregar_lista_json(
        row.get(
            "cabecalho_efetivo_normalizado_json",
            "",
        )
    )

    qtd_colunas = len(
        cabecalho_normalizado
    )

    valores_colunas = [
        []
        for _ in range(qtd_colunas)
    ]

    linhas_dados = []

    with caminho.open(
        "r",
        encoding=encoding,
        errors="strict",
        newline="",
    ) as arquivo:
        reader = csv.reader(
            arquivo,
            delimiter=";",
        )

        next(reader, None)

        for linha in reader:
            if not linha:
                continue

            linha_efetiva = [
                linha[indice]
                if indice < len(linha)
                else ""
                for indice in range(qtd_colunas)
            ]

            if all(
                eh_ausente(valor)
                for valor in linha_efetiva
            ):
                continue

            linhas_dados.append(
                linha_efetiva
            )

            for indice, valor in enumerate(
                linha_efetiva
            ):
                valores_colunas[
                    indice
                ].append(valor)

    perfis = []

    for indice in range(qtd_colunas):
        valores = valores_colunas[
            indice
        ]

        substantivos = [
            valor
            for valor in valores
            if not eh_ausente(valor)
        ]

        qtd_substantivos = len(
            substantivos
        )

        qtd_anos = sum(
            1
            for valor in substantivos
            if eh_ano(valor)
        )

        qtd_numericos = sum(
            1
            for valor in substantivos
            if eh_numero(valor)
        )

        amostras = []

        for valor in substantivos:
            valor_limpo = limpar(valor)

            if valor_limpo not in amostras:
                amostras.append(
                    valor_limpo
                )

            if len(amostras) >= 5:
                break

        perfis.append({
            "posicao_coluna": str(
                indice + 1
            ),
            "nome_original": (
                cabecalho_original[indice]
            ),
            "nome_normalizado": (
                cabecalho_normalizado[indice]
            ),
            "qtd_linhas": str(
                len(valores)
            ),
            "qtd_valores_substantivos": str(
                qtd_substantivos
            ),
            "qtd_valores_ano": str(
                qtd_anos
            ),
            "percentual_ano": (
                f"{percentual(
                    qtd_anos,
                    qtd_substantivos,
                ):.4f}"
            ),
            "qtd_valores_numericos": str(
                qtd_numericos
            ),
            "percentual_numerico": (
                f"{percentual(
                    qtd_numericos,
                    qtd_substantivos,
                ):.4f}"
            ),
            "qtd_valores_distintos": str(
                len(set(substantivos))
            ),
            "amostras_json": json.dumps(
                amostras,
                ensure_ascii=False,
            ),
        })

    return perfis, linhas_dados


def mapear_arquivo(
    row: dict[str, str],
    perfis: list[dict[str, str]],
) -> tuple[
    list[dict[str, str]],
    list[dict[str, str]],
    dict[str, str],
]:
    codigo = limpar(
        row.get("codigo_recurso")
    )

    esquema = ESQUEMAS_CANONICOS[
        codigo
    ]

    canonicas = esquema["colunas"]
    medida = esquema["medida"]

    atribuicoes: dict[int, tuple[str, str, str]] = {}
    pendencias = []

    dimensoes = [
        coluna
        for coluna in canonicas
        if coluna not in {
            "ano",
            medida,
        }
    ]

    for dimensao in dimensoes:
        candidatos = [
            indice
            for indice, perfil in enumerate(
                perfis
            )
            if corresponde_dimensao(
                perfil["nome_normalizado"],
                dimensao,
            )
        ]

        if len(candidatos) == 1:
            atribuicoes[
                candidatos[0]
            ] = (
                dimensao,
                "cabecalho_semantico",
                "alta",
            )
        else:
            pendencias.append({
                "tipo_pendencia": (
                    "dimensao_ambigua"
                ),
                "coluna_canonica": (
                    dimensao
                ),
                "detalhe": (
                    f"candidatos={candidatos}"
                ),
            })

    livres = [
        indice
        for indice in range(len(perfis))
        if indice not in atribuicoes
    ]

    candidatos_ano = sorted(
        livres,
        key=lambda indice: float(
            perfis[indice][
                "percentual_ano"
            ]
        ),
        reverse=True,
    )

    if candidatos_ano:
        indice_ano = candidatos_ano[0]
        percentual_ano = float(
            perfis[indice_ano][
                "percentual_ano"
            ]
        )

        if percentual_ano >= 0.80:
            atribuicoes[
                indice_ano
            ] = (
                "ano",
                "perfil_valores_ano",
                (
                    "alta"
                    if percentual_ano >= 0.95
                    else "media"
                ),
            )
        else:
            pendencias.append({
                "tipo_pendencia": (
                    "ano_nao_identificado"
                ),
                "coluna_canonica": "ano",
                "detalhe": (
                    f"maior_percentual="
                    f"{percentual_ano:.4f}"
                ),
            })

    livres = [
        indice
        for indice in range(len(perfis))
        if indice not in atribuicoes
    ]

    if len(livres) == 1:
        indice_medida = livres[0]

        percentual_numerico = float(
            perfis[indice_medida][
                "percentual_numerico"
            ]
        )

        atribuicoes[
            indice_medida
        ] = (
            medida,
            "coluna_restante_mais_perfil",
            (
                "alta"
                if percentual_numerico >= 0.90
                else "media"
            ),
        )

    elif len(livres) > 1:
        candidatos_medida = sorted(
            livres,
            key=lambda indice: float(
                perfis[indice][
                    "percentual_numerico"
                ]
            ),
            reverse=True,
        )

        melhor = candidatos_medida[0]

        melhor_percentual = float(
            perfis[melhor][
                "percentual_numerico"
            ]
        )

        segundo_percentual = (
            float(
                perfis[
                    candidatos_medida[1]
                ]["percentual_numerico"]
            )
            if len(candidatos_medida) > 1
            else 0.0
        )

        if (
            melhor_percentual >= 0.70
            and (
                melhor_percentual
                - segundo_percentual
            )
            >= 0.20
        ):
            atribuicoes[
                melhor
            ] = (
                medida,
                "perfil_numerico",
                (
                    "alta"
                    if melhor_percentual >= 0.90
                    else "media"
                ),
            )
        else:
            pendencias.append({
                "tipo_pendencia": (
                    "medida_ambigua"
                ),
                "coluna_canonica": medida,
                "detalhe": (
                    f"livres={livres};"
                    f"melhor={melhor_percentual:.4f};"
                    f"segundo={segundo_percentual:.4f}"
                ),
            })

    livres_finais = [
        indice
        for indice in range(len(perfis))
        if indice not in atribuicoes
    ]

    if livres_finais:
        pendencias.append({
            "tipo_pendencia": (
                "colunas_nao_mapeadas"
            ),
            "coluna_canonica": "",
            "detalhe": (
                f"posicoes="
                f"{[item + 1 for item in livres_finais]}"
            ),
        })

    mapa = []

    for indice, perfil in enumerate(
        perfis
    ):
        atribuicao = atribuicoes.get(
            indice
        )

        if atribuicao:
            canonica, metodo, confianca = (
                atribuicao
            )

            status = "mapeado"
        else:
            canonica = ""
            metodo = ""
            confianca = ""
            status = "pendente"

        mapa.append({
            "id_recurso": limpar(
                row.get("id_recurso")
            ),
            "id_serie": limpar(
                row.get("id_serie")
            ),
            "ano_anuario": limpar(
                row.get("ano_anuario")
            ),
            "secao_numero": limpar(
                row.get("secao_numero")
            ),
            "codigo_recurso": codigo,
            "caminho_relativo": limpar(
                row.get("caminho_relativo")
            ),
            "posicao_origem": perfil[
                "posicao_coluna"
            ],
            "nome_origem_original": perfil[
                "nome_original"
            ],
            "nome_origem_normalizado": perfil[
                "nome_normalizado"
            ],
            "nome_canonico_candidato": (
                canonica
            ),
            "papel_canonico": (
                "medida"
                if canonica == medida
                else (
                    "tempo"
                    if canonica == "ano"
                    else "dimensao"
                )
                if canonica
                else ""
            ),
            "unidade_candidata": (
                esquema[
                    "unidade_candidata"
                ]
                if canonica == medida
                else ""
            ),
            "metodo_mapeamento": metodo,
            "confianca_mapeamento": (
                confianca
            ),
            "percentual_ano": perfil[
                "percentual_ano"
            ],
            "percentual_numerico": perfil[
                "percentual_numerico"
            ],
            "amostras_json": perfil[
                "amostras_json"
            ],
            "status_mapeamento": status,
            "data_mapeamento_utc": (
                agora_utc()
            ),
        })

    sequencia_mapeada = [
        atribuicoes[indice][0]
        for indice in sorted(
            atribuicoes
        )
    ]

    ordem_diferente = (
        sequencia_mapeada != canonicas
    )

    nomes_mapeados = [
        item[
            "nome_canonico_candidato"
        ]
        for item in mapa
        if item[
            "status_mapeamento"
        ]
        == "mapeado"
    ]

    completo = (
        not pendencias
        and Counter(nomes_mapeados)
        == Counter(canonicas)
        and len(nomes_mapeados)
        == len(canonicas)
    )

    resumo_arquivo = {
        "id_recurso": limpar(
            row.get("id_recurso")
        ),
        "codigo_recurso": codigo,
        "ano_anuario": limpar(
            row.get("ano_anuario")
        ),
        "qtd_colunas_esperadas": str(
            len(canonicas)
        ),
        "qtd_colunas_mapeadas": str(
            len(nomes_mapeados)
        ),
        "fl_ordem_origem_diferente_canonica": (
            "1"
            if ordem_diferente
            else "0"
        ),
        "status_arquivo": (
            "aprovado"
            if completo
            else "revisar"
        ),
    }

    return mapa, pendencias, resumo_arquivo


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

    if not ARQ_ESTRUTURA.exists():
        print(
            "[ERRO] Estrutura efetiva não encontrada."
        )
        return

    estrutura = ler_csv(
        ARQ_ESTRUTURA
    )

    arquivos_secao_1 = [
        row
        for row in estrutura
        if limpar(
            row.get("secao_numero")
        )
        == "1"
    ]

    arquivos_secao_1.sort(
        key=lambda row: (
            limpar(
                row.get("codigo_recurso")
            ),
            inteiro(
                row.get("ano_anuario")
            ),
        )
    )

    mapa_total = []
    perfil_total = []
    pendencias_total = []
    resumos_arquivos = []

    for indice, row in enumerate(
        arquivos_secao_1,
        start=1,
    ):
        codigo = limpar(
            row.get("codigo_recurso")
        )

        if codigo not in ESQUEMAS_CANONICOS:
            pendencias_total.append({
                "id_recurso": limpar(
                    row.get("id_recurso")
                ),
                "codigo_recurso": codigo,
                "ano_anuario": limpar(
                    row.get("ano_anuario")
                ),
                "tipo_pendencia": (
                    "serie_sem_esquema_canonico"
                ),
                "coluna_canonica": "",
                "detalhe": "",
            })
            continue

        perfis, _ = perfilar_arquivo(
            row
        )

        for perfil in perfis:
            perfil_total.append({
                "id_recurso": limpar(
                    row.get("id_recurso")
                ),
                "id_serie": limpar(
                    row.get("id_serie")
                ),
                "ano_anuario": limpar(
                    row.get("ano_anuario")
                ),
                "codigo_recurso": codigo,
                "caminho_relativo": limpar(
                    row.get("caminho_relativo")
                ),
                **perfil,
            })

        mapa, pendencias, resumo = (
            mapear_arquivo(
                row,
                perfis,
            )
        )

        mapa_total.extend(
            mapa
        )

        resumos_arquivos.append(
            resumo
        )

        for pendencia in pendencias:
            pendencias_total.append({
                "id_recurso": limpar(
                    row.get("id_recurso")
                ),
                "codigo_recurso": codigo,
                "ano_anuario": limpar(
                    row.get("ano_anuario")
                ),
                **pendencia,
            })

        if (
            indice == 1
            or indice % 8 == 0
            or resumo[
                "status_arquivo"
            ]
            != "aprovado"
        ):
            print(
                f"[PROGRESSO] "
                f"{indice}/{len(arquivos_secao_1)} | "
                f"{codigo} | "
                f"ano={resumo['ano_anuario']} | "
                f"status={resumo['status_arquivo']}"
            )

    campos_mapa = [
        "id_recurso",
        "id_serie",
        "ano_anuario",
        "secao_numero",
        "codigo_recurso",
        "caminho_relativo",
        "posicao_origem",
        "nome_origem_original",
        "nome_origem_normalizado",
        "nome_canonico_candidato",
        "papel_canonico",
        "unidade_candidata",
        "metodo_mapeamento",
        "confianca_mapeamento",
        "percentual_ano",
        "percentual_numerico",
        "amostras_json",
        "status_mapeamento",
        "data_mapeamento_utc",
    ]

    campos_perfil = [
        "id_recurso",
        "id_serie",
        "ano_anuario",
        "codigo_recurso",
        "caminho_relativo",
        "posicao_coluna",
        "nome_original",
        "nome_normalizado",
        "qtd_linhas",
        "qtd_valores_substantivos",
        "qtd_valores_ano",
        "percentual_ano",
        "qtd_valores_numericos",
        "percentual_numerico",
        "qtd_valores_distintos",
        "amostras_json",
    ]

    campos_pendencias = [
        "id_recurso",
        "codigo_recurso",
        "ano_anuario",
        "tipo_pendencia",
        "coluna_canonica",
        "detalhe",
    ]

    escrever_csv_atomico(
        ARQ_MAPA,
        mapa_total,
        campos_mapa,
    )

    escrever_csv_atomico(
        ARQ_PERFIL,
        perfil_total,
        campos_perfil,
    )

    escrever_csv_atomico(
        ARQ_PENDENCIAS,
        pendencias_total,
        campos_pendencias,
    )

    arquivos_aprovados = sum(
        1
        for row in resumos_arquivos
        if row["status_arquivo"]
        == "aprovado"
    )

    arquivos_reordenados = sum(
        1
        for row in resumos_arquivos
        if row[
            "fl_ordem_origem_diferente_canonica"
        ]
        == "1"
    )

    por_codigo_reordenado = Counter(
        row["codigo_recurso"]
        for row in resumos_arquivos
        if row[
            "fl_ordem_origem_diferente_canonica"
        ]
        == "1"
    )

    status = (
        "APROVADO_PARA_REVISAO_SEMANTICA"
        if (
            len(arquivos_secao_1) == 64
            and len(mapa_total) == 280
            and arquivos_aprovados == 64
            and len(pendencias_total) == 0
        )
        else "REVISAR"
    )

    linhas = []
    linhas.append(
        "# Piloto do Mapa Canônico — Seção 1"
    )
    linhas.append("")
    linhas.append(
        f"Data da execução UTC: {agora_utc()}"
    )
    linhas.append("")
    linhas.append(
        f"Status: **{status}**"
    )
    linhas.append("")
    linhas.append("## Totais")
    linhas.append("")
    linhas.append(
        f"- Arquivos esperados: 64"
    )
    linhas.append(
        f"- Arquivos analisados: "
        f"{len(arquivos_secao_1)}"
    )
    linhas.append(
        f"- Arquivos aprovados: "
        f"{arquivos_aprovados}"
    )
    linhas.append(
        f"- Colunas mapeadas: "
        f"{len(mapa_total)}"
    )
    linhas.append(
        f"- Pendências: "
        f"{len(pendencias_total)}"
    )
    linhas.append(
        f"- Arquivos com ordem diferente "
        f"do esquema canônico: "
        f"{arquivos_reordenados}"
    )
    linhas.append("")
    linhas.append(
        "## Reordenações por série"
    )
    linhas.append("")

    if por_codigo_reordenado:
        for codigo, qtd in sorted(
            por_codigo_reordenado.items()
        ):
            linhas.append(
                f"- {codigo}: {qtd}"
            )
    else:
        linhas.append(
            "- Nenhuma reordenação detectada."
        )

    linhas.append("")
    linhas.append(
        "## Esquemas canônicos candidatos"
    )
    linhas.append("")

    for codigo, esquema in ESQUEMAS_CANONICOS.items():
        linhas.append(
            f"- {codigo}: "
            f"{', '.join(esquema['colunas'])}"
        )

    linhas.append("")
    linhas.append("## Regra")
    linhas.append("")
    linhas.append(
        "O mapeamento combina o nome do cabeçalho "
        "com o perfil real dos valores."
    )
    linhas.append(
        "A coluna de ano é identificada pelos valores "
        "de quatro dígitos, e a medida é identificada "
        "pelo conteúdo numérico após o mapeamento "
        "das dimensões."
    )
    linhas.append(
        "Os nomes e unidades ainda são candidatos "
        "e deverão ser confirmados semanticamente "
        "antes da geração da camada tratada."
    )
    linhas.append(
        "Nenhum arquivo bruto ou tratado foi alterado."
    )
    linhas.append("")

    ARQ_QA.write_text(
        "\n".join(linhas),
        encoding="utf-8",
    )

    with ARQ_LOG.open(
        "a",
        encoding="utf-8",
    ) as arquivo:
        arquivo.write(
            f"{agora_utc()} | "
            f"arquivos={len(arquivos_secao_1)} | "
            f"aprovados={arquivos_aprovados} | "
            f"colunas={len(mapa_total)} | "
            f"pendencias={len(pendencias_total)} | "
            f"reordenados={arquivos_reordenados} | "
            f"status={status}\n"
        )

    print()
    print(
        "[OK] Piloto do mapa canonico concluido."
    )
    print(
        f"[OK] Arquivos analisados: "
        f"{len(arquivos_secao_1)}"
    )
    print(
        f"[OK] Arquivos aprovados: "
        f"{arquivos_aprovados}"
    )
    print(
        f"[OK] Colunas mapeadas: "
        f"{len(mapa_total)}"
    )
    print(
        f"[OK] Pendencias: "
        f"{len(pendencias_total)}"
    )
    print(
        f"[OK] Arquivos reordenados: "
        f"{arquivos_reordenados}"
    )
    print(f"[OK] Status: {status}")
    print(f"[OK] Mapa: {ARQ_MAPA}")
    print(f"[OK] Perfil: {ARQ_PERFIL}")
    print(
        f"[OK] Pendencias: "
        f"{ARQ_PENDENCIAS}"
    )
    print(f"[OK] QA: {ARQ_QA}")
    print(f"[OK] Log: {ARQ_LOG}")


if __name__ == "__main__":
    main()
