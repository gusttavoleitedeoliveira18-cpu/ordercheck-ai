"""Consulta e edição do catálogo de produtos de referência."""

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

from services.estado import carregar_catalogo_padrao
from services.ui import cabecalho, rodape

cabecalho(
    "Catálogo de produtos",
    "Produtos de referência usados pela IA e pelas regras. Catálogo fictício: as alterações valem só para esta "
    "sessão — baixe o CSV para guardá-las.",
    rotulo="Catálogo",
)

_cat = st.session_state.catalogo
k1, k2, k3 = st.columns(3)
k1.metric("Produtos", len(_cat))
k2.metric("Ativos", int(_cat["ativo"].sum()))
k3.metric("Inativos", int((~_cat["ativo"].astype(bool)).sum()))
st.write("")

st.session_state.setdefault("catalogo_versao", 0)

editado = st.data_editor(
    st.session_state.catalogo,
    key=f"catalogo_{st.session_state.catalogo_versao}",
    num_rows="dynamic",
    hide_index=True,
    width="stretch",
    column_config={
        "codigo": st.column_config.TextColumn("Código", required=True, max_chars=12),
        "descricao": st.column_config.TextColumn("Descrição", required=True, width="large"),
        "unidade": st.column_config.SelectboxColumn("Unidade", options=["m²", "m", "cx", "sc", "pç", "un", "pct", "kg"], required=True),
        "preco_referencia": st.column_config.NumberColumn("Preço de referência (R$)", min_value=0.01, step=0.01, format="%.2f", required=True),
        "ativo": st.column_config.CheckboxColumn("Ativo", default=True),
    },
)


def problemas(tabela: pd.DataFrame) -> list[str]:
    erros = []
    codigos = tabela["codigo"].fillna("").astype(str).str.strip().str.upper()
    if (codigos == "").any():
        erros.append("Há produtos sem código.")
    repetidos = sorted(set(codigos[codigos.duplicated() & (codigos != "")]))
    if repetidos:
        erros.append("Códigos repetidos: " + ", ".join(repetidos) + ".")
    if tabela["descricao"].fillna("").astype(str).str.strip().eq("").any():
        erros.append("Há produtos sem descrição.")
    if tabela["unidade"].fillna("").astype(str).str.strip().eq("").any():
        erros.append("Há produtos sem unidade.")
    precos = pd.to_numeric(tabela["preco_referencia"], errors="coerce")
    if precos.isna().any() or (precos <= 0).any():
        erros.append("Todo produto precisa de preço de referência maior que zero.")
    return erros


c1, c2, c3, _ = st.columns([1, 1.2, 1, 0.8])
with c1:
    if st.button("Salvar alterações", type="primary", width="stretch", icon=":material/save:"):
        erros = problemas(editado)
        if erros:
            for e in erros:
                st.error(e)
        else:
            novo = editado.copy()
            novo["codigo"] = novo["codigo"].astype(str).str.strip().str.upper()
            novo["ativo"] = novo["ativo"].fillna(True).astype(bool)
            st.session_state.catalogo = novo.reset_index(drop=True)
            st.session_state.catalogo_versao += 1
            st.toast("Catálogo atualizado para esta sessão.", icon=":material/task_alt:")
            st.rerun()
with c2:
    if st.button("Restaurar original", width="stretch", icon=":material/restart_alt:"):
        st.session_state.catalogo = carregar_catalogo_padrao()
        st.session_state.catalogo_versao += 1
        st.rerun()
with c3:
    st.download_button(
        "Baixar CSV",
        data=st.session_state.catalogo.to_csv(index=False).encode("utf-8-sig"),
        file_name="catalogo.csv",
        mime="text/csv",
        width="stretch",
        icon=":material/download:",
    )

rodape()
