"""Testes do serviço de IA sem chamar a API real (cliente simulado)."""

import pandas as pd
import pytest

from services.ai_service import IAIndisponivel, analisar_pedido, extrair_itens

CATALOGO = pd.DataFrame(
    [
        {"codigo": "RV008", "descricao": "Porcelanato Branco Acetinado 60x60", "unidade": "m²", "preco_referencia": 84.9, "ativo": True},
        {"codigo": "RJ001", "descricao": "Rejunte Cinza Platina", "unidade": "cx", "preco_referencia": 14.9, "ativo": True},
    ]
)


class _Resposta:
    def __init__(self, text):
        self.text = text


class ClienteFalso:
    """Imita client.models.generate_content devolvendo respostas pré-definidas."""

    def __init__(self, *respostas):
        self.respostas = list(respostas)
        self.chamadas = 0
        self.models = self

    def generate_content(self, **kwargs):
        self.chamadas += 1
        resposta = self.respostas.pop(0)
        if isinstance(resposta, Exception):
            raise resposta
        return _Resposta(resposta)


def test_sem_chave_ia_indisponivel():
    with pytest.raises(IAIndisponivel):
        extrair_itens("50 m² de piso", CATALOGO, api_key=None)


def test_extracao_valida_e_descarta_codigo_inventado():
    cliente = ClienteFalso(
        '{"cliente": null, "itens": ['
        '{"texto_original": "50m do piso branco acetinado", "codigo_sugerido": "rv008", "quantidade": 50, "unidade": "m", "confianca": "alta"},'
        '{"texto_original": "3 cx de rejunte", "codigo_sugerido": "RJ999", "quantidade": 3, "unidade": "cx", "confianca": "alta"}],'
        '"informacoes_ausentes": ["nome do cliente"], "resumo": "2 itens"}'
    )
    extracao = extrair_itens("texto", CATALOGO, api_key=None, cliente=cliente)
    assert extracao.itens[0].codigo_sugerido == "RV008"
    assert extracao.itens[1].codigo_sugerido is None
    assert extracao.itens[1].confianca == "baixa"
    assert "descartado" in extracao.itens[1].observacao
    assert extracao.informacoes_ausentes == ["nome do cliente"]


def test_json_invalido_tenta_de_novo():
    cliente = ClienteFalso("isto não é json", '{"itens": [], "informacoes_ausentes": ["itens"], "resumo": ""}')
    extracao = extrair_itens("texto", CATALOGO, api_key=None, cliente=cliente)
    assert cliente.chamadas == 2
    assert extracao.itens == []


def test_falha_da_api_vira_aviso(monkeypatch):
    monkeypatch.setattr("services.ai_service.time.sleep", lambda s: None)
    cliente = ClienteFalso(RuntimeError("400 API key not valid"), RuntimeError("400 API key not valid"))
    with pytest.raises(IAIndisponivel, match="chave"):
        analisar_pedido([], {}, [], api_key=None, cliente=cliente)


def test_modelo_inexistente_tenta_reserva():
    ok = '{"itens": [], "informacoes_ausentes": [], "resumo": "ok"}'
    cliente = ClienteFalso(RuntimeError("404 NOT_FOUND models/x is not found"), ok)
    extracao = extrair_itens("texto", CATALOGO, api_key=None, modelo="x", cliente=cliente)
    assert extracao.resumo == "ok"


def test_esquema_recusado_pede_json_pelo_prompt():
    ok = '```json\n{"itens": [], "informacoes_ausentes": [], "resumo": "ok"}\n```'
    cliente = ClienteFalso(RuntimeError("400 INVALID_ARGUMENT response_schema"), ok)
    assert extrair_itens("texto", CATALOGO, api_key=None, cliente=cliente).resumo == "ok"


def test_erro_traz_detalhe(monkeypatch):
    monkeypatch.setattr("services.ai_service.time.sleep", lambda s: None)
    cliente = ClienteFalso(*[RuntimeError("500 INTERNAL falha x")] * 10)
    with pytest.raises(IAIndisponivel) as info:
        extrair_itens("texto", CATALOGO, api_key=None, cliente=cliente)
    assert "falha x" in info.value.detalhe


class _Modelo:
    def __init__(self, name, actions=("generateContent",)):
        self.name, self.supported_actions = name, list(actions)


def test_descobre_modelo_disponivel(monkeypatch):
    import services.ai_service as ai

    monkeypatch.setattr(ai, "_modelo_descoberto", None)
    ok = '{"itens": [], "informacoes_ausentes": [], "resumo": "ok"}'
    cliente = ClienteFalso(RuntimeError("404 NOT_FOUND no longer available"), ok)
    cliente.list = lambda: [
        _Modelo("models/gemini-3.5-flash-lite"),
        _Modelo("models/gemini-3.5-flash-preview-09"),
        _Modelo("models/gemini-3.0-flash"),
        _Modelo("models/text-embedding-004", ["embedContent"]),
    ]
    chamados = []
    original = cliente.generate_content
    cliente.generate_content = lambda **kw: (chamados.append(kw["model"]), original(**kw))[1]
    assert extrair_itens("texto", CATALOGO, api_key=None, modelo="gemini-2.5-flash", cliente=cliente).resumo == "ok"
    assert chamados == ["gemini-2.5-flash", "gemini-3.0-flash"]
    assert ai._modelo_descoberto == "gemini-3.0-flash"
    monkeypatch.setattr(ai, "_modelo_descoberto", None)
