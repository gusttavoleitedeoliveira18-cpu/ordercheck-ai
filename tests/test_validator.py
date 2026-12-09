"""Testes automatizados das regras (T01 a T05 do plano de testes, mais R4, R6 e R7)."""

from decimal import Decimal

import pandas as pd
import pytest

from services.validator import (
    ALERTA,
    BLOQUEIO,
    PENDENCIA,
    ItemPedido,
    Pedido,
    calcular_linha,
    normalizar_unidade,
    validar_pedido,
)


@pytest.fixture
def catalogo():
    return pd.DataFrame(
        [
            {"codigo": "RV008", "descricao": "Porcelanato Branco Acetinado 60x60", "unidade": "m²", "preco_referencia": 84.90, "ativo": True},
            {"codigo": "RJ001", "descricao": "Rejunte Cinza Platina 1kg", "unidade": "cx", "preco_referencia": 14.90, "ativo": True},
            {"codigo": "RV012", "descricao": "Cerâmica Cinza Liso", "unidade": "m²", "preco_referencia": 32.90, "ativo": False},
            {"codigo": "AR002", "descricao": "Argamassa ACIII", "unidade": "sc", "preco_referencia": 40.00, "ativo": True},
        ]
    )


def pedido(*itens, cliente="Cliente Teste"):
    return Pedido(cliente=cliente, itens=list(itens))


def regras(resultado, nivel=None):
    return [o.regra for o in resultado.ocorrencias if nivel is None or o.nivel == nivel]


# T01 - pedido sem cliente ou sem itens
def test_t01_sem_cliente_bloqueia(catalogo):
    r = validar_pedido(pedido(ItemPedido("RV008", 10, "m²", 84.90), cliente="  "), catalogo)
    assert r.bloqueado
    assert "R1" in regras(r, BLOQUEIO)
    assert any("cliente" in o.mensagem for o in r.por_regra("R1"))


def test_t01_sem_itens_bloqueia(catalogo):
    r = validar_pedido(pedido(), catalogo)
    assert r.bloqueado
    assert any("pelo menos um item" in o.mensagem for o in r.por_regra("R1"))


# T02 - quantidade zero ou negativa
@pytest.mark.parametrize("quantidade", [0, -3, None])
def test_t02_quantidade_invalida(catalogo, quantidade):
    r = validar_pedido(pedido(ItemPedido("RV008", quantidade, "m²", 84.90)), catalogo)
    assert r.bloqueado
    assert "R2" in regras(r, BLOQUEIO)
    assert r.linhas == []  # item rejeitado não entra no total
    assert r.total == Decimal("0.00")


# T03 - subtotal, desconto e total iguais ao cálculo manual
def test_t03_calculos(catalogo):
    r = validar_pedido(
        pedido(
            ItemPedido("RV008", 50, "m²", 84.90, desconto_pct=10),  # 4245.00 - 424.50
            ItemPedido("RJ001", 3, "cx", 14.90),  # 44.70
        ),
        catalogo,
    )
    assert r.ocorrencias == []
    assert r.subtotal == Decimal("4289.70")
    assert r.desconto == Decimal("424.50")
    assert r.total == Decimal("3865.20")
    assert r.situacao == "Sem pendências"


def test_t03_arredondamento():
    subtotal, desconto, total = calcular_linha(Decimal("3"), Decimal("14.90"), Decimal("12.5"))
    assert (subtotal, desconto, total) == (Decimal("44.70"), Decimal("5.59"), Decimal("39.11"))


def test_t03_preco_em_branco_usa_referencia(catalogo):
    r = validar_pedido(pedido(ItemPedido("RJ001", 2, None, None)), catalogo)
    assert r.ocorrencias == []
    assert r.linhas[0].preco_unitario == Decimal("14.90")
    assert r.linhas[0].unidade == "cx"


# T04 - preço 20% acima da referência
def test_t04_preco_acima_da_referencia(catalogo):
    r = validar_pedido(pedido(ItemPedido("AR002", 5, "sc", 48.00)), catalogo)
    assert "R5" in regras(r, PENDENCIA)
    assert not r.bloqueado
    assert r.situacao == "Com pendências"


@pytest.mark.parametrize("preco, pendente", [(44.00, False), (36.00, False), (44.01, True), (35.99, True)])
def test_r5_limite_de_10_porcento(catalogo, preco, pendente):
    r = validar_pedido(pedido(ItemPedido("AR002", 1, "sc", preco)), catalogo)
    assert ("R5" in regras(r)) is pendente


# T05 - produto inexistente ou inativo
def test_t05_produto_inexistente(catalogo):
    r = validar_pedido(pedido(ItemPedido("XX999", 1, "un", 10)), catalogo)
    assert "R3" in regras(r, PENDENCIA)
    assert "não existe" in r.por_regra("R3")[0].mensagem


def test_t05_produto_inativo(catalogo):
    r = validar_pedido(pedido(ItemPedido("RV012", 1, "m²", 32.90)), catalogo)
    assert "R3" in regras(r, PENDENCIA)
    assert "inativo" in r.por_regra("R3")[0].mensagem


# Demais regras
def test_r4_unidade_diferente(catalogo):
    r = validar_pedido(pedido(ItemPedido("RV008", 50, "m", 84.90)), catalogo)
    assert "R4" in regras(r, PENDENCIA)


def test_r4_aceita_grafias_equivalentes(catalogo):
    r = validar_pedido(pedido(ItemPedido("RV008", 50, "M2", 84.90)), catalogo)
    assert "R4" not in regras(r)
    assert normalizar_unidade("Caixas") == "cx"


def test_r6_desconto_acima_do_limite(catalogo):
    assert "R6" not in regras(validar_pedido(pedido(ItemPedido("RV008", 1, "m²", 84.90, 15)), catalogo))
    r = validar_pedido(pedido(ItemPedido("RV008", 1, "m²", 84.90, 15.5)), catalogo)
    assert "R6" in regras(r, PENDENCIA)


def test_r6_desconto_invalido_bloqueia(catalogo):
    r = validar_pedido(pedido(ItemPedido("RV008", 1, "m²", 84.90, 120)), catalogo)
    assert "R6" in regras(r, BLOQUEIO)


def test_r7_produto_repetido(catalogo):
    r = validar_pedido(pedido(ItemPedido("RJ001", 1, "cx", 14.90), ItemPedido("rj001", 2, "cx", 14.90)), catalogo)
    assert regras(r) == ["R7"]
    assert r.ocorrencias[0].nivel == ALERTA
    assert r.ocorrencias[0].item == 2
    assert not r.tem_pendencias


def test_sugestao_nao_confirmada_bloqueia_aprovacao(catalogo):
    r = validar_pedido(pedido(ItemPedido("RJ001", 1, "cx", 14.90, confirmado=False)), catalogo)
    assert r.bloqueado
    assert "IA" in regras(r, BLOQUEIO)
