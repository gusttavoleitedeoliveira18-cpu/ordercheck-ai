"""Cálculos e regras de validação determinísticas (R1 a R7).

Nada neste módulo usa IA: os mesmos dados de entrada sempre produzem
o mesmo resultado, o que permite testá-lo com pytest.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal
from typing import Iterable

import pandas as pd

# Limites de demonstração (seção 2.6 do planejamento)
LIMITE_DIFERENCA_PRECO = Decimal("0.10")  # R5: 10 %
LIMITE_DESCONTO_PCT = Decimal("15")  # R6: 15 %

BLOQUEIO = "bloqueio"
PENDENCIA = "pendência"
ALERTA = "alerta"

_SINONIMOS_UNIDADE = {
    "m2": "m²",
    "m²": "m²",
    "mt2": "m²",
    "metro quadrado": "m²",
    "metros quadrados": "m²",
    "cx": "cx",
    "caixa": "cx",
    "caixas": "cx",
    "sc": "sc",
    "saco": "sc",
    "sacos": "sc",
    "pç": "pç",
    "pc": "pç",
    "peça": "pç",
    "peças": "pç",
    "un": "un",
    "unidade": "un",
    "unidades": "un",
    "pct": "pct",
    "pacote": "pct",
    "pacotes": "pct",
    "m": "m",
    "metro": "m",
    "metros": "m",
    "kg": "kg",
}


def normalizar_unidade(unidade: object) -> str:
    """Padroniza a grafia da unidade (ex.: 'M2' -> 'm²'). Não converte grandezas."""
    if unidade is None or (isinstance(unidade, float) and pd.isna(unidade)):
        return ""
    texto = str(unidade).strip().lower().rstrip(".")
    return _SINONIMOS_UNIDADE.get(texto, texto)


def dinheiro(valor: object) -> Decimal:
    """Converte para Decimal com 2 casas, arredondando como na calculadora."""
    if valor is None or (isinstance(valor, float) and pd.isna(valor)) or valor == "":
        return Decimal("0.00")
    return Decimal(str(valor)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _br(valor: Decimal, casas: int = 2) -> str:
    return f"{valor:.{casas}f}".replace(".", ",")


def _numero(valor: object) -> Decimal | None:
    if valor is None or valor == "":
        return None
    if isinstance(valor, float) and pd.isna(valor):
        return None
    try:
        return Decimal(str(valor))
    except Exception:  # noqa: BLE001 - qualquer valor não numérico
        return None


@dataclass
class ItemPedido:
    codigo: str | None
    quantidade: object
    unidade: str | None = None
    preco_unitario: object = None
    desconto_pct: object = 0
    texto_original: str | None = None
    confirmado: bool = True


@dataclass
class Pedido:
    cliente: str | None
    itens: list[ItemPedido] = field(default_factory=list)
    data: str | None = None
    observacoes: str | None = None


@dataclass
class Ocorrencia:
    regra: str
    nivel: str
    mensagem: str
    item: int | None = None  # posição do item (1, 2, ...) ou None se for do pedido

    def como_dict(self) -> dict:
        return {
            "regra": self.regra,
            "nivel": self.nivel,
            "item": self.item,
            "mensagem": self.mensagem,
        }


@dataclass
class LinhaCalculada:
    item: int
    codigo: str
    descricao: str
    quantidade: Decimal
    unidade: str
    preco_unitario: Decimal
    desconto_pct: Decimal
    subtotal: Decimal
    desconto_valor: Decimal
    total: Decimal


@dataclass
class ResultadoValidacao:
    ocorrencias: list[Ocorrencia]
    linhas: list[LinhaCalculada]
    subtotal: Decimal
    desconto: Decimal
    total: Decimal

    @property
    def bloqueado(self) -> bool:
        return any(o.nivel == BLOQUEIO for o in self.ocorrencias)

    @property
    def tem_pendencias(self) -> bool:
        return any(o.nivel == PENDENCIA for o in self.ocorrencias)

    @property
    def situacao(self) -> str:
        if self.bloqueado:
            return "Bloqueado"
        if self.tem_pendencias:
            return "Com pendências"
        return "Sem pendências"

    def por_regra(self, regra: str) -> list[Ocorrencia]:
        return [o for o in self.ocorrencias if o.regra == regra]


def _indice_catalogo(catalogo: pd.DataFrame) -> dict[str, dict]:
    indice = {}
    for registro in catalogo.to_dict("records"):
        codigo = str(registro.get("codigo", "")).strip().upper()
        if codigo:
            indice[codigo] = registro
    return indice


def _ativo(valor: object) -> bool:
    if isinstance(valor, str):
        return valor.strip().lower() in {"true", "1", "sim", "s", "verdadeiro"}
    return bool(valor)


def calcular_linha(quantidade: Decimal, preco: Decimal, desconto_pct: Decimal) -> tuple[Decimal, Decimal, Decimal]:
    """Retorna (subtotal, valor do desconto, total) de um item."""
    subtotal = dinheiro(quantidade * preco)
    desconto_valor = dinheiro(subtotal * desconto_pct / Decimal("100"))
    return subtotal, desconto_valor, subtotal - desconto_valor


def validar_pedido(pedido: Pedido, catalogo: pd.DataFrame) -> ResultadoValidacao:
    """Aplica as regras R1 a R7 e calcula os valores do pedido."""
    ocorrencias: list[Ocorrencia] = []
    linhas: list[LinhaCalculada] = []
    indice = _indice_catalogo(catalogo)

    # R1 - campos obrigatórios
    if not (pedido.cliente or "").strip():
        ocorrencias.append(Ocorrencia("R1", BLOQUEIO, "Informe o nome do cliente."))
    itens = [i for i in pedido.itens if (i.codigo or "").strip() or _numero(i.quantidade) is not None]
    if not itens:
        ocorrencias.append(Ocorrencia("R1", BLOQUEIO, "O pedido precisa ter pelo menos um item."))

    codigos_vistos: dict[str, int] = {}

    for posicao, item in enumerate(itens, start=1):
        codigo = (item.codigo or "").strip().upper()
        produto = indice.get(codigo)
        quantidade = _numero(item.quantidade)
        preco = _numero(item.preco_unitario)
        desconto = _numero(item.desconto_pct) or Decimal("0")
        item_valido = True

        if not codigo:
            ocorrencias.append(Ocorrencia("R1", BLOQUEIO, "Item sem produto selecionado.", posicao))
            item_valido = False

        if not item.confirmado:
            ocorrencias.append(
                Ocorrencia(
                    "IA",
                    BLOQUEIO,
                    "Sugestão da IA ainda não confirmada pelo funcionário.",
                    posicao,
                )
            )

        # R2 - quantidade
        if quantidade is None or quantidade <= 0:
            ocorrencias.append(
                Ocorrencia("R2", BLOQUEIO, "A quantidade deve ser maior que zero.", posicao)
            )
            item_valido = False

        # R3 - produto existe e está ativo
        if codigo and produto is None:
            ocorrencias.append(
                Ocorrencia("R3", PENDENCIA, f"Produto {codigo} não existe no catálogo.", posicao)
            )
        elif produto is not None and not _ativo(produto.get("ativo")):
            ocorrencias.append(
                Ocorrencia("R3", PENDENCIA, f"Produto {codigo} está inativo no catálogo.", posicao)
            )

        # R4 - unidade
        unidade = normalizar_unidade(item.unidade)
        if produto is not None:
            unidade_catalogo = normalizar_unidade(produto.get("unidade"))
            if not unidade:
                unidade = unidade_catalogo
            elif unidade != unidade_catalogo:
                ocorrencias.append(
                    Ocorrencia(
                        "R4",
                        PENDENCIA,
                        f"Unidade informada '{unidade}' difere da unidade do catálogo '{unidade_catalogo}'.",
                        posicao,
                    )
                )

        # R5 - preço
        if produto is not None:
            referencia = _numero(produto.get("preco_referencia"))
            if preco is None:
                preco = referencia
            elif referencia and referencia > 0:
                diferenca = abs(preco - referencia) / referencia
                if diferenca > LIMITE_DIFERENCA_PRECO:
                    ocorrencias.append(
                        Ocorrencia(
                            "R5",
                            PENDENCIA,
                            f"Preço R$ {_br(preco)} difere {_br(diferenca * 100, 1)}% "
                            f"do preço de referência R$ {_br(referencia)} (limite de 10%).",
                            posicao,
                        )
                    )
        if codigo and (preco is None or preco < 0):
            ocorrencias.append(Ocorrencia("R5", BLOQUEIO, "Informe um preço unitário válido.", posicao))
            item_valido = False

        # R6 - desconto
        if desconto < 0 or desconto > 100:
            ocorrencias.append(
                Ocorrencia("R6", BLOQUEIO, "O desconto deve estar entre 0% e 100%.", posicao)
            )
            item_valido = False
        elif desconto > LIMITE_DESCONTO_PCT:
            ocorrencias.append(
                Ocorrencia(
                    "R6",
                    PENDENCIA,
                    f"Desconto de {_br(desconto, 1)}% acima do limite de 15%.",
                    posicao,
                )
            )

        # R7 - produto repetido
        if codigo:
            if codigo in codigos_vistos:
                ocorrencias.append(
                    Ocorrencia(
                        "R7",
                        ALERTA,
                        f"Produto {codigo} repetido (também no item {codigos_vistos[codigo]}).",
                        posicao,
                    )
                )
            else:
                codigos_vistos[codigo] = posicao

        if item_valido and preco is not None:
            subtotal, desconto_valor, total = calcular_linha(quantidade, preco, desconto)
            linhas.append(
                LinhaCalculada(
                    item=posicao,
                    codigo=codigo,
                    descricao=str(produto.get("descricao")) if produto is not None else "(fora do catálogo)",
                    quantidade=quantidade,
                    unidade=unidade,
                    preco_unitario=dinheiro(preco),
                    desconto_pct=desconto,
                    subtotal=subtotal,
                    desconto_valor=desconto_valor,
                    total=total,
                )
            )

    subtotal = sum((l.subtotal for l in linhas), Decimal("0.00"))
    desconto_total = sum((l.desconto_valor for l in linhas), Decimal("0.00"))
    return ResultadoValidacao(
        ocorrencias=ocorrencias,
        linhas=linhas,
        subtotal=subtotal,
        desconto=desconto_total,
        total=subtotal - desconto_total,
    )


def itens_de_tabela(registros: Iterable[dict]) -> list[ItemPedido]:
    """Converte as linhas do editor de itens em objetos ItemPedido."""
    itens = []
    for r in registros:
        codigo = r.get("codigo")
        if isinstance(codigo, float) and pd.isna(codigo):
            codigo = None
        confirmado = r.get("confirmado")
        itens.append(
            ItemPedido(
                codigo=codigo,
                quantidade=r.get("quantidade"),
                unidade=r.get("unidade"),
                preco_unitario=r.get("preco_unitario"),
                desconto_pct=r.get("desconto_pct"),
                texto_original=r.get("texto_original"),
                confirmado=True if confirmado is None or pd.isna(confirmado) else bool(confirmado),
            )
        )
    return itens
