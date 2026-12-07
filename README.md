
# RevOps Analytics | Asksuite

Projeto desenvolvido para o teste técnico de Analista de Revenue Operations Pleno da Asksuite.

## Objetivo

Construir uma solução automatizada de análise de dados capaz de responder as perguntas da diretoria sobre o Forecast e trazer insights para as equipes de CS e Produto.

## Documentação técnica

Disponibilizei uma documentação complementar, na pasta docs, apresentando as decisões, metodologias, regras de elegibilidade, tratamentos de qualidade, análises estatísticas, reconciliação financeira, entre outras ações durante o desenvolvimento do projeto.

## Dashboard

[Acessar dashboard interativo](https://asksuite-revops-neto.streamlit.app/)

O dashboard está organizado em quatro páginas:

- **Sales Forecast:** previsão de receita e impacto da qualidade dos dados.
- **Customer Satisfaction:** análise de NPS com consulta direta à API.
- **Customer Health:** análise da relação entre satisfação, utilização, churn e upsell.
- **Revenue Risk:** exposição financeira e forecast ajustado pela saúde dos clientes.

## Tecnologias utilizadas

- Python 3.11
- Pandas e NumPy
- SciPy
- Requests
- Jupyter Notebook
- Plotly
- Streamlit
- Git e GitHub Actions

## Arquitetura

O projeto utiliza uma arquitetura de dados organizada em três camadas:

- **Bronze:** armazenamento dos dados brutos extraídos da API.
- **Silver:** dados tratados, padronizados e acompanhados de indicadores de qualidade.
- **Gold:** dados consolidados e agregações analíticas para consumo pelo dashboard.

O pipeline é orquestrado pelo script `run_pipeline.py` e executado em ambiente de nuvem através do GitHub Actions.

## Estrutura do projeto

```text
asksuite_technical_test/
├── .github/workflows/   # Automação
├── .streamlit/          # Configurações do dashboard
├── assets/              # Recursos visuais
├── dashboard/           # Páginas do dashboard
├── data/
│   ├── bronze/          # Dados brutos
│   ├── silver/          # Dados tratados
│   └── gold/            # Dados analíticos
├── docs/                # Documentação
├── logs/                # Logs de execução
├── notebooks/           # Análises exploratórias
├── src/                 # Scripts de ETL e análise
├── app.py               # Aplicação Streamlit
├── run_pipeline.py      # Orquestração do pipeline
├── requirements.txt     # Dependências
└── README.md
```

Os diretórios de dados e logs são gerados durante a execução e não são versionados.

## Execução local

### 1. Clonar o repositório

```bash
git clone https://github.com/netopoluceno/asksuite_technical_test.git
cd asksuite_technical_test
```

### 2. Criar o ambiente virtual

```bash
python -m venv .venv
```

Ativação no Windows:

```powershell
.venv\Scripts\Activate.ps1
```

Ativação no Linux ou macOS:

```bash
source .venv/bin/activate
```

### 3. Instalar as dependências

```bash
pip install -r requirements.txt
```

### 4. Configurar as variáveis de ambiente

Criar um arquivo `.env` na raiz do projeto:

```env
API_BASE_URL=<url_da_api>
API_USER=<usuario>
API_PASSWORD=<senha>
GOLD_SOURCE=local
```

As credenciais devem ser obtidas junto ao responsável pela API e não devem ser versionadas.

### 5. Executar o pipeline

```bash
python run_pipeline.py
```

### 6. Executar o dashboard

```bash
streamlit run app.py
```

## Automação

O GitHub Actions está configurado para executar o pipeline:

- Semanalmente, às segundas-feiras, às 07h15 (horário de Brasília).
- Automaticamente após alterações nos arquivos do pipeline.
- Manualmente, sob demanda.

O pipeline possui controle de falhas, logs de execução e validação das saídas Gold.

As execuções bem-sucedidas disponibilizam os seguintes artifacts:

| Artifact | Conteúdo |
|---|---|
| `revops-silver` | Bases tratadas e registros de qualidade. |
| `revops-gold` | Bases analíticas consolidadas. |
| `pipeline-logs` | Logs de execução. |

A execução manual e a execução automática por push foram validadas. O disparo por agendamento encontra-se em validação operacional.

## Integração com Streamlit Cloud

As páginas analíticas consomem o artifact Gold da última execução bem-sucedida do GitHub Actions, utilizando cache de cinco minutos.

Para consumo remoto, são utilizadas as variáveis adicionais:

```env
GOLD_SOURCE=github
GITHUB_REPO=netopoluceno/asksuite_technical_test
GITHUB_ARTIFACT_TOKEN=<token>
```

A página Customer Satisfaction realiza consultas diretamente à API de NPS, de forma independente do pipeline agendado.

## Autor

Edvaldo José Poluceno Neto