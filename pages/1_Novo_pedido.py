"""Novo pedido: texto livre ou formulário, extração por IA, validação, análise e decisão humana."""

import sys
from pathlib import Path

# Garante que a pasta do projeto esteja no caminho de importação,
# mesmo que a página seja aberta diretamente (ex.: no Streamlit Cloud).
_RAIZ = str(Path(__file__).resolve().parent.parent)
if _RAIZ not in sys.path:
    sys.path.insert(0, _RAIZ)

from services.estado import iniciar_sessao  # noqa: E402

iniciar_sessao()


import json
from datetime import date, datetime

import pandas as pd
import streamlit as st

from services.ai_service import IAIndisponivel, analisar_pedido, extrair_itens
from services.estado import AVISO_IA, chave_api, modelo_ia
from services.report import brl, relatorio_markdown
from services.validator import (
    ALERTA,
    BLOQUEIO,
    PENDENCIA,
    Pedido,
    itens_de_tabela,
    normalizar_unidade,
    validar_pedido,
)

UNIDADES = ["m²", "m", "cx", "sc", "pç", "un", "pct", "kg"]
SEPARADOR = " — "
COLUNAS = ["confirmado", "texto_original", "produto", "quantidade", "unidade", "preco_unitario", "desconto_pct", "observacao_ia"]

EXEMPLOS = {
    "Pedido simples (exemplo do planejamento)": "Bom dia, preciso de 50m do piso branco acetinado e 3 cx de rejunte cinza",
    "Pedido completo": (
        "Oi, aqui é a Marina Souza (cliente fictícia). Quero fechar: 32 m² do porcelanato amadeirado carvalho, "
        "12 sacos de argamassa AC3 cinza, 4 caixas de rejunte flexível cinza grafite e 2 pacotes de espaçador 2mm. Obrigada!"
    ),
    "Pedido incompleto": "Manda aquele porcelanato calacata e o rodapé branco, e também um pouco de argamassa",
}

catalogo: pd.DataFrame = st.session_state.catalogo


# ---------- Funções auxiliares ----------


def rotulo(codigo: str) -> str | None:
    linha = catalogo[catalogo["codigo"].str.upper() == str(codigo).upper()]
    if linha.empty:
        return None
    produto = linha.iloc[0]
    sufixo = "" if bool(produto["ativo"]) else " [inativo]"
    return f"{produto['codigo']}{SEPARADOR}{produto['descricao']}{sufixo}"


def codigo_de(produto: object) -> str | None:
    if produto is None or (isinstance(produto, float) and pd.isna(produto)) or not str(produto).strip():
        return None
    return str(produto).split(SEPARADOR)[0].strip()


def tabela_vazia() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "confirmado": pd.Series(dtype="bool"),
            "texto_original": pd.Series(dtype="object"),
            "produto": pd.Series(dtype="object"),
            "quantidade": pd.Series(dtype="float"),
            "unidade": pd.Series(dtype="object"),
            "preco_unitario": pd.Series(dtype="float"),
            "desconto_pct": pd.Series(dtype="float"),
            "observacao_ia": pd.Series(dtype="object"),
        }
    )


def limpar_rascunho() -> None:
    for chave in ["f_texto", "f_cliente", "f_data", "f_obs", "extracao", "resultado", "f_ciente", "f_motivo"]:
        st.session_state.pop(chave, None)
    st.session_state.rascunho_itens = tabela_vazia()
    st.session_state.editor_versao = st.session_state.get("editor_versao", 0) + 1


def registros_da_tabela(tabela: pd.DataFrame) -> list[dict]:
    registros = []
    for r in tabela.to_dict("records"):
        r = {k: (v.item() if hasattr(v, "item") else v) for k, v in r.items()}  # numpy -> Python
        r = {k: (None if isinstance(v, float) and pd.isna(v) else v) for k, v in r.items()}
        r["codigo"] = codigo_de(r.get("produto"))
        registros.append(r)
    return registros


