# ANP Anuário Estatístico — Pipeline de Dados
<img width="1774" height="405" alt="ChatGPT Image 20 de jun  de 2026, 16_19_35 - Copia" src="https://github.com/user-attachments/assets/5552d2b2-1aea-454b-8006-290b9f1ae6e3" />

Pipeline público desenvolvido no ecossistema **Israel The Sheep** para inventário, obtenção, diagnóstico, tratamento, validação, materialização e preparação de dados do **Anuário Estatístico Brasileiro do Petróleo, Gás Natural e Biocombustíveis**, publicado pela Agência Nacional do Petróleo, Gás Natural e Biocombustíveis — ANP.

## Ecossistema público do projeto

Este trabalho integra diferentes plataformas públicas, cada uma com uma função específica no processo de publicação, documentação e análise dos dados.

* **Dashboard no Tableau Public:** [Acessar visualização](https://public.tableau.com/app/profile/israel.sheep/viz/ANP-leodieselv1_0/Principal?publish=yes)
* **Dataset no Kaggle:** [Acessar conjunto de dados](https://www.kaggle.com/datasets/israelthesheep/brazil-diesel-distributor-shares-20182025/data)
* **Notebook no Kaggle:** [Acessar análise reproduzível](https://www.kaggle.com/code/israelthesheep/brazilian-diesel-distributor-shares)
* **Repositório no GitHub:** [Acessar código-fonte](https://github.com/israelthesheep/app_anp_anuario_pipeline)
* **Artigo no Medium:** [Acessar artigo](https://github.com/israelthesheep/app_anp_anuario_pipeline)

O pipeline publicado neste repositório é responsável pelo inventário, tratamento, validação, materialização e preparação dos dados utilizados nas demais plataformas.


## Identidade do projeto

- **Organização responsável:** Israel The Sheep
- **Responsável técnico e mantenedor:** Igor Vasconcellos
- **Fonte pública original:** Agência Nacional do Petróleo, Gás Natural e Biocombustíveis — ANP
- **Linguagem principal:** Python
- **Banco utilizado nas etapas de materialização:** PostgreSQL
- **Licença do código:** MIT

## Objetivo

O projeto transforma uma coleção histórica de arquivos públicos da ANP em um processo reproduzível, documentado e auditável.

O pipeline foi construído para:

- inventariar páginas, links e recursos anuais;
- baixar e validar arquivos disponibilizados pela ANP;
- identificar diferenças estruturais entre edições;
- preservar a proveniência dos registros;
- tratar variações de cabeçalhos, escalas e nomenclaturas;
- materializar conjuntos analíticos em PostgreSQL;
- gerar artefatos públicos para análise e reutilização;
- registrar decisões, testes e resultados de qualidade.

## Escopo atualmente implementado

O repositório reúne scripts utilizados no processamento das edições de 2018 a 2025, incluindo etapas relacionadas às seções:

1. Panorama internacional;
2. Indústria nacional do petróleo e do gás natural;
3. Comercialização.

Entre os produtos construídos está a série histórica da **Tabela 3.4 — Participação das distribuidoras nas vendas nacionais de óleo diesel**.

## Natureza do repositório

Este repositório contém o código do pipeline.

Os arquivos originais da ANP, bases materializadas, credenciais, logs operacionais, relatórios internos completos e demais artefatos locais não são armazenados aqui.

Os dados públicos derivados são distribuídos separadamente nos canais públicos do projeto Israel The Sheep.

## Estrutura

    app_anp_anuario_pipeline/
    ├── docs/
    │   ├── 00_decisoes_iniciais.md
    │   ├── 01_arquitetura_projeto_anp.md
    │   └── CONFIGURACAO.md
    ├── logs/
    │   └── .gitkeep
    ├── scripts/
    │   ├── materializacao/
    │   ├── publicacao/
    │   └── demais etapas do pipeline
    ├── tmp_local/
    │   └── .gitkeep
    ├── .env.example
    ├── .gitignore
    ├── AUTHORS.md
    ├── LICENSE
    ├── README.md
    └── requirements.txt

## Requisitos

- Python 3.12 ou versão compatível;
- acesso aos arquivos públicos da ANP;
- PostgreSQL para as etapas de carga e materialização;
- acesso SSH quando a infraestrutura utilizada exigir túnel;
- variável de ambiente `ANP_BASE_DIR`;
- variável `ANP_ENV_FILE` nas etapas que utilizam configuração privada.

## Instalação

No Git Bash para Windows:

    python -m venv .venv
    source .venv/Scripts/activate
    python -m pip install --upgrade pip
    pip install -r requirements.txt

## Configuração do diretório-base

Todos os scripts utilizam a variável `ANP_BASE_DIR`.

Exemplo no Git Bash:

    export ANP_BASE_DIR="/e/portfolio_vps"

Exemplo no PowerShell:

    $env:ANP_BASE_DIR = "E:/portfolio_vps"

A organização das pastas abaixo dessa raiz deve ser compatível com a arquitetura documentada no projeto.

## Configuração privada

O script de materialização da Tabela 3.4 utiliza a variável `ANP_ENV_FILE`.

Exemplo:

    export ANP_ENV_FILE="/c/caminho/privado/anp_pipeline.env"

O modelo de configuração está disponível em `.env.example`.

Nenhuma senha, token, chave SSH ou credencial real deve ser armazenada neste repositório.

A senha do PostgreSQL é lida de um arquivo externo indicado por `POSTGRES_PASSWORD_FILE`.

## Execução

Cada etapa foi implementada como um script independente.

Exemplo:

    python scripts/01_inventariar_links_anp.py

A execução integral deve respeitar a sequência descrita nos documentos de arquitetura e nas decisões técnicas do projeto.

Os scripts não formam uma aplicação de interface gráfica nem um comando único de instalação. Eles representam etapas sucessivas de um pipeline de engenharia e curadoria de dados.

## Princípios técnicos

O desenvolvimento segue os seguintes princípios:

- dados públicos permanecem públicos;
- o dado original não é alterado;
- transformações devem ser rastreáveis;
- decisões de curadoria devem ser documentadas;
- versões históricas relevantes devem ser preservadas;
- diagnósticos devem anteceder correções;
- credenciais devem permanecer fora do código;
- a publicação deve conter apenas artefatos apropriados ao uso público.

## Proveniência

A origem primária dos dados é a ANP.

Os scripts deste repositório realizam operações de inventário, download, validação, transformação e materialização sobre recursos públicos disponibilizados pela instituição.

A publicação deste código não implica vínculo institucional, representação oficial ou endosso da ANP.

## Responsabilidade técnica

O projeto é publicado pela organização **Israel The Sheep**.

A responsabilidade técnica pelo desenvolvimento, arquitetura, tratamento dos dados, validação, documentação e manutenção é de **Igor Vasconcellos**.

## Licença

O código-fonte está disponível sob a licença MIT.

Consulte o arquivo `LICENSE`.

## Aviso

Este repositório é disponibilizado para fins educacionais, técnicos, científicos e de transparência metodológica.

Os usuários devem consultar as fontes oficiais da ANP antes de utilizar os dados em decisões regulatórias, jurídicas, financeiras ou operacionais.
