from __future__ import annotations

import csv
import hashlib
import json
import os
import re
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

ARQ_PERFIL = (
    CATALOGO_DIR
    / "anp_anuario_perfil_estrutural_csv.csv"
)

ARQ_VARIACOES = (
    CATALOGO_DIR
    / "anp_anuario_variacoes_esquema_series.csv"
)

ARQ_SERIES_ANTERIOR = (
    CATALOGO_DIR
    / "anp_anuario_series_semanticas_csv.csv"
)

ARQ_OCUPACAO = (
    CATALOGO_DIR
    / "anp_anuario_ocupacao_colunas_csv.csv"
)

ARQ_ESTRUTURA_ARQUIVOS = (
    CATALOGO_DIR
    / "anp_anuario_estrutura_efetiva_arquivos.csv"
)

ARQ_SERIES_EFETIVAS = (
    CATALOGO_DIR
    / "anp_anuario_series_estrutura_efetiva.csv"
)

ARQ_REVISOES = (
    CATALOGO_DIR
    / "anp_anuario_colunas_revisao.csv"
)

ARQ_DIAGNOSTICO_1_6 = (
    CATALOGO_DIR
    / "anp_anuario_diagnostico_ocupacao_tabela_1_6_2020.md"
)

ARQ_RESUMO = (
    CATALOGO_DIR
    / "anp_anuario_resumo_estrutura_efetiva_csv.md"
)

ARQ_LOG = (
    LOG_DIR
    / "bloco_02c_ocupacao_colunas_csv.log"
)

csv.field_size_limit(100 * 1024 * 1024)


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


def inteiro(valor: str | None) -> int:
    texto = limpar(valor)

    if texto.isdigit():
        return int(texto)

    return 0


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


def delimitador_real(
    rotulo: str,
) -> str:
    mapa = {
        "ponto_e_virgula": ";",
        "virgula": ",",
        "tab": "\t",
        "pipe": "|",
    }

    return mapa.get(
        limpar(rotulo),
        ";",
    )


def linha_vazia(
    row: list[str],
) -> bool:
    return not row or all(
        limpar(valor) == ""
        for valor in row
    )


def porcentagem(
    numerador: int,
    denominador: int,
) -> str:
    if denominador == 0:
        return "0.0000"

    return f"{numerador / denominador * 100:.4f}"


def hash_cabecalho(
    cabecalho: list[str],
) -> str:
    if not cabecalho:
        return ""

    return hashlib.sha256(
        "|".join(cabecalho).encode("utf-8")
    ).hexdigest()


def classificar_coluna(
    nome_original: str,
    preenchidas: int,
    fl_removivel_segura: bool,
) -> str:
    nome_vazio = limpar(nome_original) == ""

    if nome_vazio and preenchidas == 0:
        if fl_removivel_segura:
            return (
                "sem_nome_totalmente_vazia_"
                "remocao_segura"
            )

        return (
            "sem_nome_totalmente_vazia_"
            "revisar_posicao"
        )

    if nome_vazio and preenchidas > 0:
        return "sem_nome_com_dados_revisar"

    if not nome_vazio and preenchidas == 0:
        return "nomeada_totalmente_vazia"

    return "ocupada"