def completar_com_catalogo(tabela: pd.DataFrame) -> pd.DataFrame:
    """Preenche unidade e preço em branco com os valores do catálogo (o funcionário pode alterar)."""
    tabela = tabela.copy()
    for i, linha in tabela.iterrows():
        codigo = codigo_de(linha.get("produto"))
        if not codigo:
            continue
        produto = catalogo[catalogo["codigo"].str.upper() == codigo.upper()]
        if produto.empty:
            continue
        if pd.isna(linha.get("preco_unitario")):
            tabela.at[i, "preco_unitario"] = float(produto.iloc[0]["preco_referencia"])
        if not isinstance(linha.get("unidade"), str) or not linha.get("unidade").strip():
            tabela.at[i, "unidade"] = produto.iloc[0]["unidade"]
        if pd.isna(linha.get("desconto_pct")):
            tabela.at[i, "desconto_pct"] = 0.0
        if pd.isna(linha.get("confirmado")):
            tabela.at[i, "confirmado"] = True
    return tabela


def assinatura(cliente, data_pedido, obs, tabela: pd.DataFrame) -> str:
    return json.dumps([cliente, str(data_pedido), obs, registros_da_tabela(tabela)], default=str, sort_keys=True)


NIVEL_ROTULO = {BLOQUEIO: "⛔ Bloqueio", PENDENCIA: "⚠️ Pendência", ALERTA: "ℹ️ Alerta"}


# ---------- Página ----------

st.session_state.setdefault("rascunho_itens", tabela_vazia())
st.session_state.setdefault("editor_versao", 0)

st.title("Novo pedido")
st.caption(AVISO_IA)

if st.session_state.pop("mensagem_sucesso", None):
    st.success(st.session_state.pop("mensagem_texto", "Pedido registrado."), icon="✅")
    st.page_link("pages/2_Pedidos.py", label="Ver painel de pedidos", icon="📋")

# 1. Texto livre ------------------------------------------------------------
st.header("1. Texto do pedido (opcional)", divider="gray")
col_ex, col_btn = st.columns([3, 1], vertical_alignment="bottom")
with col_ex:
    exemplo = st.selectbox("Exemplos fictícios", list(EXEMPLOS), index=None, placeholder="Escolha um exemplo para testar")
with col_btn:
    if st.button("Usar exemplo", disabled=exemplo is None, width="stretch"):
        st.session_state.f_texto = EXEMPLOS[exemplo]

texto = st.text_area(
    "Cole aqui a mensagem recebida do cliente",
    key="f_texto",
    height=110,
    placeholder="Ex.: Bom dia, preciso de 50 m² do porcelanato branco acetinado e 3 cx de rejunte cinza",
    help="A IA vai identificar os itens e sugerir os produtos do catálogo. Use somente dados fictícios.",
)

if st.button("Extrair itens com IA", type="primary", disabled=not (texto or "").strip()):
    with st.spinner("A IA está lendo o pedido..."):
        try:
            extracao = extrair_itens(texto, catalogo, chave_api(), modelo_ia())
        except IAIndisponivel as erro:
            st.error(f"Análise por IA indisponível: {erro} Preencha os itens manualmente no formulário abaixo.", icon="⚠️")
            if getattr(erro, "detalhe", ""):
                with st.expander("Detalhe técnico do erro"):
                    st.code(erro.detalhe, language=None)
        else:
            linhas = []
            for item in extracao.itens:
                confirmado = item.confianca == "alta" and item.codigo_sugerido is not None
                obs = f"Confiança {item.confianca}" + (f": {item.observacao}" if item.observacao else "")
                linhas.append(
                    {
                        "confirmado": confirmado,
                        "texto_original": item.texto_original,
                        "produto": rotulo(item.codigo_sugerido) if item.codigo_sugerido else None,
                        "quantidade": item.quantidade,
                        "unidade": normalizar_unidade(item.unidade) or None,
                        "preco_unitario": None,
                        "desconto_pct": 0.0,
                        "observacao_ia": obs,
                    }
                )
            tabela = pd.concat([tabela_vazia(), pd.DataFrame(linhas, columns=COLUNAS)], ignore_index=True)
            st.session_state.rascunho_itens = completar_com_catalogo(tabela)
            st.session_state.editor_versao += 1
            st.session_state.extracao = extracao.model_dump()
            if extracao.cliente and not st.session_state.get("f_cliente"):
                st.session_state.f_cliente = extracao.cliente
            st.session_state.pop("resultado", None)

