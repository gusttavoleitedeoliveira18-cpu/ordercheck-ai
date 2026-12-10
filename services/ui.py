"""Identidade visual: estilos, cabeçalhos, etapas e selos de status."""

from __future__ import annotations

from html import escape
from pathlib import Path

import streamlit as st

PASTA_ASSETS = Path(__file__).resolve().parent.parent / "assets"

_CSS = """
<style>
:root {
  --oc-primary: #1D4ED8;
  --oc-primary-soft: #EFF6FF;
  --oc-ink: #0F172A;
  --oc-muted: #64748B;
  --oc-border: #E2E8F0;
  --oc-soft: #F8FAFC;
}

/* Remove elementos padrão do Streamlit que não fazem parte do produto */
#MainMenu, footer, [data-testid="stDecoration"], [data-testid="stAppDeployButton"] { display: none !important; }
header[data-testid="stHeader"] { background: transparent; }

.block-container { max-width: 1180px; padding-top: 2.2rem; padding-bottom: 3rem; }

/* Cabeçalho de página */
.oc-eyebrow { color: var(--oc-primary); font-size: .78rem; font-weight: 600; letter-spacing: .08em; text-transform: uppercase; margin-bottom: .35rem; }
.oc-title { color: var(--oc-ink); font-size: 1.9rem; font-weight: 700; line-height: 1.2; margin: 0 0 .35rem 0; }
.oc-subtitle { color: var(--oc-muted); font-size: 1rem; margin: 0 0 1.4rem 0; max-width: 760px; }

/* Etapas */
.oc-step { display: flex; gap: .85rem; align-items: flex-start; margin: .2rem 0 .9rem 0; }
.oc-step-num { flex: 0 0 auto; width: 1.9rem; height: 1.9rem; border-radius: 999px; background: var(--oc-primary); color: #fff;
  font-weight: 600; font-size: .9rem; display: flex; align-items: center; justify-content: center; margin-top: .1rem; }
.oc-step-title { color: var(--oc-ink); font-weight: 600; font-size: 1.08rem; line-height: 1.3; }
.oc-step-desc { color: var(--oc-muted); font-size: .88rem; margin-top: .1rem; }

/* Linha de progresso */
.oc-progress { display: flex; gap: .5rem; margin: 0 0 1.4rem 0; flex-wrap: wrap; }
.oc-progress-item { flex: 1 1 0; min-width: 150px; border-top: 3px solid var(--oc-border); padding-top: .5rem; color: var(--oc-muted); font-size: .82rem; }
.oc-progress-item b { display: block; color: var(--oc-muted); font-weight: 600; font-size: .86rem; }
.oc-progress-item.done { border-color: #16A34A; }
.oc-progress-item.done b { color: #15803D; }
.oc-progress-item.active { border-color: var(--oc-primary); }
.oc-progress-item.active b { color: var(--oc-primary); }

/* Selos */
.oc-badge { display: inline-flex; align-items: center; gap: .35rem; padding: .18rem .6rem; border-radius: 999px;
  font-size: .78rem; font-weight: 600; border: 1px solid transparent; white-space: nowrap; }
.oc-badge::before { content: ""; width: .45rem; height: .45rem; border-radius: 999px; background: currentColor; }
.oc-ok { color: #15803D; background: #F0FDF4; border-color: #BBF7D0; }
.oc-warn { color: #B45309; background: #FFFBEB; border-color: #FDE68A; }
.oc-err { color: #B91C1C; background: #FEF2F2; border-color: #FECACA; }
.oc-info { color: #1D4ED8; background: #EFF6FF; border-color: #BFDBFE; }
.oc-neutral { color: #475569; background: #F1F5F9; border-color: #E2E8F0; }

/* Métricas em cartões */
[data-testid="stMetric"] { background: #fff; border: 1px solid var(--oc-border); border-radius: 12px; padding: 14px 18px; }
[data-testid="stMetricLabel"] p { color: var(--oc-muted); font-size: .82rem; font-weight: 500; }
[data-testid="stMetricValue"] { font-size: 1.45rem; font-weight: 700; color: var(--oc-ink); }

/* Cartões de conteúdo */
.oc-card { border: 1px solid var(--oc-border); border-radius: 12px; padding: 1.1rem 1.2rem; background: #fff; height: 100%; }
.oc-card h4 { margin: .2rem 0 .35rem 0; font-size: 1rem; color: var(--oc-ink); }
.oc-card p, .oc-card li { color: var(--oc-muted); font-size: .9rem; margin: 0; }
.oc-card ul { padding-left: 1.1rem; margin: .3rem 0 0 0; }
.oc-card .oc-card-icon { font-size: .78rem; font-weight: 700; color: var(--oc-primary); letter-spacing: .06em; }

.oc-hero { background: linear-gradient(135deg, #0F172A 0%, #1E3A8A 100%); border-radius: 16px; padding: 2.2rem 2.4rem; color: #E2E8F0; margin-bottom: 1.4rem; }
.oc-hero h1 { color: #fff; font-size: 2.1rem; font-weight: 700; margin: .3rem 0 .6rem 0; padding: 0; }
.oc-hero p { color: #CBD5E1; font-size: 1.02rem; max-width: 700px; margin: 0; }
.oc-hero .oc-eyebrow { color: #93C5FD; }

.oc-footer { color: var(--oc-muted); font-size: .78rem; border-top: 1px solid var(--oc-border); margin-top: 2.5rem; padding-top: .9rem; }

/* Barra lateral */
[data-testid="stSidebar"] .oc-side-note { color: #94A3B8; font-size: .76rem; line-height: 1.45; }
</style>
"""