def analisar_arquivo(
    perfil: dict[str, str],
    id_serie: str,
) -> tuple[
    dict[str, str],
    list[dict[str, str]],
    list[dict[str, str]],
]:
    caminho_relativo = limpar(
        perfil.get("caminho_relativo")
    )

    caminho = (
        DATASET_DIR
        / Path(caminho_relativo)
    )

    encoding = limpar(
        perfil.get("encoding_detectado")
    )

    delimitador = delimitador_real(
        perfil.get(
            "delimitador_detectado",
            "",
        )
    )

    linha_cabecalho = inteiro(
        perfil.get(
            "linha_cabecalho_candidata"
        )
    )

    cabecalho_original = carregar_lista_json(
        perfil.get(
            "cabecalho_original_json",
            "",
        )
    )

    cabecalho_normalizado = carregar_lista_json(
        perfil.get(
            "cabecalho_normalizado_json",
            "",
        )
    )

    qtd_colunas = len(
        cabecalho_original
    )

    preenchidas = [
        0 for _ in range(qtd_colunas)
    ]

    total_linhas_dados = 0
    linhas_com_colunas_extras = 0
    celulas_extras_preenchidas = 0

    erro = ""

    try:
        with caminho.open(
            "r",
            encoding=encoding,
            errors="strict",
            newline="",
        ) as arquivo:
            reader = csv.reader(
                arquivo,
                delimiter=delimitador,
            )

            for indice, row in enumerate(
                reader,
                start=1,
            ):
                if indice <= linha_cabecalho:
                    continue

                if linha_vazia(row):
                    continue

                total_linhas_dados += 1

                if len(row) > qtd_colunas:
                    extras = row[qtd_colunas:]

                    qtd_extras = sum(
                        1
                        for valor in extras
                        if limpar(valor) != ""
                    )

                    if qtd_extras > 0:
                        linhas_com_colunas_extras += 1
                        celulas_extras_preenchidas += (
                            qtd_extras
                        )

                for posicao in range(
                    qtd_colunas
                ):
                    valor = (
                        row[posicao]
                        if posicao < len(row)
                        else ""
                    )

                    if limpar(valor) != "":
                        preenchidas[posicao] += 1

    except Exception as exc:
        erro = (
            f"{type(exc).__name__}: {exc}"
        )

    posicoes_sem_nome_vazias = [
        indice + 1
        for indice, nome in enumerate(
            cabecalho_original
        )
        if (
            limpar(nome) == ""
            and preenchidas[indice] == 0
        )
    ]

    posicoes_sem_nome_com_dados = [
        indice + 1
        for indice, nome in enumerate(
            cabecalho_original
        )
        if (
            limpar(nome) == ""
            and preenchidas[indice] > 0
        )
    ]

    posicoes_nomeadas_sem_dados = [
        indice + 1
        for indice, nome in enumerate(
            cabecalho_original
        )
        if (
            limpar(nome) != ""
            and preenchidas[indice] == 0
        )
    ]

    posicoes_ocupadas_ou_nomeadas = [
        indice + 1
        for indice, nome in enumerate(
            cabecalho_original
        )
        if not (
            limpar(nome) == ""
            and preenchidas[indice] == 0
        )
    ]

    ultima_posicao_efetiva = (
        max(posicoes_ocupadas_ou_nomeadas)
        if posicoes_ocupadas_ou_nomeadas
        else 0
    )

    vazias_somente_finais = (
        bool(posicoes_sem_nome_vazias)
        and all(
            posicao > ultima_posicao_efetiva
            for posicao
            in posicoes_sem_nome_vazias
        )
    )

    remocao_automatica_segura = (
        bool(posicoes_sem_nome_vazias)
        and vazias_somente_finais
        and not posicoes_sem_nome_com_dados
        and linhas_com_colunas_extras == 0
        and not erro
    )

    indices_efetivos = [
        indice
        for indice, nome in enumerate(
            cabecalho_original
        )
        if not (
            limpar(nome) == ""
            and preenchidas[indice] == 0
        )
    ]

    cabecalho_efetivo_original = [
        cabecalho_original[indice]
        for indice in indices_efetivos
    ]

    cabecalho_efetivo_normalizado = [
        (
            cabecalho_normalizado[indice]
            if indice
            < len(cabecalho_normalizado)
            else f"coluna_{indice + 1}"
        )
        for indice in indices_efetivos
    ]

    problemas = []

    if erro:
        resultado = "erro_leitura"
        problemas.append(erro)

    elif posicoes_sem_nome_com_dados:
        resultado = (
            "revisar_coluna_sem_nome_com_dados"
        )
        problemas.append(
            "Coluna sem nome possui valores."
        )

    elif linhas_com_colunas_extras > 0:
        resultado = (
            "revisar_colunas_extras_com_dados"
        )
        problemas.append(
            "Existem valores além do cabeçalho."
        )

    elif (
        posicoes_sem_nome_vazias
        and not vazias_somente_finais
    ):
        resultado = (
            "revisar_coluna_vazia_intermediaria"
        )
        problemas.append(
            "Coluna sem nome e vazia aparece "
            "antes de uma coluna efetiva."
        )

    elif remocao_automatica_segura:
        resultado = (
            "ajuste_seguro_colunas_vazias_finais"
        )
        problemas.append(
            "Colunas finais sem nome estão vazias "
            "em todas as linhas."
        )

    elif posicoes_nomeadas_sem_dados:
        resultado = (
            "alerta_coluna_nomeada_sem_dados"
        )
        problemas.append(
            "Existe coluna nomeada sem valores "
            "neste arquivo."
        )

    else:
        resultado = "ok"

    registro_arquivo = {
        "id_recurso": limpar(
            perfil.get("id_recurso")
        ),
        "id_serie": id_serie,
        "ano_anuario": limpar(
            perfil.get("ano_anuario")
        ),
        "secao_numero": limpar(
            perfil.get("secao_numero")
        ),
        "codigo_recurso": limpar(
            perfil.get("codigo_recurso")
        ),
        "caminho_relativo": caminho_relativo,
        "encoding_detectado": encoding,
        "qtd_linhas_dados_lidas": str(
            total_linhas_dados
        ),
        "qtd_colunas_fisicas": str(
            qtd_colunas
        ),
        "qtd_colunas_efetivas": str(
            len(indices_efetivos)
        ),
        "qtd_colunas_sem_nome_vazias": str(
            len(posicoes_sem_nome_vazias)
        ),
        "posicoes_sem_nome_vazias": "|".join(
            str(item)
            for item
            in posicoes_sem_nome_vazias
        ),
        "qtd_colunas_sem_nome_com_dados": str(
            len(posicoes_sem_nome_com_dados)
        ),
        "posicoes_sem_nome_com_dados": "|".join(
            str(item)
            for item
            in posicoes_sem_nome_com_dados
        ),
        "qtd_colunas_nomeadas_sem_dados": str(
            len(posicoes_nomeadas_sem_dados)
        ),
        "posicoes_nomeadas_sem_dados": "|".join(
            str(item)
            for item
            in posicoes_nomeadas_sem_dados
        ),
        "fl_vazias_somente_no_final": (
            "1"
            if vazias_somente_finais
            else "0"
        ),
        "fl_remocao_automatica_segura": (
            "1"
            if remocao_automatica_segura
            else "0"
        ),
        "qtd_linhas_com_colunas_extras": str(
            linhas_com_colunas_extras
        ),
        "qtd_celulas_extras_preenchidas": str(
            celulas_extras_preenchidas
        ),
        "cabecalho_efetivo_original_json": (
            json.dumps(
                cabecalho_efetivo_original,
                ensure_ascii=False,
            )
        ),
        "cabecalho_efetivo_normalizado_json": (
            json.dumps(
                cabecalho_efetivo_normalizado,
                ensure_ascii=False,
            )
        ),
        "assinatura_estrutura_efetiva_sha256": (
            hash_cabecalho(
                cabecalho_efetivo_normalizado
            )
        ),
        "resultado_ocupacao": resultado,
        "detalhe_ocupacao": " | ".join(
            problemas
        ),
        "data_analise_utc": agora_utc(),
    }

    registros_colunas = []
    revisoes = []

    for indice in range(qtd_colunas):
        posicao = indice + 1
        nome_original = (
            cabecalho_original[indice]
        )

        nome_normalizado = (
            cabecalho_normalizado[indice]
            if indice
            < len(cabecalho_normalizado)
            else f"coluna_{posicao}"
        )

        preenchida = preenchidas[indice]
        vazia = (
            total_linhas_dados
            - preenchida
        )

        coluna_removivel = (
            posicao
            in posicoes_sem_nome_vazias
        )

        coluna_segura = (
            coluna_removivel
            and remocao_automatica_segura
        )

        classificacao = classificar_coluna(
            nome_original,
            preenchida,
            coluna_segura,
        )

        registro_coluna = {
            "id_recurso": limpar(
                perfil.get("id_recurso")
            ),
            "id_serie": id_serie,
            "ano_anuario": limpar(
                perfil.get("ano_anuario")
            ),
            "secao_numero": limpar(
                perfil.get("secao_numero")
            ),
            "codigo_recurso": limpar(
                perfil.get("codigo_recurso")
            ),
            "caminho_relativo": (
                caminho_relativo
            ),
            "posicao_coluna": str(posicao),
            "nome_original": nome_original,
            "nome_normalizado": (
                nome_normalizado
            ),
            "qtd_linhas_dados": str(
                total_linhas_dados
            ),
            "qtd_celulas_preenchidas": str(
                preenchida
            ),
            "qtd_celulas_vazias": str(
                vazia
            ),
            "percentual_preenchimento": (
                porcentagem(
                    preenchida,
                    total_linhas_dados,
                )
            ),
            "fl_nome_vazio": (
                "1"
                if limpar(nome_original) == ""
                else "0"
            ),
            "fl_coluna_efetiva": (
                "0"
                if coluna_removivel
                else "1"
            ),
            "fl_remocao_automatica_segura": (
                "1"
                if coluna_segura
                else "0"
            ),
            "classificacao_coluna": (
                classificacao
            ),
            "data_analise_utc": (
                agora_utc()
            ),
        }

        registros_colunas.append(
            registro_coluna
        )

        if classificacao != "ocupada":
            revisoes.append(
                registro_coluna
            )

    return (
        registro_arquivo,
        registros_colunas,
        revisoes,
    )