if extracao := st.session_state.get("extracao"):
    with st.container(border=True):
        st.markdown("**Resultado da extração** · _gerado por IA, confira antes de seguir_")
        if extracao.get("resumo"):
            st.write(extracao["resumo"])
        if extracao.get("informacoes_ausentes"):
            st.warning("Informações ausentes no texto: " + ", ".join(extracao["informacoes_ausentes"]), icon="❔")
        nao_confirmados = sum(1 for i in extracao.get("itens", []) if not (i["confianca"] == "alta" and i["codigo_sugerido"]))
        if nao_confirmados:
            st.info(
                f"{nao_confirmados} item(ns) sugerido(s) com confiança média ou baixa ficaram **não confirmados**. "
                "Escolha o produto correto e marque a coluna “Confirmado”.",
                icon="👉",
            )

# 2. Formulário ---------------------------------------------------------------
st.header("2. Dados do pedido", divider="gray")
c1, c2 = st.columns([2, 1])
with c1:
    cliente = st.text_input("Cliente *", key="f_cliente", placeholder="Nome do cliente (fictício)")
with c2:
    data_pedido = st.date_input("Data do pedido", key="f_data", value=date.today(), format="DD/MM/YYYY")
observacoes = st.text_input("Observações", key="f_obs", placeholder="Ex.: entrega na obra, retirar na loja...")

st.markdown("**Itens do pedido** \\* — adicione linhas pelo botão **+** abaixo da tabela.")
st.caption("Preço e unidade em branco são preenchidos com os valores do catálogo ao validar.")
opcoes_produto = [rotulo(c) for c in catalogo["codigo"]]
itens_editados = st.data_editor(
    st.session_state.rascunho_itens,
    key=f"editor_{st.session_state.editor_versao}",
    num_rows="dynamic",
    width="stretch",
    hide_index=True,
    column_order=COLUNAS,
    column_config={
        "confirmado": st.column_config.CheckboxColumn("Confirmado", help="Marque após conferir o produto sugerido", default=True),
        "texto_original": st.column_config.TextColumn("Texto original", disabled=True),
        "produto": st.column_config.SelectboxColumn("Produto do catálogo", options=opcoes_produto, width="large"),
        "quantidade": st.column_config.NumberColumn("Quantidade", step=0.01, format="%.2f"),
        "unidade": st.column_config.SelectboxColumn("Unidade", options=UNIDADES),
        "preco_unitario": st.column_config.NumberColumn("Preço unit. (R$)", step=0.01, format="%.2f"),
        "desconto_pct": st.column_config.NumberColumn("Desconto (%)", step=0.5, format="%.1f", default=0.0),
        "observacao_ia": st.column_config.TextColumn("Observação da IA", disabled=True, width="medium"),
    },
)

assinatura_atual = assinatura(cliente, data_pedido, observacoes, itens_editados)

b1, b2 = st.columns([1, 1])
with b1:
    validar = st.button("Validar e analisar pedido", type="primary", width="stretch")
with b2:
    if st.button("Limpar e começar de novo", width="stretch"):
        limpar_rascunho()
        st.rerun()