def aplicar_estilo() -> None:
    icone = PASTA_ASSETS / "icone.svg"
    st.set_page_config(page_title="OrderCheck AI", page_icon=str(icone), layout="wide")
    st.markdown(_CSS, unsafe_allow_html=True)
    logo = PASTA_ASSETS / "logo.svg"
    if logo.exists():
        st.logo(str(logo), icon_image=str(icone) if icone.exists() else None, size="large")


def cabecalho(titulo: str, subtitulo: str = "", rotulo: str = "") -> None:
    html = ""
    if rotulo:
        html += f'<div class="oc-eyebrow">{escape(rotulo)}</div>'
    html += f'<div class="oc-title">{escape(titulo)}</div>'
    if subtitulo:
        html += f'<p class="oc-subtitle">{escape(subtitulo)}</p>'
    st.markdown(html, unsafe_allow_html=True)


def etapa(numero: int, titulo: str, descricao: str = "") -> None:
    st.markdown(
        f'<div class="oc-step"><div class="oc-step-num">{numero}</div><div>'
        f'<div class="oc-step-title">{escape(titulo)}</div>'
        + (f'<div class="oc-step-desc">{escape(descricao)}</div>' if descricao else "")
        + "</div></div>",
        unsafe_allow_html=True,
    )


def progresso(etapas: list[tuple[str, str, str]]) -> None:
    """etapas: lista de (titulo, descricao, estado) com estado em done/active/todo."""
    itens = "".join(
        f'<div class="oc-progress-item {estado}"><b>{escape(t)}</b>{escape(d)}</div>' for t, d, estado in etapas
    )
    st.markdown(f'<div class="oc-progress">{itens}</div>', unsafe_allow_html=True)


def selo(texto: str, tipo: str = "neutral") -> str:
    return f'<span class="oc-badge oc-{tipo}">{escape(texto)}</span>'


def cartao(titulo: str, corpo_html: str, rotulo: str = "") -> None:
    st.markdown(
        '<div class="oc-card">'
        + (f'<div class="oc-card-icon">{escape(rotulo)}</div>' if rotulo else "")
        + f"<h4>{escape(titulo)}</h4>{corpo_html}</div>",
        unsafe_allow_html=True,
    )


def rodape() -> None:
    st.markdown(
        '<div class="oc-footer">OrderCheck AI · Projeto acadêmico (Desafio 08) · Dados fictícios de demonstração · '
        "As sugestões geradas por IA podem conter erros e são sempre revisadas por uma pessoa.</div>",
        unsafe_allow_html=True,
    )