def classificar_serie(
    grupo: list[dict[str, str]],
) -> tuple[str, str]:
    resultados = {
        row["resultado_ocupacao"]
        for row in grupo
    }

    if any(
        resultado.startswith("erro")
        or resultado.startswith("revisar")
        for resultado in resultados
    ):
        return (
            "revisar_qualidade",
            (
                "Existe arquivo com erro ou coluna "
                "que exige decisão manual."
            ),
        )

    assinaturas = {
        row[
            "assinatura_estrutura_efetiva_sha256"
        ]
        for row in grupo
        if row[
            "assinatura_estrutura_efetiva_sha256"
        ]
    }

    larguras = {
        inteiro(
            row["qtd_colunas_efetivas"]
        )
        for row in grupo
    }

    ajustes = sum(
        1
        for row in grupo
        if row[
            "fl_remocao_automatica_segura"
        ]
        == "1"
    )

    if len(grupo) == 1:
        return (
            "arquivo_unico",
            "A série possui somente um arquivo.",
        )

    if len(assinaturas) == 1:
        if ajustes > 0:
            return (
                "estavel_apos_remover_residuos_vazios",
                (
                    "Os cabeçalhos efetivos coincidem "
                    "após remover colunas finais vazias."
                ),
            )

        return (
            "serie_estavel_exata",
            (
                "Todos os anos possuem a mesma "
                "estrutura efetiva."
            ),
        )

    if len(larguras) == 1:
        return (
            "deriva_nominal_mesma_largura",
            (
                "A quantidade de colunas efetivas é "
                "igual, mas os cabeçalhos diferem."
            ),
        )

    return (
        "deriva_estrutural_real",
        (
            "A quantidade de colunas efetivas muda "
            "entre os anos."
        ),
    )


