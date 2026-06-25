# Configuração do ambiente

O pipeline utiliza variáveis de ambiente para localizar o espaço de trabalho e os arquivos privados.

## ANP_BASE_DIR

Todos os scripts utilizam a variável ANP_BASE_DIR.

Git Bash:

    export ANP_BASE_DIR="/e/portfolio_vps"

PowerShell:

    $env:ANP_BASE_DIR = "E:/portfolio_vps"

A raiz informada deve conter as pastas de aplicações e de dados utilizadas pelo pipeline.

## ANP_ENV_FILE

O script de materialização da Tabela 3.4 utiliza também a variável ANP_ENV_FILE.

Git Bash:

    export ANP_ENV_FILE="/c/caminho/privado/anp_pipeline.env"

Quando ANP_ENV_FILE não é definida, o script procura um arquivo .env diretamente em ANP_BASE_DIR.

O conteúdo esperado está documentado em .env.example.

## Senha do PostgreSQL

A senha não é gravada diretamente no código nem no arquivo principal de configuração.

POSTGRES_PASSWORD_FILE deve apontar para um arquivo privado que contenha somente a senha do PostgreSQL.

## Instalação

Git Bash no Windows:

    python -m venv .venv
    source .venv/Scripts/activate
    python -m pip install --upgrade pip
    pip install -r requirements.txt

## Execução

Cada etapa está implementada como script independente.

Exemplo:

    python scripts/01_inventariar_links_anp.py

A ordem das etapas está descrita na documentação de arquitetura do projeto.
