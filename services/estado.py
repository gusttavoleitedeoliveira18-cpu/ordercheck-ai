"""Estado da sessão e elementos comuns a todas as páginas."""

from __future__ import annotations

import os
from pathlib import Path

import pandas as pd
import streamlit as st

from services.ai_service import MODELO_PADRAO

CAMINHO_CATALOGO = Path(__file__).resolve().parent.parent / "data" / "catalogo.csv"

AVISO_IA = (
    "Parte da análise é feita por Inteligência Artificial (Google Gemini) e pode conter erros. "
    "As sugestões precisam ser conferidas; a aprovação final é sempre do funcionário."
)
AVISO_DADOS = (
    "Use apenas dados fictícios. No plano gratuito do Gemini, o texto enviado pode ser usado "
    "pelo Google para melhorar seus produtos. Não insira dados reais ou confidenciais."
)


def carregar_catalogo_padrao() -> pd.DataFrame:
    catalogo = pd.read_csv(CAMINHO_CATALOGO, dtype={"codigo": str})
    catalogo["ativo"] = catalogo["ativo"].astype(str).str.lower().isin(["true", "1", "sim"])
    return catalogo


def iniciar_sessao() -> None:
    if "catalogo" not in st.session_state:
        st.session_state.catalogo = carregar_catalogo_padrao()
    st.session_state.setdefault("pedidos", [])
    st.session_state.setdefault("proximo_id", 1)


def chave_api() -> str | None:
    try:
        chave = st.secrets.get("GEMINI_API_KEY")
    except Exception:  # noqa: BLE001 - sem secrets.toml
        chave = None
    return chave or os.environ.get("GEMINI_API_KEY") or None


def modelo_ia() -> str:
    try:
        modelo = st.secrets.get("GEMINI_MODEL")
    except Exception:  # noqa: BLE001
        modelo = None
    return modelo or os.environ.get("GEMINI_MODEL") or MODELO_PADRAO


def barra_lateral() -> None:
    with st.sidebar:
        st.markdown("**OrderCheck AI**")
        if chave_api():
            st.success("IA conectada", icon="✅")
        else:
            st.warning(
                "IA indisponível: chave do Gemini não configurada. As validações por regras continuam funcionando.",
                icon="⚠️",
            )
        st.caption(AVISO_IA)
        st.caption(AVISO_DADOS)