def gerar_diagnostico_1_6(
    arquivos: list[dict[str, str]],
    colunas: list[dict[str, str]],
) -> None:
    alvo = next(
        (
            row
            for row in arquivos
            if (
                row["ano_anuario"] == "2020"
                and row["secao_numero"] == "1"
                and row["codigo_recurso"]
                == "Tabela 1.6"
            )
        ),
        None,
    )

    linhas = []
    linhas.append(
        "# Ocupação das colunas — Tabela 1.6 de 2020"
    )
    linhas.append("")
    linhas.append(
        f"Data da análise UTC: {agora_utc()}"
    )
    linhas.append("")

    if alvo is None:
        linhas.append(
            "O arquivo não foi localizado."
        )

        ARQ_DIAGNOSTICO_1_6.write_text(
            "\n".join(linhas),
            encoding="utf-8",
        )
        return

    colunas_alvo = [
        row
        for row in colunas
        if row["id_recurso"]
        == alvo["id_recurso"]
    ]

    colunas_alvo.sort(
        key=lambda row: inteiro(
            row["posicao_coluna"]
        )
    )

    linhas.append("## Resultado geral")
    linhas.append("")
    linhas.append(
        f"- Linhas de dados lidas: "
        f"{alvo['qtd_linhas_dados_lidas']}"
    )
    linhas.append(
        f"- Colunas físicas: "
        f"{alvo['qtd_colunas_fisicas']}"
    )
    linhas.append(
        f"- Colunas efetivas: "
        f"{alvo['qtd_colunas_efetivas']}"
    )
    linhas.append(
        f"- Colunas sem nome e vazias: "
        f"{alvo['qtd_colunas_sem_nome_vazias']}"
    )
    linhas.append(
        f"- Posições vazias: "
        f"{alvo['posicoes_sem_nome_vazias']}"
    )
    linhas.append(
        f"- Vazias somente no final: "
        f"{alvo['fl_vazias_somente_no_final']}"
    )
    linhas.append(
        f"- Remoção automática segura: "
        f"{alvo['fl_remocao_automatica_segura']}"
    )
    linhas.append(
        f"- Resultado: "
        f"`{alvo['resultado_ocupacao']}`"
    )
    linhas.append("")
    linhas.append("## Ocupação por coluna")
    linhas.append("")

    for row in colunas_alvo:
        linhas.append(
            f"- Coluna {row['posicao_coluna']} | "
            f"`{row['nome_original']}` | "
            f"preenchidas: "
            f"{row['qtd_celulas_preenchidas']} | "
            f"vazias: "
            f"{row['qtd_celulas_vazias']} | "
            f"{row['classificacao_coluna']}"
        )

    linhas.append("")
    linhas.append("## Decisão técnica")
    linhas.append("")

    if (
        alvo[
            "fl_remocao_automatica_segura"
        ]
        == "1"
        and alvo[
            "qtd_colunas_sem_nome_vazias"
        ]
        == "4"
    ):
        linhas.append(
            "As colunas 6 a 9 estão comprovadamente "
            "vazias em todas as linhas e aparecem "
            "somente no final do arquivo."
        )
        linhas.append(
            "Elas podem ser removidas de forma segura "
            "na camada tratada, preservando o arquivo "
            "original sem qualquer alteração."
        )
    else:
        linhas.append(
            "A remoção automática ainda não foi "
            "aprovada. O caso exige revisão."
        )

    linhas.append("")

    ARQ_DIAGNOSTICO_1_6.write_text(
        "\n".join(linhas),
        encoding="utf-8",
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

    entradas = [
        ARQ_PERFIL,
        ARQ_VARIACOES,
        ARQ_SERIES_ANTERIOR,
    ]

    ausentes = [
        caminho
        for caminho in entradas
        if not caminho.exists()
    ]

    if ausentes:
        for caminho in ausentes:
            print(
                f"[ERRO] Entrada ausente: {caminho}"
            )
        return

    perfis = ler_csv(ARQ_PERFIL)
    variacoes = ler_csv(ARQ_VARIACOES)
    series_anteriores = ler_csv(
        ARQ_SERIES_ANTERIOR
    )

    serie_por_recurso = {
        limpar(row.get("id_recurso")): limpar(
            row.get("id_serie")
        )
        for row in variacoes
    }

    classificacao_anterior = {
        limpar(row.get("id_serie")): limpar(
            row.get("classificacao_serie")
        )
        for row in series_anteriores
    }

    arquivos = []
    colunas = []
    revisoes = []

    print(
        f"[INFO] CSVs para analise: "
        f"{len(perfis)}"
    )

    for indice, perfil in enumerate(
        perfis,
        start=1,
    ):
        id_recurso = limpar(
            perfil.get("id_recurso")
        )

        id_serie = serie_por_recurso.get(
            id_recurso,
            "",
        )

        (
            registro_arquivo,
            registros_colunas,
            registros_revisao,
        ) = analisar_arquivo(
            perfil,
            id_serie,
        )

        arquivos.append(
            registro_arquivo
        )

        colunas.extend(
            registros_colunas
        )

        revisoes.extend(
            registros_revisao
        )

        if (
            indice == 1
            or indice % 50 == 0
            or registro_arquivo[
                "resultado_ocupacao"
            ].startswith("erro")
            or registro_arquivo[
                "resultado_ocupacao"
            ].startswith("revisar")
        ):
            print(
                f"[PROGRESSO] "
                f"{indice}/{len(perfis)} | "
                f"ano="
                f"{registro_arquivo['ano_anuario']} | "
                f"codigo="
                f"{registro_arquivo['codigo_recurso']} | "
                f"resultado="
                f"{registro_arquivo['resultado_ocupacao']}"
            )

    campos_arquivos = [
        "id_recurso",
        "id_serie",
        "ano_anuario",
        "secao_numero",
        "codigo_recurso",
        "caminho_relativo",
        "encoding_detectado",
        "qtd_linhas_dados_lidas",
        "qtd_colunas_fisicas",
        "qtd_colunas_efetivas",
        "qtd_colunas_sem_nome_vazias",
        "posicoes_sem_nome_vazias",
        "qtd_colunas_sem_nome_com_dados",
        "posicoes_sem_nome_com_dados",
        "qtd_colunas_nomeadas_sem_dados",
        "posicoes_nomeadas_sem_dados",
        "fl_vazias_somente_no_final",
        "fl_remocao_automatica_segura",
        "qtd_linhas_com_colunas_extras",
        "qtd_celulas_extras_preenchidas",
        "cabecalho_efetivo_original_json",
        "cabecalho_efetivo_normalizado_json",
        "assinatura_estrutura_efetiva_sha256",
        "resultado_ocupacao",
        "detalhe_ocupacao",
        "data_analise_utc",
    ]

    campos_colunas = [
        "id_recurso",
        "id_serie",
        "ano_anuario",
        "secao_numero",
        "codigo_recurso",
        "caminho_relativo",
        "posicao_coluna",
        "nome_original",
        "nome_normalizado",
        "qtd_linhas_dados",
        "qtd_celulas_preenchidas",
        "qtd_celulas_vazias",
        "percentual_preenchimento",
        "fl_nome_vazio",
        "fl_coluna_efetiva",
        "fl_remocao_automatica_segura",
        "classificacao_coluna",
        "data_analise_utc",
    ]

    escrever_csv_atomico(
        ARQ_ESTRUTURA_ARQUIVOS,
        arquivos,
        campos_arquivos,
    )

    escrever_csv_atomico(
        ARQ_OCUPACAO,
        colunas,
        campos_colunas,
    )

    escrever_csv_atomico(
        ARQ_REVISOES,
        revisoes,
        campos_colunas,
    )

    grupos_series = defaultdict(list)

    for row in arquivos:
        grupos_series[
            row["id_serie"]
        ].append(row)

    series_efetivas = []

    for id_serie, grupo in grupos_series.items():
        grupo.sort(
            key=lambda row: (
                row["ano_anuario"],
                row["id_recurso"],
            )
        )

        classificacao, motivo = (
            classificar_serie(grupo)
        )

        anos = sorted({
            row["ano_anuario"]
            for row in grupo
        })

        larguras = sorted({
            inteiro(
                row["qtd_colunas_efetivas"]
            )
            for row in grupo
        })

        assinaturas = {
            row[
                "assinatura_estrutura_efetiva_sha256"
            ]
            for row in grupo
            if row[
                "assinatura_estrutura_efetiva_sha256"
            ]
        }

        primeiro = grupo[0]

        series_efetivas.append({
            "id_serie": id_serie,
            "secao_numero": (
                primeiro["secao_numero"]
            ),
            "codigo_recurso": (
                primeiro["codigo_recurso"]
            ),
            "qtd_arquivos": str(
                len(grupo)
            ),
            "anos_disponiveis": "|".join(
                anos
            ),
            "qtd_estruturas_efetivas_distintas": str(
                len(assinaturas)
            ),
            "qtd_larguras_efetivas_distintas": str(
                len(larguras)
            ),
            "min_colunas_efetivas": str(
                min(larguras)
                if larguras
                else 0
            ),
            "max_colunas_efetivas": str(
                max(larguras)
                if larguras
                else 0
            ),
            "qtd_arquivos_com_remocao_segura": str(
                sum(
                    1
                    for row in grupo
                    if row[
                        "fl_remocao_automatica_segura"
                    ]
                    == "1"
                )
            ),
            "qtd_arquivos_revisar": str(
                sum(
                    1
                    for row in grupo
                    if (
                        row[
                            "resultado_ocupacao"
                        ].startswith("revisar")
                        or row[
                            "resultado_ocupacao"
                        ].startswith("erro")
                    )
                )
            ),
            "classificacao_anterior": (
                classificacao_anterior.get(
                    id_serie,
                    "",
                )
            ),
            "classificacao_estrutura_efetiva": (
                classificacao
            ),
            "motivo_classificacao_efetiva": (
                motivo
            ),
        })

    series_efetivas.sort(
        key=lambda row: (
            inteiro(row["secao_numero"]),
            row["codigo_recurso"],
        )
    )

    campos_series = [
        "id_serie",
        "secao_numero",
        "codigo_recurso",
        "qtd_arquivos",
        "anos_disponiveis",
        "qtd_estruturas_efetivas_distintas",
        "qtd_larguras_efetivas_distintas",
        "min_colunas_efetivas",
        "max_colunas_efetivas",
        "qtd_arquivos_com_remocao_segura",
        "qtd_arquivos_revisar",
        "classificacao_anterior",
        "classificacao_estrutura_efetiva",
        "motivo_classificacao_efetiva",
    ]

    escrever_csv_atomico(
        ARQ_SERIES_EFETIVAS,
        series_efetivas,
        campos_series,
    )

    gerar_diagnostico_1_6(
        arquivos,
        colunas,
    )

    por_resultado = Counter(
        row["resultado_ocupacao"]
        for row in arquivos
    )

    por_classificacao_serie = Counter(
        row[
            "classificacao_estrutura_efetiva"
        ]
        for row in series_efetivas
    )

    por_classificacao_coluna = Counter(
        row["classificacao_coluna"]
        for row in colunas
    )

    arquivos_remocao_segura = sum(
        1
        for row in arquivos
        if row[
            "fl_remocao_automatica_segura"
        ]
        == "1"
    )

    arquivos_revisar = sum(
        1
        for row in arquivos
        if (
            row[
                "resultado_ocupacao"
            ].startswith("revisar")
            or row[
                "resultado_ocupacao"
            ].startswith("erro")
        )
    )

    if len(arquivos) != 988:
        status = "REVISAR"

    elif por_resultado.get(
        "erro_leitura",
        0,
    ) > 0:
        status = "REVISAR"

    elif arquivos_revisar > 0:
        status = (
            "APROVADO_COM_REVISOES_PONTUAIS"
        )

    else:
        status = "APROVADO_PARA_MODELAGEM"

    linhas = []
    linhas.append(
        "# Estrutura Efetiva dos CSVs — ANP"
    )
    linhas.append("")
    linhas.append(
        f"Data da execução UTC: "
        f"{agora_utc()}"
    )
    linhas.append("")
    linhas.append(
        f"Status: **{status}**"
    )
    linhas.append("")
    linhas.append("## Totais")
    linhas.append("")
    linhas.append(
        f"- CSVs analisados: {len(arquivos)}"
    )
    linhas.append(
        f"- Colunas físicas analisadas: "
        f"{len(colunas)}"
    )
    linhas.append(
        f"- Arquivos com remoção segura de "
        f"colunas finais vazias: "
        f"{arquivos_remocao_segura}"
    )
    linhas.append(
        f"- Arquivos que exigem revisão: "
        f"{arquivos_revisar}"
    )
    linhas.append(
        f"- Séries efetivas: "
        f"{len(series_efetivas)}"
    )
    linhas.append("")
    linhas.append(
        "## Resultado por arquivo"
    )
    linhas.append("")

    for resultado, qtd in sorted(
        por_resultado.items()
    ):
        linhas.append(
            f"- {resultado}: {qtd}"
        )

    linhas.append("")
    linhas.append(
        "## Classificação das colunas"
    )
    linhas.append("")

    for classificacao, qtd in sorted(
        por_classificacao_coluna.items()
    ):
        linhas.append(
            f"- {classificacao}: {qtd}"
        )

    linhas.append("")
    linhas.append(
        "## Classificação efetiva das séries"
    )
    linhas.append("")

    for classificacao, qtd in sorted(
        por_classificacao_serie.items()
    ):
        linhas.append(
            f"- {classificacao}: {qtd}"
        )

    linhas.append("")
    linhas.append("## Regra de segurança")
    linhas.append("")
    linhas.append(
        "Somente colunas que simultaneamente não "
        "possuem nome, não possuem nenhum valor em "
        "todas as linhas e aparecem no final do arquivo "
        "são candidatas à remoção automática."
    )
    linhas.append(
        "Colunas nomeadas sem dados permanecem na "
        "estrutura, pois podem representar uma variável "
        "válida sem observações naquele ano."
    )
    linhas.append(
        "Nenhum arquivo da camada bruta foi alterado."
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
            f"csvs={len(arquivos)} | "
            f"colunas={len(colunas)} | "
            f"remocao_segura="
            f"{arquivos_remocao_segura} | "
            f"revisar={arquivos_revisar} | "
            f"series={len(series_efetivas)} | "
            f"status={status}\n"
        )

    print()
    print(
        "[OK] Analise de ocupacao concluida."
    )
    print(
        f"[OK] CSVs analisados: "
        f"{len(arquivos)}"
    )
    print(
        f"[OK] Colunas analisadas: "
        f"{len(colunas)}"
    )
    print(
        f"[OK] Arquivos com remocao segura: "
        f"{arquivos_remocao_segura}"
    )
    print(
        f"[OK] Arquivos para revisao: "
        f"{arquivos_revisar}"
    )
    print(
        f"[OK] Series efetivas: "
        f"{len(series_efetivas)}"
    )
    print(f"[OK] Status: {status}")
    print(
        f"[OK] Ocupacao: {ARQ_OCUPACAO}"
    )
    print(
        f"[OK] Estrutura por arquivo: "
        f"{ARQ_ESTRUTURA_ARQUIVOS}"
    )
    print(
        f"[OK] Series efetivas: "
        f"{ARQ_SERIES_EFETIVAS}"
    )
    print(
        f"[OK] Revisoes: {ARQ_REVISOES}"
    )
    print(
        f"[OK] Diagnostico 1.6: "
        f"{ARQ_DIAGNOSTICO_1_6}"
    )
    print(f"[OK] Resumo: {ARQ_RESUMO}")
    print(f"[OK] Log: {ARQ_LOG}")


if __name__ == "__main__":
    main()