if validar:
    completo = completar_com_catalogo(itens_editados)
    if not completo.equals(itens_editados):
        st.session_state.rascunho_itens = completo
        st.session_state.editor_versao += 1
    itens_editados = completo
    pedido = Pedido(
        cliente=cliente,
        data=data_pedido.strftime("%d/%m/%Y") if data_pedido else None,
        observacoes=observacoes,
        itens=itens_de_tabela(registros_da_tabela(completo)),
    )
    resultado = validar_pedido(pedido, catalogo)
    registro = {
        "cliente": cliente.strip(),
        "data": pedido.data,
        "observacoes": observacoes,
        "texto_original": (texto or "").strip() or None,
        "linhas": [
            {
                "item": l.item,
                "codigo": l.codigo,
                "descricao": l.descricao,
                "quantidade": float(l.quantidade),
                "unidade": l.unidade,
                "preco_unitario": float(l.preco_unitario),
                "desconto_pct": float(l.desconto_pct),
                "subtotal": float(l.subtotal),
                "desconto_valor": float(l.desconto_valor),
                "total": float(l.total),
            }
            for l in resultado.linhas
        ],
        "subtotal": float(resultado.subtotal),
        "desconto": float(resultado.desconto),
        "total": float(resultado.total),
        "ocorrencias": [o.como_dict() for o in resultado.ocorrencias],
        "situacao_regras": resultado.situacao,
        "bloqueado": resultado.bloqueado,
        "tem_pendencias": resultado.tem_pendencias,
        "analise_ia": None,
        "erro_ia": None,
    }
    if pedido.itens:
        with st.spinner("A IA está explicando as pendências e resumindo o pedido..."):
            try:
                # Envia todos os itens (inclusive os com bloqueio), numerados como nas regras,
                # para a IA saber a que produto cada pendência se refere.
                calculadas = {l["item"]: l for l in registro["linhas"]}
                preenchidos = [i for i in pedido.itens if (i.codigo or "").strip() or i.quantidade not in (None, "")]
                itens_ia = []
                for posicao, i in enumerate(preenchidos, start=1):
                    linha = calculadas.get(posicao, {})
                    itens_ia.append(
                        {
                            "item": posicao,
                            "texto_original": i.texto_original,
                            "codigo": i.codigo or "(nenhum produto selecionado)",
                            "descricao": linha.get("descricao"),
                            "quantidade": i.quantidade,
                            "unidade": i.unidade,
                            "preco_unitario": linha.get("preco_unitario", i.preco_unitario),
                            "desconto_pct": i.desconto_pct,
                            "total": linha.get("total", "não calculado (item com bloqueio)"),
                        }
                    )
                analise = analisar_pedido(
                    itens_ia,
                    {"subtotal": registro["subtotal"], "desconto": registro["desconto"], "total": registro["total"]},
                    registro["ocorrencias"],
                    chave_api(),
                    modelo_ia(),
                )
                registro["analise_ia"] = analise.model_dump()
            except IAIndisponivel as erro:
                registro["erro_ia"] = str(erro)
                registro["erro_ia_detalhe"] = getattr(erro, "detalhe", "")
    else:
        registro["erro_ia"] = "não há itens para analisar."
    registro["assinatura"] = assinatura(cliente, data_pedido, observacoes, completo)
    st.session_state.resultado = registro
    st.rerun()

