from __future__ import annotations
import os

from collections import Counter
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from hashlib import sha256
from pathlib import Path
from psycopg.types.json import Jsonb

import csv
import json
import re
import shutil
import socket
import subprocess
import sys
import time
import unicodedata

import psycopg


ROOT = Path(os.environ["ANP_BASE_DIR"]).expanduser().resolve()

APP = (
    ROOT
    / "10_apps_publicaveis"
    / "app_anp_anuario_pipeline"
)

DATASET = (
    ROOT
    / "30_datasets_tratados"
    / "anp_anuario_estatistico"
)

ENV_FILE = Path(
    os.environ.get(
        "ANP_ENV_FILE",
        str(ROOT / ".env"),
    )
).expanduser().resolve()

EXPORT_DIR = (
    DATASET
    / "02_exports_postgresql"
    / "secao_03"
    / "tabela_3_4"
    / "v01"
)

OUTPUT_DIR = APP / "outputs" / "diagnosticos"

RELATORIO = (
    OUTPUT_DIR
    / "03d_materializacao_exportacao_tabela_3_4_v01.txt"
)

EXPORT_HISTORICO = (
    EXPORT_DIR
    / "anp_secao_03_tabela_3_4_historico_v01.csv"
)

EXPORT_ATUAL = (
    EXPORT_DIR
    / "anp_secao_03_tabela_3_4_atual_v01.csv"
)

MANIFESTO = (
    EXPORT_DIR
    / "anp_secao_03_tabela_3_4_manifesto_v01.csv"
)

EXPORT_DIR.mkdir(parents=True, exist_ok=True)
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

INICIO = datetime.now(timezone.utc)


def ler_env(caminho: Path) -> dict[str, str]:
    valores: dict[str, str] = {}

    for linha in caminho.read_text(
        encoding="utf-8",
        errors="strict",
    ).splitlines():
        linha = linha.strip()

        if (
            not linha
            or linha.startswith("#")
            or "=" not in linha
        ):
            continue

        chave, valor = linha.split("=", 1)

        valores[chave.strip()] = (
            valor.strip()
            .strip('"')
            .strip("'")
        )

    return valores


def normalizar_texto(valor: str) -> str:
    texto = unicodedata.normalize(
        "NFKD",
        valor or "",
    )

    texto = "".join(
        caractere
        for caractere in texto
        if not unicodedata.combining(caractere)
    )

    texto = texto.lower().strip()
    texto = re.sub(r"[^a-z0-9]+", "_", texto)

    return texto.strip("_")


def normalizar_distribuidora(valor: str) -> str:
    texto = unicodedata.normalize(
        "NFKD",
        valor or "",
    )

    texto = "".join(
        caractere
        for caractere in texto
        if not unicodedata.combining(caractere)
    )

    texto = re.sub(r"\s+", " ", texto).strip().upper()

    return texto


def localizar_campos(
    dados: dict,
) -> tuple[str | None, str | None, str, str]:

    campos = []

    for chave, valor in dados.items():
        chave_original = str(chave)

        chave_normalizada = normalizar_texto(
            chave_original
        )

        valor_texto = (
            ""
            if valor is None
            else str(valor).strip()
        )

        if not valor_texto:
            continue

        valor_numerico = bool(
            re.fullmatch(
                r"[-+]?[0-9][0-9.,\s%]*",
                valor_texto,
            )
        )

        campos.append({
            "chave_original": chave_original,
            "chave_normalizada": chave_normalizada,
            "valor": valor_texto,
            "valor_numerico": valor_numerico,
        })

    if not campos:
        return None, None, "", ""

    candidatos_distribuidora = []

    for campo in campos:
        chave = campo["chave_normalizada"]
        pontuacao = 0

        if "distribuidor" in chave:
            pontuacao += 100

        if chave in (
            "distribuidora",
            "distribuidoras",
        ):
            pontuacao += 100

        if not campo["valor_numerico"]:
            pontuacao += 50

        if "participacao" in chave:
            pontuacao -= 40

        candidatos_distribuidora.append(
            (pontuacao, campo)
        )

    candidatos_distribuidora.sort(
        key=lambda item: (
            -item[0],
            len(item[1]["chave_original"]),
        )
    )

    campo_distribuidora = (
        candidatos_distribuidora[0][1]
    )

    candidatos_participacao = []

    for campo in campos:
        if campo is campo_distribuidora:
            continue

        chave = campo["chave_normalizada"]
        pontuacao = 0

        if "participacao" in chave:
            pontuacao += 100

        if "venda" in chave:
            pontuacao += 30

        if "diesel" in chave:
            pontuacao += 20

        if "percent" in chave:
            pontuacao += 20

        if campo["valor_numerico"]:
            pontuacao += 100
        else:
            pontuacao -= 100

        candidatos_participacao.append(
            (pontuacao, campo)
        )

    candidatos_participacao.sort(
        key=lambda item: (
            -item[0],
            len(item[1]["chave_original"]),
        )
    )

    candidatos_numericos = [
        item
        for item in candidatos_participacao
        if item[1]["valor_numerico"]
    ]

    if candidatos_numericos:
        campo_participacao = (
            candidatos_numericos[0][1]
        )

    elif candidatos_participacao:
        campo_participacao = (
            candidatos_participacao[0][1]
        )

    else:
        return (
            campo_distribuidora["valor"],
            None,
            campo_distribuidora["chave_original"],
            "",
        )

    return (
        campo_distribuidora["valor"],
        campo_participacao["valor"],
        campo_distribuidora["chave_original"],
        campo_participacao["chave_original"],
    )


