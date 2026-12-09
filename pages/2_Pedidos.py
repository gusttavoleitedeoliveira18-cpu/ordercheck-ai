"""Painel com os pedidos da sessão, filtro por status e exportação."""

import sys
from pathlib import Path

# Garante que a pasta do projeto esteja no caminho de importação,
# mesmo que a página seja aberta diretamente (ex.: no Streamlit Cloud).
_RAIZ = str(Path(__file__).resolve().parent.parent)
if _RAIZ not in sys.path:
    sys.path.insert(0, _RAIZ)

from services.estado import iniciar_sessao  # noqa: E402

iniciar_sessao()

import pandas as pd
import streamlit as st

from services.report import brl, pedidos_csv, relatorio_markdown

st.title("Pedidos da sessão")
st.caption("Os pedidos ficam guardados apenas nesta sessão do navegador. Exporte a planilha ou os relatórios para guardá-los.")

pedidos: list[dict] = st.session_state.pedidos

if not pedidos:
    st.info("Nenhum pedido registrado ainda.", icon="📭")
    st.page_link("pages/1_Novo_pedido.py", label="Registrar um novo pedido", icon="📝")
    st.stop()

aprovados = [p for p in pedidos if p["status"] == "Aprovado"]
rejeitados = [p for p in pedidos if p["status"] == "Rejeitado"]
m1, m2, m3, m4 = st.columns(4)
m1.metric("Pedidos", len(pedidos))
m2.metric("Aprovados", len(aprovados))
m3.metric("Rejeitados", len(rejeitados))
m4.metric("Valor aprovado", brl(sum(p["total"] for p in aprovados)))

f1, f2 = st.columns([2, 1], vertical_alignment="bottom")
with f1:
    filtro = st.multiselect("Filtrar por status", ["Aprovado", "Rejeitado"], default=["Aprovado", "Rejeitado"])
filtrados = [p for p in pedidos if p["status"] in filtro]
with f2:
    st.download_button(
        "Exportar pedidos filtrados (.csv)",
        data=pedidos_csv(filtrados),
        file_name="ordercheck_pedidos.csv",
        mime="text/csv",
        disabled=not filtrados,
        width="stretch",
    )

ICONE = {"Aprovado": "✅ Aprovado", "Rejeitado": "❌ Rejeitado"}
st.dataframe(
    pd.DataFrame(
        [
            {
                "Pedido": p["id"],
                "Cliente": p["cliente"] or "—",
                "Data": p["data"],
                "Itens": len(p["linhas"]),
                "Total": brl(p["total"]),
                "Regras": p["situacao_regras"],
                "Pendências": len(p["ocorrencias"]),
                "Status": ICONE.get(p["status"], p["status"]),
                "Decidido em": p["decidido_em"],
            }
            for p in reversed(filtrados)
        ]
    ),
    hide_index=True,
    width="stretch",
)

if filtrados:
    st.subheader("Detalhes")
    ids = [p["id"] for p in reversed(filtrados)]
    escolhido = st.selectbox("Pedido", ids)
    pedido = next(p for p in pedidos if p["id"] == escolhido)
    relatorio = relatorio_markdown(pedido)
    st.download_button(
        f"Baixar relatório do {escolhido} (.md)",
        data=relatorio,
        file_name=f"relatorio_{escolhido}.md",
        mime="text/markdown",
    )
    with st.container(border=True):
        st.markdown(relatorio)
