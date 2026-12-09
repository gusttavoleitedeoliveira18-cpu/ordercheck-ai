"""OrderCheck AI — página inicial e navegação."""

import streamlit as st

from services.estado import AVISO_DADOS, AVISO_IA, barra_lateral, chave_api, iniciar_sessao

st.set_page_config(page_title="OrderCheck AI", page_icon="🧾", layout="wide")


def inicio() -> None:
    st.title("OrderCheck AI")
    st.subheader("Análise e validação de pedidos com apoio de Inteligência Artificial")

    st.info(AVISO_IA, icon="🤖")
    st.warning(AVISO_DADOS, icon="🔒")

    st.markdown(
        """
Cenário de demonstração: uma loja de revestimentos recebe pedidos escritos de forma
informal, como *"quero 50 m² do porcelanato branco acetinado e 3 cx de rejunte cinza"*.
O OrderCheck AI ajuda o vendedor a transformar esse texto em itens do catálogo e
aponta inconsistências antes da aprovação.

### Como funciona
1. Cole o texto do pedido ou preencha o formulário.
2. A IA extrai os itens e sugere os produtos do catálogo.
3. Você confere e ajusta os itens — sugestões incertas ficam **não confirmadas**.
4. O sistema calcula os valores e aplica as regras R1 a R7 (sem IA).
5. A IA explica as pendências em linguagem simples e resume o pedido.
6. Você aprova ou rejeita. O pedido vai para o painel e o relatório pode ser exportado.
"""
    )

    col1, col2 = st.columns(2)
    with col1:
        st.markdown("#### O que é feito por regras (código)")
        st.markdown(
            "- Cálculo de subtotal, desconto e total\n"
            "- R1 Campos obrigatórios\n- R2 Quantidade maior que zero\n"
            "- R3 Produto existe e está ativo\n- R4 Unidade igual à do catálogo\n"
            "- R5 Preço até 10% da referência\n- R6 Desconto até 15%\n- R7 Produto repetido"
        )
    with col2:
        st.markdown("#### O que é feito por IA (Gemini)")
        st.markdown(
            "- Extrair itens de texto livre\n- Sugerir o produto do catálogo\n"
            "- Explicar as pendências\n- Resumir o pedido\n\n"
            "A IA **não decide** se o pedido está correto."
        )

    st.divider()
    if st.button("Começar um novo pedido", type="primary"):
        st.switch_page(PAGINA_NOVO)
    st.caption(
        "Limitações desta versão: os pedidos ficam apenas na sessão do navegador (exporte o relatório "
        "para guardá-los) e as edições do catálogo valem só para a sessão atual."
        + ("" if chave_api() else " A chave do Gemini não está configurada: a extração e a análise por IA estão indisponíveis.")
    )


iniciar_sessao()
PAGINA_NOVO = st.Page("pages/1_Novo_pedido.py", title="Novo pedido", icon="📝")
navegacao = st.navigation(
    [
        st.Page(inicio, title="Início", icon="🏠", default=True),
        PAGINA_NOVO,
        st.Page("pages/2_Pedidos.py", title="Pedidos", icon="📋"),
        st.Page("pages/3_Catalogo.py", title="Catálogo", icon="📦"),
    ]
)
barra_lateral()
navegacao.run()
