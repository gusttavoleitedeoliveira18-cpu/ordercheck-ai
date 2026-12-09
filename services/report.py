"""Geração do relatório da análise (Markdown) e da planilha de pedidos (CSV)."""

from __future__ import annotations

import io
from decimal import Decimal

import pandas as pd


def brl(valor: object) -> str:
    """Formata como moeda brasileira: 1234.5 -> 'R$ 1.234,50'."""
    numero = Decimal(str(valor or 0)).quantize(Decimal("0.01"))
    inteiro, _, centavos = f"{numero:,.2f}".partition(".")
    return f"R$ {inteiro.replace(',', '.')},{centavos}"


def relatorio_markdown(pedido: dict) -> str:
    """Relatório de um pedido. `pedido` é o registro salvo na sessão (ver pages/1_Novo_pedido.py)."""
    linhas = [
        f"# Relatório de conferência — Pedido {pedido.get('id', '(rascunho)')}",
        "",
        f"- **Cliente:** {pedido.get('cliente') or '—'}",
        f"- **Data do pedido:** {pedido.get('data') or '—'}",
        f"- **Situação das regras:** {pedido.get('situacao_regras', '—')}",
        f"- **Decisão:** {pedido.get('status', 'Em revisão')}",
    ]
    if pedido.get("decidido_em"):
        linhas.append(f"- **Decidido em:** {pedido['decidido_em']}")
    if pedido.get("motivo"):
        linhas.append(f"- **Observação do revisor:** {pedido['motivo']}")
    if pedido.get("observacoes"):
        linhas.append(f"- **Observações do pedido:** {pedido['observacoes']}")

    linhas += ["", "## Itens", "", "| # | Código | Descrição | Qtd | Un | Preço unit. | Desc. % | Total |", "|---|---|---|---|---|---|---|---|"]
    for l in pedido.get("linhas", []):
        linhas.append(
            f"| {l['item']} | {l['codigo']} | {l['descricao']} | {l['quantidade']} | {l['unidade']} | "
            f"{brl(l['preco_unitario'])} | {l['desconto_pct']} | {brl(l['total'])} |"
        )
    linhas += [
        "",
        f"**Subtotal:** {brl(pedido.get('subtotal'))}  ",
        f"**Descontos:** {brl(pedido.get('desconto'))}  ",
        f"**Total:** {brl(pedido.get('total'))}",
        "",
        "## Validação por regras (determinística)",
        "",
    ]
    ocorrencias = pedido.get("ocorrencias", [])
    if ocorrencias:
        for o in ocorrencias:
            onde = f"item {o['item']}" if o.get("item") else "pedido"
            linhas.append(f"- **{o['regra']}** ({o['nivel']}, {onde}): {o['mensagem']}")
    else:
        linhas.append("- Nenhuma pendência encontrada pelas regras R1 a R7.")

    linhas += ["", "## Análise por IA", "", "> Conteúdo gerado por IA (Google Gemini). Pode conter erros e não substitui a conferência humana.", ""]
    analise = pedido.get("analise_ia")
    if analise:
        if analise.get("resumo"):
            linhas.append(f"**Resumo:** {analise['resumo']}")
            linhas.append("")
        if analise.get("correspondencia_catalogo"):
            linhas.append(f"**Correspondência com o catálogo:** {analise['correspondencia_catalogo']}")
            linhas.append("")
        for e in analise.get("explicacoes", []):
            onde = f"item {e['item']}" if e.get("item") else "pedido"
            linhas.append(f"- **{e['regra']}** ({onde}): {e['explicacao']}")
    else:
        linhas.append(f"_Análise por IA não disponível: {pedido.get('erro_ia') or 'não executada'}._")

    if pedido.get("texto_original"):
        linhas += ["", "## Texto original do pedido", "", "```", pedido["texto_original"], "```"]

    linhas += ["", "---", "Gerado pelo OrderCheck AI — dados fictícios de demonstração."]
    return "\n".join(linhas)


def pedidos_csv(pedidos: list[dict]) -> bytes:
    """Planilha com um pedido por linha (abre no Excel com acentos corretos)."""
    tabela = pd.DataFrame(
        [
            {
                "id": p["id"],
                "cliente": p.get("cliente"),
                "data": p.get("data"),
                "itens": len(p.get("linhas", [])),
                "subtotal": p.get("subtotal"),
                "desconto": p.get("desconto"),
                "total": p.get("total"),
                "situacao_regras": p.get("situacao_regras"),
                "pendencias": "; ".join(f"{o['regra']}: {o['mensagem']}" for o in p.get("ocorrencias", [])),
                "status": p.get("status"),
                "motivo": p.get("motivo"),
                "decidido_em": p.get("decidido_em"),
            }
            for p in pedidos
        ]
    )
    buffer = io.StringIO()
    tabela.to_csv(buffer, index=False, sep=";", decimal=",")
    return buffer.getvalue().encode("utf-8-sig")