def converter_decimal(valor: str) -> Decimal:
    texto = (
        valor.replace("\xa0", "")
        .replace(" ", "")
        .replace("%", "")
        .strip()
    )

    if not texto:
        raise InvalidOperation(
            "valor numérico vazio"
        )

    if "," in texto and "." in texto:
        if texto.rfind(",") > texto.rfind("."):
            texto = texto.replace(".", "")
            texto = texto.replace(",", ".")
        else:
            texto = texto.replace(",", "")

    elif "," in texto:
        texto = texto.replace(",", ".")

    if texto.count(".") > 1:
        partes = texto.split(".")
        texto = "".join(partes[:-1]) + "." + partes[-1]

    return Decimal(texto)


def sha256_arquivo(caminho: Path) -> str:
    return sha256(caminho.read_bytes()).hexdigest()


def porta_livre(host: str) -> int:
    with socket.socket(
        socket.AF_INET,
        socket.SOCK_STREAM,
    ) as sock:
        sock.bind((host, 0))
        return int(sock.getsockname()[1])


def porta_aberta(host: str, porta: int) -> bool:
    try:
        with socket.create_connection(
            (host, porta),
            timeout=1,
        ):
            return True
    except OSError:
        return False


def gravar_csv(
    caminho: Path,
    colunas: list[str],
    registros: list[tuple],
) -> None:
    temporario = caminho.with_suffix(
        caminho.suffix + ".tmp"
    )

    with temporario.open(
        "w",
        encoding="utf-8-sig",
        newline="",
    ) as arquivo:
        escritor = csv.writer(
            arquivo,
            delimiter=",",
            quoting=csv.QUOTE_MINIMAL,
            lineterminator="\n",
        )

        escritor.writerow(colunas)

        for registro in registros:
            escritor.writerow([
                "" if valor is None else valor
                for valor in registro
            ])

    temporario.replace(caminho)


env = ler_env(ENV_FILE)

obrigatorias = [
    "VPS_HOST",
    "VPS_PORT",
    "VPS_USER",
    "VPS_SSH_KEY_PATH",
    "POSTGRES_REMOTE_HOST",
    "POSTGRES_REMOTE_PORT",
    "POSTGRES_USER",
    "POSTGRES_PASSWORD_FILE",
    "POSTGRES_DB_ANALISES",
]

faltantes = [
    chave
    for chave in obrigatorias
    if not env.get(chave)
]

if faltantes:
    raise RuntimeError(
        "Variáveis ausentes no .env: "
        + ", ".join(faltantes)
    )

ssh_host = env["VPS_HOST"]
ssh_port = int(env["VPS_PORT"])
ssh_user = env["VPS_USER"]
ssh_key = Path(env["VPS_SSH_KEY_PATH"])

remote_host = env["POSTGRES_REMOTE_HOST"]
remote_port = int(env["POSTGRES_REMOTE_PORT"])

