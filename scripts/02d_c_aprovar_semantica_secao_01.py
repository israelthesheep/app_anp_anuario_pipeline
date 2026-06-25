from __future__ import annotations

import csv
import os
from collections import Counter, defaultdict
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

ARQ_MAPA = (
    CATALOGO_DIR
    / "anp_anuario_mapa_canonico_piloto_secao_01.csv"
)

ARQ_PERFIL = (
    CATALOGO_DIR
    / "anp_anuario_perfil_colunas_piloto_secao_01.csv"
)

ARQ_MAPA_APROVADO = (
    CATALOGO_DIR
    / "anp_anuario_mapa_canonico_secao_01_aprovado.csv"
)

ARQ_DICIONARIO = (
    CATALOGO_DIR
    / "anp_anuario_dicionario_semantico_secao_01.csv"
)

ARQ_ANOMALIAS = (
    CATALOGO_DIR
    / "anp_anuario_anomalias_semanticas_secao_01.csv"
)

ARQ_QA = (
    CATALOGO_DIR
    / "anp_anuario_qa_revisao_semantica_secao_01.md"
)

ARQ_LOG = (
    LOG_DIR
    / "bloco_02d_c_aprovacao_semantica_secao_01.log"
)


SERIES = {
    "Tabela 1.1": {
        "titulo": (
            "Reservas provadas de petróleo por "
            "região, país e bloco econômico"
        ),
        "medida": "reservas_provadas_petroleo",
        "unidade": "bilhoes_barris",
        "colunas": [
            ("bloco", "dimensao", "texto",
             "Bloco econômico ou grupo de países."),
            ("regiao_geografica", "dimensao", "texto",
             "Região geográfica do país."),
            ("pais", "dimensao", "texto",
             "País da observação."),
            ("reservas_provadas_petroleo", "medida", "numeric",
             "Reservas provadas de petróleo."),
            ("ano", "tempo", "integer",
             "Ano de referência da observação."),
        ],
    },
    "Tabela 1.2": {
        "titulo": (
            "Produção de petróleo por região, "
            "país e bloco econômico"
        ),
        "medida": "producao_petroleo",
        "unidade": "mil_barris_dia",
        "colunas": [
            ("bloco", "dimensao", "texto",
             "Bloco econômico ou grupo de países."),
            ("regiao_geografica", "dimensao", "texto",
             "Região geográfica do país."),
            ("pais", "dimensao", "texto",
             "País da observação."),
            ("producao_petroleo", "medida", "numeric",
             "Produção média de petróleo."),
            ("ano", "tempo", "integer",
             "Ano de referência da observação."),
        ],
    },
    "Tabela 1.3": {
        "titulo": (
            "Consumo de petróleo por região "
            "geográfica e país"
        ),
        "medida": "consumo_petroleo",
        "unidade": "mil_barris_dia",
        "colunas": [
            ("regiao_geografica", "dimensao", "texto",
             "Região geográfica do país."),
            ("pais", "dimensao", "texto",
             "País da observação."),
            ("consumo_petroleo", "medida", "numeric",
             "Consumo médio de petróleo."),
            ("ano", "tempo", "integer",
             "Ano de referência da observação."),
        ],
    },
    "Tabela 1.4": {
        "titulo": (
            "Capacidade de refino por região "
            "geográfica e país"
        ),
        "medida": "capacidade_refino",
        "unidade": "mil_barris_dia",
        "colunas": [
            ("regiao_geografica", "dimensao", "texto",
             "Região geográfica do país."),
            ("pais", "dimensao", "texto",
             "País da observação."),
            ("capacidade_refino", "medida", "numeric",
             "Capacidade efetiva de refino."),
            ("ano", "tempo", "integer",
             "Ano de referência da observação."),
        ],
    },
    "Tabela 1.5": {
        "titulo": (
            "Preços médios no mercado spot "
            "de petróleo"
        ),
        "medida": "preco_medio_spot_petroleo",
        "unidade": "usd_barril",
        "colunas": [
            ("tipo_petroleo", "dimensao", "texto",
             "Tipo ou referência de petróleo."),
            ("preco_medio_spot_petroleo", "medida", "numeric",
             "Preço médio no mercado spot."),
            ("ano", "tempo", "integer",
             "Ano de referência da observação."),
        ],
    },
    "Tabela 1.6": {
        "titulo": (
            "Reservas provadas de gás natural por "
            "região, país e bloco econômico"
        ),
        "medida": "reservas_provadas_gas_natural",
        "unidade": "trilhoes_m3",
        "colunas": [
            ("bloco", "dimensao", "texto",
             "Bloco econômico ou grupo de países."),
            ("regiao_geografica", "dimensao", "texto",
             "Região geográfica do país."),
            ("pais", "dimensao", "texto",
             "País da observação."),
            ("reservas_provadas_gas_natural", "medida", "numeric",
             "Reservas provadas de gás natural."),
            ("ano", "tempo", "integer",
             "Ano de referência da observação."),
        ],
    },
    "Tabela 1.7": {
        "titulo": (
            "Produção de gás natural por região, "
            "país e bloco econômico"
        ),
        "medida": "producao_gas_natural",
        "unidade": "bilhoes_m3",
        "colunas": [
            ("bloco", "dimensao", "texto",
             "Bloco econômico ou grupo de países."),
            ("regiao_geografica", "dimensao", "texto",
             "Região geográfica do país."),
            ("pais", "dimensao", "texto",
             "País da observação."),
            ("producao_gas_natural", "medida", "numeric",
             "Produção de gás natural."),
            ("ano", "tempo", "integer",
             "Ano de referência da observação."),
        ],
    },
    "Tabela 1.8": {
        "titulo": (
            "Consumo de gás natural por região "
            "geográfica e país"
        ),
        "medida": "consumo_gas_natural",
        "unidade": "bilhoes_m3",
        "colunas": [
            ("regiao_geografica", "dimensao", "texto",
             "Região geográfica do país."),
            ("pais", "dimensao", "texto",
             "País da observação."),
            ("consumo_gas_natural", "medida", "numeric",
             "Consumo de gás natural."),
            ("ano", "tempo", "integer",
             "Ano de referência da observação."),
        ],
    },
}