# 3. Resultado -----------------------------------------------------------------
resultado = st.session_state.get("resultado")
if resultado:
    st.header("3. Validação e análise", divider="gray")
    desatualizado = resultado["assinatura"] != assinatura_atual
    if desatualizado:
        st.warning("O pedido foi alterado depois da última validação. Clique em **Validar e analisar pedido** novamente.", icon="🔄")

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Subtotal", brl(resultado["subtotal"]))
    m2.metric("Descontos", brl(resultado["desconto"]))
    m3.metric("Total", brl(resultado["total"]))
    m4.metric("Situação das regras", resultado["situacao_regras"])

    if resultado["linhas"]:
        tabela = pd.DataFrame(resultado["linhas"])
        tabela = tabela.rename(
            columns={
                "item": "#",
                "codigo": "Código",
                "descricao": "Descrição",
                "quantidade": "Qtd",
                "unidade": "Un",
                "preco_unitario": "Preço unit.",
                "desconto_pct": "Desc. %",
                "subtotal": "Subtotal",
                "desconto_valor": "Desconto",
                "total": "Total",
            }
        )
        for coluna in ["Preço unit.", "Subtotal", "Desconto", "Total"]:
            tabela[coluna] = tabela[coluna].map(brl)
        st.dataframe(tabela, hide_index=True, width="stretch")

    col_regras, col_ia = st.columns(2)
    with col_regras:
        st.subheader("Regras (código)")
        if resultado["ocorrencias"]:
            st.dataframe(
                pd.DataFrame(
                    [
                        {
                            "Nível": NIVEL_ROTULO.get(o["nivel"], o["nivel"]),
                            "Regra": o["regra"],
                            "Item": o["item"] or "Pedido",
                            "Descrição": o["mensagem"],
                        }
                        for o in resultado["ocorrencias"]
                    ]
                ),
                hide_index=True,
                width="stretch",
            )
        else:
            st.success("Nenhuma pendência encontrada pelas regras R1 a R7.", icon="✅")
    with col_ia:
        st.subheader("Análise da IA")
        analise = resultado.get("analise_ia")
        if analise:
            with st.container(border=True):
                st.caption("🤖 Gerado por IA — pode conter erros. Use como apoio à conferência.")
                if analise.get("resumo"):
                    st.markdown(f"**Resumo:** {analise['resumo']}")
                if analise.get("correspondencia_catalogo"):
                    st.markdown(f"**Correspondência com o catálogo:** {analise['correspondencia_catalogo']}")
                for e in analise.get("explicacoes", []):
                    onde = f"Item {e['item']}" if e.get("item") else "Pedido"
                    st.markdown(f"- **{e['regra']} · {onde}:** {e['explicacao']}")
        else:
            st.warning(
                f"Análise por IA pendente: {resultado.get('erro_ia')} As validações por regras acima continuam valendo.",
                icon="⚠️",
            )
            if resultado.get("erro_ia_detalhe"):
                with st.expander("Detalhe técnico do erro"):
                    st.code(resultado["erro_ia_detalhe"], language=None)

    st.download_button(
        "Baixar relatório desta análise (.md)",
        data=relatorio_markdown({**resultado, "status": "Em revisão"}),
        file_name="relatorio_pedido_rascunho.md",
        mime="text/markdown",
    )

    # 4. Decisão humana --------------------------------------------------------
    st.header("4. Decisão do funcionário", divider="gray")
    if desatualizado:
        st.info("Valide o pedido novamente para liberar a decisão.")
    else:
        if resultado["bloqueado"]:
            st.error("O pedido tem bloqueios (⛔) e não pode ser aprovado. Corrija os itens ou rejeite o pedido.", icon="⛔")
        ciente = True
        if resultado["tem_pendencias"] and not resultado["bloqueado"]:
            ciente = st.checkbox(
                "Conferi as pendências (⚠️) apontadas e assumo a aprovação deste pedido.", key="f_ciente"
            )
        motivo = st.text_area(
            "Observação do revisor",
            key="f_motivo",
            height=80,
            help="Obrigatória para rejeitar. Opcional para aprovar.",
        )
        d1, d2 = st.columns(2)
        aprovar = d1.button(
            "✅ Aprovar pedido",
            type="primary",
            width="stretch",
            disabled=resultado["bloqueado"] or not ciente,
        )
        rejeitar = d2.button("❌ Rejeitar pedido", width="stretch")

        if rejeitar and not (motivo or "").strip():
            st.error("Informe o motivo da rejeição na observação do revisor.")
        elif aprovar or rejeitar:
            pedido_id = f"PED-{st.session_state.proximo_id:04d}"
            st.session_state.proximo_id += 1
            final = {k: v for k, v in resultado.items() if k != "assinatura"}
            final.update(
                {
                    "id": pedido_id,
                    "status": "Aprovado" if aprovar else "Rejeitado",
                    "motivo": (motivo or "").strip() or None,
                    "decidido_em": datetime.now().strftime("%d/%m/%Y %H:%M"),
                }
            )
            st.session_state.pedidos.append(final)
            limpar_rascunho()
            st.session_state.mensagem_sucesso = True
            st.session_state.mensagem_texto = f"Pedido {pedido_id} {final['status'].lower()} e enviado ao painel."
            st.rerun()