postgres_user = env["POSTGRES_USER"]
database = env["POSTGRES_DB_ANALISES"]

password_file = Path(
    env["POSTGRES_PASSWORD_FILE"]
)

if not ssh_key.is_file():
    raise FileNotFoundError(
        f"Chave SSH não encontrada: {ssh_key}"
    )

if not password_file.is_file():
    raise FileNotFoundError(
        f"Arquivo de senha não encontrado: {password_file}"
    )

postgres_password = password_file.read_text(
    encoding="utf-8",
    errors="strict",
).rstrip("\r\n")

if not postgres_password:
    raise RuntimeError(
        "O arquivo privado de senha está vazio."
    )

ssh_executavel = shutil.which("ssh")

if not ssh_executavel:
    raise RuntimeError(
        "Executável SSH não encontrado."
    )

local_host = "127.0.0.1"
local_port = porta_livre(local_host)

tunel = None
conexao = None

status = (
    "ERRO_MATERIALIZACAO_EXPORTACAO_TABELA_3_4_V01"
)

erro_final = ""
registros_transformados = []
mapeamentos_campos = Counter()
resumo_anos = []
registros_historico = []
registros_atual = []

try:
    comando_ssh = [
        ssh_executavel,
        "-N",
        "-o",
        "BatchMode=yes",
        "-o",
        "ExitOnForwardFailure=yes",
        "-o",
        "StrictHostKeyChecking=accept-new",
        "-o",
        "ServerAliveInterval=30",
        "-o",
        "ServerAliveCountMax=3",
        "-i",
        str(ssh_key),
        "-p",
        str(ssh_port),
        "-L",
        (
            f"{local_host}:{local_port}:"
            f"{remote_host}:{remote_port}"
        ),
        f"{ssh_user}@{ssh_host}",
    ]

    tunel = subprocess.Popen(
        comando_ssh,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        text=True,
    )

    limite = time.time() + 20

    while time.time() < limite:
        if porta_aberta(local_host, local_port):
            break

        if tunel.poll() is not None:
            mensagem = (
                tunel.stderr.read().strip()
                if tunel.stderr
                else "SSH encerrado inesperadamente."
            )

            raise RuntimeError(
                f"Falha no túnel SSH: {mensagem}"
            )

        time.sleep(0.5)

    if not porta_aberta(local_host, local_port):
        raise TimeoutError(
            "Tempo esgotado ao abrir túnel SSH."
        )

    conexao = psycopg.connect(
        host=local_host,
        port=local_port,
        dbname=database,
        user=postgres_user,
        password=postgres_password,
        sslmode="disable",
        connect_timeout=20,
        application_name="anp_materializacao_tabela_3_4_v01",
    )

    with conexao.cursor() as cursor:
        cursor.execute("""
            SELECT
                current_database(),
                current_user
        """)

        banco_atual, usuario_atual = cursor.fetchone()

        if banco_atual != "analises_db":
            raise RuntimeError(
                f"Banco incorreto: {banco_atual}"
            )

        cursor.execute("""
            SELECT
                r.id,
                r.ano_edicao,
                r.arquivo_origem,
                r.linha_origem,
                a.sha256_arquivo,
                r.dados
            FROM anp_raw.registros_secao_03_v01 AS r
            JOIN anp_raw.arquivos_secao_03_v01 AS a
              ON a.arquivo_origem = r.arquivo_origem
            WHERE r.identificador_tabela = 'tabela_3_4'
            ORDER BY
                r.ano_edicao,
                r.linha_origem
        """)

        registros_raw = cursor.fetchall()

        if not registros_raw:
            raise RuntimeError(
                "Nenhum registro raw localizado para tabela_3_4."
            )

        erros_extracao = []
        registros_preparados = []
        exclusoes_nao_dados = []

        for (
            id_raw,
            ano_edicao,
            arquivo_origem,
            linha_origem,
            hash_arquivo,
            dados,
        ) in registros_raw:

            if isinstance(dados, str):
                dados = json.loads(dados)

            (
                distribuidora,
                participacao_original,
                chave_distribuidora,
                chave_participacao,
            ) = localizar_campos(dados)

            mapeamentos_campos[
                (
                    ano_edicao,
                    chave_distribuidora,
                    chave_participacao,
                )
            ] += 1

            if distribuidora is None:
                exclusoes_nao_dados.append({
                    "id_raw": id_raw,
                    "ano_edicao": ano_edicao,
                    "linha_origem": linha_origem,
                    "motivo": "distribuidora_nao_localizada",
                    "dados": dados,
                })
                continue

            if participacao_original is None:
                exclusoes_nao_dados.append({
                    "id_raw": id_raw,
                    "ano_edicao": ano_edicao,
                    "linha_origem": linha_origem,
                    "distribuidora": distribuidora,
                    "motivo": "linha_sem_valor_numerico",
                    "dados": dados,
                })
                continue

            try:
                valor_original = converter_decimal(
                    participacao_original
                )
            except InvalidOperation:
                erros_extracao.append(
                    f"id_raw={id_raw}: valor inválido "
                    f"{participacao_original!r}"
                )
                continue

            if valor_original < 0:
                erros_extracao.append(
                    f"id_raw={id_raw}: valor negativo "
                    f"{valor_original}"
                )
                continue

            registros_preparados.append((
                id_raw,
                ano_edicao,
                distribuidora.strip(),
                normalizar_distribuidora(
                    distribuidora
                ),
                participacao_original,
                valor_original,
                arquivo_origem,
                linha_origem,
                hash_arquivo,
            ))

        if erros_extracao:
            raise RuntimeError(
                "Falhas na preparação: "
                + " | ".join(erros_extracao[:20])
            )

        valores_por_ano = {}

        for registro in registros_preparados:
            ano_edicao = registro[1]
            valor_original = registro[5]

            valores_por_ano.setdefault(
                ano_edicao,
                []
            ).append(valor_original)

        escala_por_ano = {}
        soma_original_por_ano = {}
        soma_percentual_por_ano = {}

        for ano_edicao, valores in sorted(
            valores_por_ano.items()
        ):
            soma_original = sum(
                valores,
                Decimal("0"),
            )

            if soma_original <= Decimal("2"):
                escala = "fracao_0_a_1"
                soma_percentual = (
                    soma_original * Decimal("100")
                )
            else:
                escala = "percentual_0_a_100"
                soma_percentual = soma_original

            if not (
                Decimal("90")
                <= soma_percentual
                <= Decimal("110")
            ):
                raise RuntimeError(
                    "Soma anual fora da faixa esperada: "
                    f"ano={ano_edicao};"
                    f"soma_original={soma_original};"
                    f"soma_percentual={soma_percentual};"
                    f"escala={escala}"
                )

            escala_por_ano[ano_edicao] = escala
            soma_original_por_ano[
                ano_edicao
            ] = soma_original
            soma_percentual_por_ano[
                ano_edicao
            ] = soma_percentual

        erros_transformacao = []

        for registro in registros_preparados:
            (
                id_raw,
                ano_edicao,
                distribuidora_original,
                distribuidora_normalizada,
                participacao_original,
                valor_original,
                arquivo_origem,
                linha_origem,
                hash_arquivo,
            ) = registro

            escala = escala_por_ano[ano_edicao]

            if escala == "fracao_0_a_1":
                fracao = valor_original
                percentual = (
                    valor_original * Decimal("100")
                )
            else:
                percentual = valor_original
                fracao = (
                    valor_original / Decimal("100")
                )

            if percentual < 0 or percentual > 100:
                erros_transformacao.append(
                    f"id_raw={id_raw}: "
                    f"percentual fora da faixa "
                    f"{percentual};"
                    f"ano={ano_edicao};"
                    f"escala={escala}"
                )
                continue

            registros_transformados.append((
                id_raw,
                ano_edicao,
                distribuidora_original,
                distribuidora_normalizada,
                participacao_original,
                fracao,
                percentual,
                escala,
                arquivo_origem,
                linha_origem,
                hash_arquivo,
            ))

        if erros_transformacao:
            raise RuntimeError(
                "Falhas na transformação: "
                + " | ".join(
                    erros_transformacao[:20]
                )
            )

        print(
            f"REGISTROS_RAW={len(registros_raw)}"
        )
        print(
            "REGISTROS_PREPARADOS="
            f"{len(registros_preparados)}"
        )
        print(
            "REGISTROS_EXCLUIDOS_NAO_DADOS="
            f"{len(exclusoes_nao_dados)}"
        )

        for ano_edicao in sorted(escala_por_ano):
            print(
                "ESCALA_ANO="
                f"{ano_edicao};"
                f"escala={escala_por_ano[ano_edicao]};"
                f"soma_original="
                f"{soma_original_por_ano[ano_edicao]};"
                f"soma_percentual="
                f"{soma_percentual_por_ano[ano_edicao]}"
            )

        anos = {
            registro[1]
            for registro in registros_transformados
        }

        if len(anos) != 8:
            raise RuntimeError(
                f"Quantidade de anos inesperada: {len(anos)}"
            )

        cursor.execute("""
            DROP VIEW IF EXISTS
                anp_mart.vw_participacao_distribuidoras_diesel_atual_v01
        """)

        cursor.execute("""
            DROP VIEW IF EXISTS
                anp_mart.vw_participacao_distribuidoras_diesel_historico_v01
        """)

        cursor.execute("""
            DROP VIEW IF EXISTS
                anp_mart.vw_resumo_participacao_distribuidoras_diesel_v01
        """)

        cursor.execute("""
            DROP TABLE IF EXISTS
                anp_stage.participacao_distribuidoras_diesel_v01
                CASCADE
        """)

        cursor.execute("""
            CREATE TABLE
                anp_stage.participacao_distribuidoras_diesel_v01 (
                    id_raw bigint PRIMARY KEY,
                    ano_edicao smallint NOT NULL,
                    distribuidora_original text NOT NULL,
                    distribuidora_normalizada text NOT NULL,
                    participacao_original text NOT NULL,
                    participacao_fracao numeric(20,12) NOT NULL,
                    participacao_percentual numeric(20,8) NOT NULL,
                    escala_origem text NOT NULL,
                    arquivo_origem text NOT NULL,
                    linha_origem integer NOT NULL,
                    sha256_arquivo char(64) NOT NULL,
                    materializado_em timestamptz NOT NULL
                        DEFAULT now()
                )
        """)

        cursor.executemany("""
            INSERT INTO
                anp_stage.participacao_distribuidoras_diesel_v01 (
                    id_raw,
                    ano_edicao,
                    distribuidora_original,
                    distribuidora_normalizada,
                    participacao_original,
                    participacao_fracao,
                    participacao_percentual,
                    escala_origem,
                    arquivo_origem,
                    linha_origem,
                    sha256_arquivo
                )
            VALUES (
                %s, %s, %s, %s, %s,
                %s, %s, %s, %s, %s, %s
            )
        """, registros_transformados)

        cursor.execute("""
            CREATE INDEX
                ix_participacao_distribuidoras_diesel_v01_ano
            ON
                anp_stage.participacao_distribuidoras_diesel_v01
                (ano_edicao)
        """)

        cursor.execute("""
            CREATE INDEX
                ix_participacao_distribuidoras_diesel_v01_distribuidora
            ON
                anp_stage.participacao_distribuidoras_diesel_v01
                (distribuidora_normalizada)
        """)

        cursor.execute("""
            CREATE INDEX
                ix_participacao_distribuidoras_diesel_v01_ano_pct
            ON
                anp_stage.participacao_distribuidoras_diesel_v01
                (ano_edicao, participacao_percentual DESC)
        """)

        cursor.execute("""
            CREATE OR REPLACE VIEW
                anp_mart.vw_participacao_distribuidoras_diesel_historico_v01
            AS
            SELECT
                ano_edicao,
                distribuidora_original AS distribuidora,
                distribuidora_normalizada,
                participacao_fracao,
                participacao_percentual,
                DENSE_RANK() OVER (
                    PARTITION BY ano_edicao
                    ORDER BY participacao_percentual DESC
                ) AS posicao_no_ano,
                arquivo_origem,
                linha_origem,
                sha256_arquivo
            FROM
                anp_stage.participacao_distribuidoras_diesel_v01
        """)

        cursor.execute("""
            CREATE OR REPLACE VIEW
                anp_mart.vw_participacao_distribuidoras_diesel_atual_v01
            AS
            SELECT *
            FROM
                anp_mart.vw_participacao_distribuidoras_diesel_historico_v01
            WHERE ano_edicao = (
                SELECT MAX(ano_edicao)
                FROM
                    anp_stage.participacao_distribuidoras_diesel_v01
            )
        """)

        cursor.execute("""
            CREATE OR REPLACE VIEW
                anp_mart.vw_resumo_participacao_distribuidoras_diesel_v01
            AS
            SELECT
                ano_edicao,
                COUNT(*) AS qtd_distribuidoras,
                SUM(participacao_percentual)
                    AS soma_participacao_percentual,
                MAX(participacao_percentual)
                    AS maior_participacao_percentual
            FROM
                anp_stage.participacao_distribuidoras_diesel_v01
            GROUP BY ano_edicao
        """)

        cursor.execute("""
            SELECT
                COUNT(*) AS registros,
                COUNT(DISTINCT ano_edicao) AS anos,
                COUNT(*) FILTER (
                    WHERE distribuidora_original IS NULL
                ) AS distribuidoras_nulas,
                COUNT(*) FILTER (
                    WHERE participacao_percentual IS NULL
                ) AS participacoes_nulas,
                COUNT(*) FILTER (
                    WHERE participacao_percentual < 0
                       OR participacao_percentual > 100
                ) AS valores_fora_faixa
            FROM
                anp_stage.participacao_distribuidoras_diesel_v01
        """)

        (
            qtd_registros,
            qtd_anos,
            qtd_distribuidoras_nulas,
            qtd_participacoes_nulas,
            qtd_fora_faixa,
        ) = cursor.fetchone()

        if not all([
            qtd_registros > 0,
            qtd_anos == 8,
            qtd_distribuidoras_nulas == 0,
            qtd_participacoes_nulas == 0,
            qtd_fora_faixa == 0,
        ]):
            raise RuntimeError(
                "Validação da stage não aprovada."
            )

        cursor.execute("""
            SELECT
                ano_edicao,
                qtd_distribuidoras,
                soma_participacao_percentual,
                maior_participacao_percentual
            FROM
                anp_mart.vw_resumo_participacao_distribuidoras_diesel_v01
            ORDER BY ano_edicao
        """)

        resumo_anos = cursor.fetchall()

        cursor.execute("""
            SELECT
                ano_edicao,
                posicao_no_ano,
                distribuidora,
                distribuidora_normalizada,
                participacao_fracao,
                participacao_percentual,
                arquivo_origem,
                linha_origem,
                sha256_arquivo
            FROM
                anp_mart.vw_participacao_distribuidoras_diesel_historico_v01
            ORDER BY
                ano_edicao,
                posicao_no_ano,
                distribuidora
        """)

        registros_historico = cursor.fetchall()

        cursor.execute("""
            SELECT
                ano_edicao,
                posicao_no_ano,
                distribuidora,
                distribuidora_normalizada,
                participacao_fracao,
                participacao_percentual,
                arquivo_origem,
                linha_origem,
                sha256_arquivo
            FROM
                anp_mart.vw_participacao_distribuidoras_diesel_atual_v01
            ORDER BY
                posicao_no_ano,
                distribuidora
        """)

        registros_atual = cursor.fetchall()

        detalhes_auditoria = {
            "origem": (
                "anp_raw.registros_secao_03_v01"
            ),
            "stage": (
                "anp_stage."
                "participacao_distribuidoras_diesel_v01"
            ),
            "mart_historico": (
                "anp_mart."
                "vw_participacao_distribuidoras_diesel_historico_v01"
            ),
            "mart_atual": (
                "anp_mart."
                "vw_participacao_distribuidoras_diesel_atual_v01"
            ),
            "registros": qtd_registros,
            "anos": qtd_anos,
            "mapeamentos_campos": [
                {
                    "ano": ano,
                    "campo_distribuidora": campo_distribuidora,
                    "campo_participacao": campo_participacao,
                    "registros": quantidade,
                }
                for (
                    ano,
                    campo_distribuidora,
                    campo_participacao,
                ), quantidade in sorted(
                    mapeamentos_campos.items()
                )
            ],
        }

        cursor.execute("""
            INSERT INTO anp_audit.execucoes_carga (
                projeto,
                etapa,
                secao,
                versao,
                status,
                iniciado_em,
                finalizado_em,
                qtd_arquivos,
                qtd_registros,
                qtd_erros,
                detalhes
            )
            VALUES (
                %s, %s, %s, %s, %s,
                %s, %s, %s, %s, %s, %s
            )
        """, (
            "anp_anuario_estatistico",
            "materializacao_exportacao_tabela_3_4",
            "03",
            "v01",
            (
                "APROVADO_MATERIALIZACAO_EXPORTACAO_"
                "TABELA_3_4_SECAO_03_V01"
            ),
            INICIO,
            datetime.now(timezone.utc),
            len({
                registro[8]
                for registro in registros_transformados
            }),
            qtd_registros,
            0,
            Jsonb(detalhes_auditoria),
        ))

    conexao.commit()

    colunas_exportacao = [
        "ano_edicao",
        "posicao_no_ano",
        "distribuidora",
        "distribuidora_normalizada",
        "participacao_fracao",
        "participacao_percentual",
        "arquivo_origem",
        "linha_origem",
        "sha256_arquivo",
    ]

    gravar_csv(
        EXPORT_HISTORICO,
        colunas_exportacao,
        registros_historico,
    )

    gravar_csv(
        EXPORT_ATUAL,
        colunas_exportacao,
        registros_atual,
    )

    arquivos_manifesto = [
        (
            EXPORT_HISTORICO.name,
            len(registros_historico),
            sha256_arquivo(EXPORT_HISTORICO),
            "mart_historico",
        ),
        (
            EXPORT_ATUAL.name,
            len(registros_atual),
            sha256_arquivo(EXPORT_ATUAL),
            "mart_edicao_atual",
        ),
    ]

    gravar_csv(
        MANIFESTO,
        [
            "arquivo",
            "qtd_registros",
            "sha256",
            "conteudo",
        ],
        arquivos_manifesto,
    )

    status = (
        "APROVADO_MATERIALIZACAO_EXPORTACAO_"
        "TABELA_3_4_SECAO_03_V01"
    )

