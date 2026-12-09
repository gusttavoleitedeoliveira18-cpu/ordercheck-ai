# OrderCheck AI

Sistema inteligente de análise e validação de pedidos — projeto final da Trilha de Inteligência Artificial (Desafio 08).

Aplicação web que usa IA (Google Gemini) para transformar pedidos escritos em texto livre em itens de um catálogo de
revestimentos e aponta inconsistências antes da aprovação. **A decisão final é sempre humana.**

> Todos os dados (catálogo, clientes e pedidos) são fictícios. Não insira dados reais: no plano gratuito do Gemini o
> texto enviado pode ser usado pelo Google para melhorar seus produtos.

## Funcionalidades

| Requisito | Onde |
|---|---|
| RF01 Catálogo editável | página **Catálogo** |
| RF02 Pedido por formulário | página **Novo pedido**, seção 2 |
| RF03 Extração de texto livre por IA | página **Novo pedido**, seção 1 |
| RF04 Cálculos sem IA | `services/validator.py` |
| RF05 Regras R1–R7 | `services/validator.py` |
| RF06 Análise por IA | `services/ai_service.py` |
| RF07 Revisão e aprovação/rejeição humana | página **Novo pedido**, seção 4 |
| RF08 Painel e relatório exportável | página **Pedidos** (CSV e relatório `.md`) |

### Regras de validação (determinísticas)

| Regra | Verificação | Resultado |
|---|---|---|
| R1 | Cliente e pelo menos um item | Bloqueio |
| R2 | Quantidade maior que zero | Bloqueio do item |
| R3 | Produto existe e está ativo | Pendência |
| R4 | Unidade igual à do catálogo | Pendência |
| R5 | Preço difere mais de 10% da referência | Pendência |
| R6 | Desconto acima de 15% | Pendência |
| R7 | Produto repetido | Alerta |
| IA | Sugestão da IA não confirmada pelo funcionário | Bloqueio |

Pedidos com bloqueio não podem ser aprovados. Pedidos com pendência só são aprovados depois que o funcionário marca que
conferiu as pendências.

## Como executar localmente

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .streamlit/secrets.toml.example .streamlit/secrets.toml   # e cole sua chave do Gemini
streamlit run app.py
```

Sem a chave, o app abre normalmente: a extração e a análise por IA mostram “IA indisponível” e as regras continuam
funcionando (teste T09).

## Testes

```bash
python -m pytest
```

- `tests/test_validator.py`: T01 a T05 do plano de testes, mais R4, R6, R7 e itens não confirmados.
- `tests/test_ai_service.py`: validação do JSON da IA, nova tentativa com JSON inválido e falha da API, com cliente
  simulado (não gasta cota da API).

## Publicação no Streamlit Community Cloud

1. Envie o projeto para um repositório no GitHub (o `secrets.toml` fica de fora pelo `.gitignore`).
2. Em <https://share.streamlit.io>, crie o app apontando para o repositório, branch `main` e arquivo `app.py`.
3. Em **Advanced settings → Secrets**, cole: `GEMINI_API_KEY = "sua-chave"`.
4. Acesse o endereço público e confira as funções principais.

## Estrutura

```
ordercheck-ai/
├── app.py                  # navegação, página inicial e aviso de IA
├── pages/
│   ├── 1_Novo_pedido.py
│   ├── 2_Pedidos.py
│   └── 3_Catalogo.py
├── services/
│   ├── ai_service.py       # chamadas ao Gemini e validação do JSON
│   ├── validator.py        # cálculos e regras R1–R7
│   ├── report.py           # relatório .md e planilha .csv
│   ├── estado.py           # sessão, secrets e barra lateral
│   └── ui.py               # identidade visual (estilos, etapas, selos)
├── assets/                 # logo e ícone
├── data/catalogo.csv       # catálogo fictício
├── tests/
├── requirements.txt
└── README.md
```

## Limitações

- Os pedidos ficam na sessão do navegador (somem ao recarregar a página); exporte o CSV ou os relatórios.
- Edições do catálogo valem só para a sessão.
- A análise por IA depende da cota do plano gratuito do Gemini.
