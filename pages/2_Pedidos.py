"""Painel com os pedidos da sessão, filtro por status e exportação."""

import sys
from pathlib import Path

# Garante que a pasta do projeto esteja no caminho de importação,
# mesmo que a página seja aberta diretamente (ex.: no Streamlit Cloud).
_RAIZ = str(Path(__file__).resolve().parent.parent)
if _RAIZ not in sys.path:
    sys.path.insert(0, _RAIZ)

from services.estado import iniciar_sessao  # noqa: E402
from services.ui import aplicar_estilo  # noqa: E402

iniciar_sessao()
aplicar_estilo()

import pandas as pd
import streamlit as st

from services.report import brl, pedidos_csv, relatorio_markdown

from services.ui import cabecalho, rodape, selo

cabecalho(
    "Pedidos conferidos",
    "Acompanhe as decisões desta sessão, filtre por status e exporte a planilha ou o relatório de cada pedido.",
    rotulo="Painel",
)

pedidos: list[dict] = st.session_state.pedidos

if not pedidos:
    with st.container(border=True):
        st.markdown("**Nenhum pedido conferido ainda.**")
        st.caption("Os pedidos aprovados ou rejeitados aparecem aqui. Eles ficam guardados apenas nesta sessão do navegador.")
        st.page_link("pages/1_Novo_pedido.py", label="Conferir um novo pedido", icon=":material/add:")
    rodape()
    st.stop()

aprovados = [p for p in pedidos if p["status"] == "Aprovado"]
rejeitados = [p for p in pedidos if p["status"] == "Rejeitado"]
m1, m2, m3, m4 = st.columns(4)
m1.metric("Pedidos", len(pedidos))
m2.metric("Aprovados", len(aprovados))
m3.metric("Rejeitados", len(rejeitados))
m4.metric("Valor aprovado", brl(sum(p["total"] for p in aprovados)))

st.write("")
with st.container(border=True):
    f1, f2 = st.columns([2, 1], vertical_alignment="bottom")
    with f1:
        filtro = st.segmented_control(
            "Status", ["Aprovado", "Rejeitado"], selection_mode="multi", default=["Aprovado", "Rejeitado"]
        )
    filtrados = [p for p in pedidos if p["status"] in (filtro or [])]
    with f2:
        st.download_button(
            "Exportar planilha (.csv)",
            data=pedidos_csv(filtrados),
            file_name="ordercheck_pedidos.csv",
            mime="text/csv",
            disabled=not filtrados,
            width="stretch",
            icon=":material/download:",
        )

    st.dataframe(
        pd.DataFrame(
            [
                {
                    "Pedido": p["id"],
                    "Cliente": p["cliente"] or "—",
                    "Data": p["data"],
                    "Itens": len(p["linhas"]),
                    "Total": p["total"],
                    "Regras": p["situacao_regras"],
                    "Pendências": len(p["ocorrencias"]),
                    "Status": p["status"],
                    "Decidido em": p["decidido_em"],
                }
                for p in reversed(filtrados)
            ],
            columns=["Pedido", "Cliente", "Data", "Itens", "Total", "Regras", "Pendências", "Status", "Decidido em"],
        ),
        hide_index=True,
        width="stretch",
        column_config={"Total": st.column_config.NumberColumn("Total", format="R$ %.2f")},
    )

if filtrados:
    st.write("")
    with st.container(border=True):
        ids = [p["id"] for p in reversed(filtrados)]
        c1, c2 = st.columns([2, 1], vertical_alignment="bottom")
        escolhido = c1.selectbox("Detalhes do pedido", ids)
        pedido = next(p for p in pedidos if p["id"] == escolhido)
        relatorio = relatorio_markdown(pedido)
        c2.download_button(
            "Baixar relatório",
            data=relatorio,
            file_name=f"relatorio_{escolhido}.md",
            mime="text/markdown",
            width="stretch",
            icon=":material/description:",
        )
        tipo = "ok" if pedido["status"] == "Aprovado" else "err"
        st.markdown(
            f"<div style='margin:.4rem 0 .2rem 0'>{selo(pedido['status'], tipo)} &nbsp;"
            f"<b>{pedido['id']}</b> · {pedido['cliente'] or '—'} · {brl(pedido['total'])}</div>",
            unsafe_allow_html=True,
        )
        with st.expander("Ver relatório completo", expanded=False):
            st.markdown(relatorio)

rodape()