TERMOS_MEDIDA_ACEITOS = {
    "Tabela 1.1": [
        "reserva",
        "petroleo",
    ],
    "Tabela 1.2": [
        "producao",
    ],
    "Tabela 1.3": [
        "consumo",
    ],
    "Tabela 1.4": [
        "capacidade",
        "refino",
    ],
    "Tabela 1.5": [
        "preco",
        "mercado_spot",
    ],
    "Tabela 1.6": [
        "reserva",
        "gas_natural",
    ],
    "Tabela 1.7": [
        "producao",
    ],
    "Tabela 1.8": [
        "consumo",
    ],
}


def agora_utc() -> str:
    return (
        datetime.now(timezone.utc)
        .replace(microsecond=0)
        .isoformat()
    )


def limpar(valor: str | None) -> str:
    return "" if valor is None else str(valor).strip()


def numero(valor: str | None) -> float:
    try:
        return float(
            limpar(valor).replace(",", ".")
        )
    except Exception:
        return 0.0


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


def registrar_anomalia(
    lista: list[dict[str, str]],
    *,
    nivel: str,
    tipo: str,
    detalhe: str,
    row: dict[str, str] | None = None,
    esperado: str = "",
    encontrado: str = "",
    decisao: str = "",
) -> None:
    row = row or {}

    lista.append({
        "nivel": nivel,
        "tipo_anomalia": tipo,
        "id_recurso": limpar(
            row.get("id_recurso")
        ),
        "codigo_recurso": limpar(
            row.get("codigo_recurso")
        ),
        "ano_anuario": limpar(
            row.get("ano_anuario")
        ),
        "posicao_origem": limpar(
            row.get("posicao_origem")
        ),
        "nome_origem_original": limpar(
            row.get("nome_origem_original")
        ),
        "nome_canonico": limpar(
            row.get("nome_canonico_candidato")
        ),
        "valor_esperado": esperado,
        "valor_encontrado": encontrado,
        "detalhe": detalhe,
        "decisao_tecnica": decisao,
    })


