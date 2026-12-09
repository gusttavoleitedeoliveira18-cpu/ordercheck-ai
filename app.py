"""OrderCheck AI — página inicial e navegação."""

from pathlib import Path

import streamlit as st

from services.estado import barra_lateral, chave_api, iniciar_sessao
from services.report import brl
from services.ui import aplicar_estilo, cartao, rodape, selo

st.set_page_config(page_title="OrderCheck AI", page_icon=str(Path(__file__).parent / "assets" / "icone.svg"), layout="wide")


def inicio() -> None:
    st.markdown(
        """
<div class="oc-hero">
  <div class="oc-eyebrow">Conferência inteligente de pedidos</div>
  <h1>Pedidos conferidos em minutos, com a decisão final nas suas mãos.</h1>
  <p>O OrderCheck AI transforma mensagens informais de clientes em itens do catálogo, valida preços,
  unidades e descontos por regras e explica cada pendência em linguagem simples.</p>
</div>
""",
        unsafe_allow_html=True,
    )

    c1, c2, _ = st.columns([1.1, 1, 2.4])
    if c1.button("Conferir novo pedido", type="primary", icon=":material/add:", width="stretch"):
        st.switch_page(PAGINA_NOVO)
    if c2.button("Ver pedidos", icon=":material/receipt_long:", width="stretch"):
        st.switch_page(PAGINA_PEDIDOS)

    st.write("")
    pedidos = st.session_state.pedidos
    aprovados = [p for p in pedidos if p["status"] == "Aprovado"]
    catalogo = st.session_state.catalogo
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Pedidos conferidos", len(pedidos))
    m2.metric("Aprovados", len(aprovados))
    m3.metric("Valor aprovado", brl(sum(p["total"] for p in aprovados)))
    m4.metric("Produtos ativos", int(catalogo["ativo"].sum()))

    st.write("")
    st.subheader("Como funciona")
    passos = [
        ("01", "Receba o pedido", "Cole a mensagem do cliente ou preencha o formulário."),
        ("02", "A IA interpreta", "Itens extraídos e relacionados ao catálogo, com nível de confiança."),
        ("03", "As regras validam", "Cálculos, preços, unidades e descontos conferidos por código."),
        ("04", "Você decide", "Revise as pendências e aprove ou rejeite com um clique."),
    ]
    for coluna, (num, titulo, texto) in zip(st.columns(4), passos):
        with coluna:
            cartao(titulo, f"<p>{texto}</p>", rotulo=f"ETAPA {num}")

    st.write("")
    col_regras, col_ia = st.columns(2)
    with col_regras:
        cartao(
            "Regras determinísticas",
            "<ul><li>R1 Campos obrigatórios</li><li>R2 Quantidade maior que zero</li>"
            "<li>R3 Produto existe e está ativo</li><li>R4 Unidade igual à do catálogo</li>"
            "<li>R5 Preço até 10% da referência</li><li>R6 Desconto até 15%</li><li>R7 Produto repetido</li></ul>",
            rotulo="CÓDIGO · SEMPRE O MESMO RESULTADO",
        )
    with col_ia:
        status = selo("Conectada", "ok") if chave_api() else selo("Indisponível — chave não configurada", "warn")
        cartao(
            "Inteligência Artificial",
            "<ul><li>Extrai itens de mensagens em texto livre</li><li>Sugere o produto correspondente do catálogo</li>"
            "<li>Explica as pendências em linguagem simples</li><li>Resume o pedido para a revisão</li></ul>"
            f"<p style='margin-top:.7rem'>Google Gemini &nbsp;{status}</p>",
            rotulo="GOOGLE GEMINI · APOIO À DECISÃO",
        )

    st.write("")
    st.info(
        "A IA não aprova pedidos: sugestões com confiança média ou baixa ficam marcadas como não confirmadas, "
        "e a aprovação final é sempre de uma pessoa. Use apenas dados fictícios.",
        icon=":material/verified_user:",
    )
    rodape()


iniciar_sessao()
aplicar_estilo()
PAGINA_NOVO = st.Page("pages/1_Novo_pedido.py", title="Novo pedido", icon=":material/edit_note:")
PAGINA_PEDIDOS = st.Page("pages/2_Pedidos.py", title="Pedidos", icon=":material/receipt_long:")
navegacao = st.navigation(
    [
        st.Page(inicio, title="Início", icon=":material/home:", default=True),
        PAGINA_NOVO,
        PAGINA_PEDIDOS,
        st.Page("pages/3_Catalogo.py", title="Catálogo", icon=":material/inventory_2:"),
    ]
)
barra_lateral()
navegacao.run()