except Exception as exc:
    erro_final = (
        f"{type(exc).__name__}: {exc}"
    )

    if conexao is not None:
        conexao.rollback()

finally:
    if conexao is not None:
        conexao.close()

    if tunel is not None and tunel.poll() is None:
        tunel.terminate()

        try:
            tunel.wait(timeout=5)
        except subprocess.TimeoutExpired:
            tunel.kill()


linhas_relatorio = [
    "BLOCO 03D - MATERIALIZACAO E EXPORTACAO DA TABELA 3.4",
    "",
    f"STATUS={status}",
    "BANCO=analises_db",
    "ORIGEM=anp_raw.registros_secao_03_v01",
    (
        "STAGE="
        "anp_stage.participacao_distribuidoras_diesel_v01"
    ),
    (
        "MART_HISTORICO="
        "anp_mart."
        "vw_participacao_distribuidoras_diesel_historico_v01"
    ),
    (
        "MART_ATUAL="
        "anp_mart."
        "vw_participacao_distribuidoras_diesel_atual_v01"
    ),
    f"REGISTROS_STAGE={len(registros_transformados)}",
    f"REGISTROS_EXPORT_HISTORICO={len(registros_historico)}",
    f"REGISTROS_EXPORT_ATUAL={len(registros_atual)}",
    f"QTD_ANOS={len(resumo_anos)}",
    f"ERRO_FINAL={erro_final}",
    "MATERIAL_ORIGINAL_ALTERADO=false",
    "",
    f"EXPORT_HISTORICO={EXPORT_HISTORICO}",
    f"EXPORT_ATUAL={EXPORT_ATUAL}",
    f"MANIFESTO={MANIFESTO}",
    "",
    "RESUMO_POR_ANO:",
]

for (
    ano,
    qtd_distribuidoras,
    soma_percentual,
    maior_percentual,
) in resumo_anos:
    linhas_relatorio.append(
        f"{ano};"
        f"qtd_distribuidoras={qtd_distribuidoras};"
        f"soma_percentual={soma_percentual};"
        f"maior_percentual={maior_percentual}"
    )

RELATORIO.write_text(
    "\n".join(linhas_relatorio) + "\n",
    encoding="utf-8",
)

print("\n".join(linhas_relatorio))
print()
print(f"RELATORIO={RELATORIO}")

sys.exit(
    0
    if status.startswith("APROVADO_")
    else 1
)