def cabecalho_compativel_medida(
    codigo: str,
    nome_normalizado: str,
) -> bool:
    nome = limpar(
        nome_normalizado
    ).casefold()

    termos = TERMOS_MEDIDA_ACEITOS.get(
        codigo,
        [],
    )

    return any(
        termo in nome
        for termo in termos
    )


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

    if not ARQ_MAPA.exists():
        print(
            "[ERRO] Mapa canônico piloto não encontrado."
        )
        return

    if not ARQ_PERFIL.exists():
        print(
            "[ERRO] Perfil de colunas não encontrado."
        )
        return

    mapa = ler_csv(
        ARQ_MAPA
    )

    perfil = ler_csv(
        ARQ_PERFIL
    )

    print(
        f"[INFO] Linhas no mapa: {len(mapa)}"
    )

    print(
        f"[INFO] Linhas no perfil: {len(perfil)}"
    )

    anomalias: list[dict[str, str]] = []
    mapa_aprovado = []

    grupos_arquivo: dict[
        str,
        list[dict[str, str]],
    ] = defaultdict(list)

    for row in mapa:
        grupos_arquivo[
            limpar(row.get("id_recurso"))
        ].append(row)

    if len(mapa) != 280:
        registrar_anomalia(
            anomalias,
            nivel="bloqueante",
            tipo="quantidade_linhas_mapa",
            detalhe=(
                "O mapa deveria possuir 280 linhas."
            ),
            esperado="280",
            encontrado=str(len(mapa)),
            decisao="Interromper aprovação.",
        )

    if len(grupos_arquivo) != 64:
        registrar_anomalia(
            anomalias,
            nivel="bloqueante",
            tipo="quantidade_arquivos_mapa",
            detalhe=(
                "A Seção 1 deveria possuir 64 arquivos."
            ),
            esperado="64",
            encontrado=str(
                len(grupos_arquivo)
            ),
            decisao="Interromper aprovação.",
        )

    arquivos_aprovados = 0
    arquivos_reordenados = 0

    for id_recurso, grupo in grupos_arquivo.items():
        grupo.sort(
            key=lambda row: inteiro(
                row.get("posicao_origem")
            )
        )

        codigo = limpar(
            grupo[0].get("codigo_recurso")
        )

        esquema = SERIES.get(codigo)

        if esquema is None:
            registrar_anomalia(
                anomalias,
                nivel="bloqueante",
                tipo="serie_sem_definicao_semantica",
                detalhe=(
                    "Não existe esquema semântico "
                    "definido para a série."
                ),
                row=grupo[0],
                decisao="Interromper aprovação.",
            )
            continue

        esperadas = [
            item[0]
            for item in esquema["colunas"]
        ]

        mapeadas = [
            limpar(
                row.get(
                    "nome_canonico_candidato"
                )
            )
            for row in grupo
        ]

        if Counter(mapeadas) != Counter(
            esperadas
        ):
            registrar_anomalia(
                anomalias,
                nivel="bloqueante",
                tipo="conjunto_canonico_incompleto",
                detalhe=(
                    "O conjunto de colunas mapeadas "
                    "não corresponde ao esquema."
                ),
                row=grupo[0],
                esperado="|".join(esperadas),
                encontrado="|".join(mapeadas),
                decisao="Interromper aprovação.",
            )
            continue

        if len(mapeadas) != len(
            set(mapeadas)
        ):
            registrar_anomalia(
                anomalias,
                nivel="bloqueante",
                tipo="coluna_canonica_duplicada",
                detalhe=(
                    "Uma coluna canônica aparece "
                    "mais de uma vez no arquivo."
                ),
                row=grupo[0],
                encontrado="|".join(mapeadas),
                decisao="Interromper aprovação.",
            )
            continue

        ordem_diferente = (
            mapeadas != esperadas
        )

        if ordem_diferente:
            arquivos_reordenados += 1

        arquivo_valido = True

        for row in grupo:
            canonica = limpar(
                row.get(
                    "nome_canonico_candidato"
                )
            )

            percentual_ano = numero(
                row.get("percentual_ano")
            )

            percentual_numerico = numero(
                row.get("percentual_numerico")
            )

            status_semantico = "aprovado"
            observacao = ""

            if canonica == "ano":
                if percentual_ano < 0.95:
                    arquivo_valido = False

                    registrar_anomalia(
                        anomalias,
                        nivel="bloqueante",
                        tipo="perfil_ano_invalido",
                        detalhe=(
                            "A coluna canônica ano não "
                            "possui predominância de anos."
                        ),
                        row=row,
                        esperado="percentual_ano >= 0.95",
                        encontrado=(
                            f"{percentual_ano:.4f}"
                        ),
                        decisao="Revisar mapeamento.",
                    )

            if canonica == esquema["medida"]:
                if percentual_numerico < 0.70:
                    arquivo_valido = False

                    registrar_anomalia(
                        anomalias,
                        nivel="bloqueante",
                        tipo="perfil_medida_nao_numerico",
                        detalhe=(
                            "A medida não possui perfil "
                            "numérico suficiente."
                        ),
                        row=row,
                        esperado=(
                            "percentual_numerico >= 0.70"
                        ),
                        encontrado=(
                            f"{percentual_numerico:.4f}"
                        ),
                        decisao="Revisar mapeamento.",
                    )

                nome_origem = limpar(
                    row.get(
                        "nome_origem_normalizado"
                    )
                )

                if not cabecalho_compativel_medida(
                    codigo,
                    nome_origem,
                ):
                    status_semantico = (
                        "aprovado_com_ressalva_fonte"
                    )

                    observacao = (
                        "Cabeçalho original não descreve "
                        "claramente a medida da série."
                    )

                    registrar_anomalia(
                        anomalias,
                        nivel="ressalva_fonte",
                        tipo=(
                            "cabecalho_medida_divergente"
                        ),
                        detalhe=(
                            "A série, o perfil numérico e "
                            "o restante do esquema sustentam "
                            "o mapeamento, mas o cabeçalho "
                            "original é semanticamente "
                            "divergente."
                        ),
                        row=row,
                        esperado=(
                            "cabeçalho relacionado a "
                            f"{esquema['medida']}"
                        ),
                        encontrado=nome_origem,
                        decisao=(
                            "Preservar o cabeçalho no bruto, "
                            "usar o nome canônico na camada "
                            "tratada e documentar a ressalva."
                        ),
                    )

            mapa_aprovado.append({
                **row,
                "status_aprovacao_semantica": (
                    status_semantico
                ),
                "observacao_semantica": (
                    observacao
                ),
                "fl_ordem_origem_diferente_canonica": (
                    "1"
                    if ordem_diferente
                    else "0"
                ),
                "data_aprovacao_semantica_utc": (
                    agora_utc()
                ),
            })

        if arquivo_valido:
            arquivos_aprovados += 1

    dicionario = []

    for codigo, esquema in SERIES.items():
        for ordem, (
            nome,
            papel,
            tipo,
            descricao,
        ) in enumerate(
            esquema["colunas"],
            start=1,
        ):
            unidade = (
                esquema["unidade"]
                if papel == "medida"
                else ""
            )

            dicionario.append({
                "secao_numero": "1",
                "secao_nome": (
                    "Panorama Internacional"
                ),
                "codigo_recurso": codigo,
                "titulo_serie": (
                    esquema["titulo"]
                ),
                "ordem_canonica": str(ordem),
                "nome_canonico": nome,
                "papel_canonico": papel,
                "tipo_logico": tipo,
                "tipo_postgresql_sugerido": (
                    "numeric"
                    if tipo == "numeric"
                    else (
                        "integer"
                        if tipo == "integer"
                        else "text"
                    )
                ),
                "unidade_padronizada": unidade,
                "descricao": descricao,
                "fl_obrigatoria_estrutura": "1",
                "status_aprovacao": (
                    "aprovado_piloto_secao_01"
                ),
                "data_aprovacao_utc": (
                    agora_utc()
                ),
            })

    campos_mapa = list(
        mapa[0].keys()
    ) + [
        "status_aprovacao_semantica",
        "observacao_semantica",
        "fl_ordem_origem_diferente_canonica",
        "data_aprovacao_semantica_utc",
    ]

    campos_dicionario = [
        "secao_numero",
        "secao_nome",
        "codigo_recurso",
        "titulo_serie",
        "ordem_canonica",
        "nome_canonico",
        "papel_canonico",
        "tipo_logico",
        "tipo_postgresql_sugerido",
        "unidade_padronizada",
        "descricao",
        "fl_obrigatoria_estrutura",
        "status_aprovacao",
        "data_aprovacao_utc",
    ]

    campos_anomalias = [
        "nivel",
        "tipo_anomalia",
        "id_recurso",
        "codigo_recurso",
        "ano_anuario",
        "posicao_origem",
        "nome_origem_original",
        "nome_canonico",
        "valor_esperado",
        "valor_encontrado",
        "detalhe",
        "decisao_tecnica",
    ]

    escrever_csv_atomico(
        ARQ_MAPA_APROVADO,
        mapa_aprovado,
        campos_mapa,
    )

    escrever_csv_atomico(
        ARQ_DICIONARIO,
        dicionario,
        campos_dicionario,
    )

    escrever_csv_atomico(
        ARQ_ANOMALIAS,
        anomalias,
        campos_anomalias,
    )

    bloqueantes = sum(
        1
        for row in anomalias
        if row["nivel"] == "bloqueante"
    )

    ressalvas = sum(
        1
        for row in anomalias
        if row["nivel"] == "ressalva_fonte"
    )

    por_anomalia = Counter(
        row["tipo_anomalia"]
        for row in anomalias
    )

    if bloqueantes > 0:
        status = "REVISAR"

    elif (
        len(mapa_aprovado) == 280
        and len(dicionario) == 35
        and arquivos_aprovados == 64
    ):
        status = (
            "APROVADO_COM_RESSALVAS_DA_FONTE"
            if ressalvas > 0
            else "APROVADO"
        )

    else:
        status = "REVISAR"

    linhas = []
    linhas.append(
        "# Revisão Semântica — Seção 1 da ANP"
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
        f"- Arquivos validados: "
        f"{len(grupos_arquivo)}"
    )
    linhas.append(
        f"- Arquivos aprovados: "
        f"{arquivos_aprovados}"
    )
    linhas.append(
        f"- Colunas esperadas no mapa: 280"
    )
    linhas.append(
        f"- Colunas aprovadas no mapa: "
        f"{len(mapa_aprovado)}"
    )
    linhas.append(
        f"- Variáveis no dicionário semântico: "
        f"{len(dicionario)}"
    )
    linhas.append(
        f"- Arquivos reordenados: "
        f"{arquivos_reordenados}"
    )
    linhas.append(
        f"- Anomalias bloqueantes: "
        f"{bloqueantes}"
    )
    linhas.append(
        f"- Ressalvas da fonte: "
        f"{ressalvas}"
    )
    linhas.append("")
    linhas.append("## Tipos de anomalia")
    linhas.append("")

    if por_anomalia:
        for tipo, qtd in sorted(
            por_anomalia.items()
        ):
            linhas.append(
                f"- {tipo}: {qtd}"
            )
    else:
        linhas.append(
            "- Nenhuma anomalia."
        )

    linhas.append("")
    linhas.append(
        "## Esquemas aprovados"
    )
    linhas.append("")

    for codigo, esquema in SERIES.items():
        nomes = [
            item[0]
            for item in esquema["colunas"]
        ]

        linhas.append(
            f"- {codigo}: "
            f"{', '.join(nomes)}"
        )

    linhas.append("")
    linhas.append("## Decisões")
    linhas.append("")
    linhas.append(
        "A posição física das colunas não será usada "
        "como regra de transformação."
    )
    linhas.append(
        "A camada tratada utilizará o nome canônico "
        "aprovado para cada variável."
    )
    linhas.append(
        "Cabeçalhos divergentes da fonte serão "
        "preservados na camada bruta e registrados "
        "como ressalva de linhagem."
    )
    linhas.append(
        "Os tipos PostgreSQL são sugestões iniciais; "
        "a conversão dos valores será validada durante "
        "a geração da camada tratada."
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
            f"arquivos={len(grupos_arquivo)} | "
            f"aprovados={arquivos_aprovados} | "
            f"mapa={len(mapa_aprovado)} | "
            f"dicionario={len(dicionario)} | "
            f"reordenados={arquivos_reordenados} | "
            f"bloqueantes={bloqueantes} | "
            f"ressalvas={ressalvas} | "
            f"status={status}\n"
        )

    print()
    print(
        "[OK] Revisao semantica concluida."
    )
    print(
        f"[OK] Arquivos validados: "
        f"{len(grupos_arquivo)}"
    )
    print(
        f"[OK] Arquivos aprovados: "
        f"{arquivos_aprovados}"
    )
    print(
        f"[OK] Colunas aprovadas: "
        f"{len(mapa_aprovado)}"
    )
    print(
        f"[OK] Variaveis no dicionario: "
        f"{len(dicionario)}"
    )
    print(
        f"[OK] Arquivos reordenados: "
        f"{arquivos_reordenados}"
    )
    print(
        f"[OK] Anomalias bloqueantes: "
        f"{bloqueantes}"
    )
    print(
        f"[OK] Ressalvas da fonte: "
        f"{ressalvas}"
    )
    print(f"[OK] Status: {status}")
    print(
        f"[OK] Mapa aprovado: "
        f"{ARQ_MAPA_APROVADO}"
    )
    print(
        f"[OK] Dicionario: "
        f"{ARQ_DICIONARIO}"
    )
    print(
        f"[OK] Anomalias: "
        f"{ARQ_ANOMALIAS}"
    )
    print(f"[OK] QA: {ARQ_QA}")
    print(f"[OK] Log: {ARQ_LOG}")


if __name__ == "__main__":
    main()
