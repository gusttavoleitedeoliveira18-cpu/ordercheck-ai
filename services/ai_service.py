"""Integração com a API do Google Gemini.

A IA só interpreta: extrai itens de texto livre, sugere produtos do
catálogo, explica pendências e resume o pedido. Quem decide é o
funcionário; quem calcula e valida são as regras do validator.py.
"""

from __future__ import annotations

import json
import re
import sys
import time
from typing import Literal

import pandas as pd
from pydantic import BaseModel, Field, ValidationError

MODELO_PADRAO = "gemini-2.5-flash"
TEMPERATURA = 0.1
TENTATIVAS = 2


class IAIndisponivel(Exception):
    """A análise por IA não pôde ser concluída (sem chave, falha de rede, JSON inválido...)."""

    def __init__(self, mensagem: str, detalhe: str = ""):
        super().__init__(mensagem)
        self.detalhe = detalhe


# ---------- Formatos de resposta esperados (validados pelo sistema) ----------


class ItemExtraido(BaseModel):
    texto_original: str
    codigo_sugerido: str | None = None
    quantidade: float | None = None
    unidade: str | None = None
    confianca: Literal["alta", "media", "baixa"] = "baixa"
    observacao: str | None = None


class Extracao(BaseModel):
    cliente: str | None = None
    itens: list[ItemExtraido] = Field(default_factory=list)
    informacoes_ausentes: list[str] = Field(default_factory=list)
    resumo: str = ""


class Explicacao(BaseModel):
    regra: str
    item: int | None = None
    explicacao: str


class Analise(BaseModel):
    correspondencia_catalogo: str = ""
    explicacoes: list[Explicacao] = Field(default_factory=list)
    resumo: str = ""


# ---------- Prompts ----------

_PROMPT_EXTRACAO = """Você é um assistente de conferência de pedidos de uma loja de revestimentos.
Extraia os itens do pedido abaixo e relacione cada um ao catálogo.

Regras obrigatórias:
- Use somente códigos que existam no CATÁLOGO. Se nenhum produto corresponder com segurança, use codigo_sugerido = null.
- Se mais de um produto do catálogo puder corresponder à descrição, use codigo_sugerido = null, confianca = "baixa" e explique em observacao quais são as opções.
- confianca: "alta" só quando a descrição identifica um único produto sem dúvida; "media" quando há uma suposição razoável; "baixa" nos demais casos.
- quantidade: o número escrito pelo cliente. Se não houver quantidade, use null e registre em informacoes_ausentes.
- unidade: a unidade que o cliente escreveu, abreviada (m², m, cx, sc, pç, un, pct, kg). NÃO converta unidades.
  Se o cliente escreveu "m" ou "metros" para um produto vendido em m², devolva "m" e avise em observacao que a unidade precisa ser confirmada.
  Se o cliente não informou a unidade, use null.
- cliente: o nome do cliente apenas se estiver escrito no texto; caso contrário null e registre "nome do cliente" em informacoes_ausentes.
- Nunca invente valores, preços, produtos ou nomes. Informação que não está no texto é ausente.
- resumo: uma frase curta em português dizendo quantos itens foram encontrados e quantos exigem confirmação.

CATÁLOGO (código | descrição | unidade):
{catalogo}

TEXTO DO PEDIDO:
\"\"\"{texto}\"\"\"
"""

_PROMPT_ANALISE = """Você é um assistente de conferência de pedidos de uma loja de revestimentos.
As regras do sistema já validaram o pedido abaixo; os cálculos e as pendências estão corretos e NÃO devem ser recalculados nem contestados.
Sua tarefa é explicar em linguagem simples, para um vendedor, o que cada pendência significa e o que ele deve conferir.

- correspondencia_catalogo: comente em até 2 frases se os produtos parecem coerentes entre si (ex.: piso com argamassa e rejunte compatíveis) — sem afirmar fatos que não estão nos dados.
- explicacoes: uma entrada para cada pendência listada, com a mesma regra e o mesmo número de item. Até 2 frases cada.
- resumo: 2 a 3 frases resumindo o pedido e a situação para revisão.
- Não decida se o pedido deve ser aprovado; a decisão é do funcionário.

Significado das regras: R1 campos obrigatórios; R2 quantidade; R3 produto inexistente/inativo; R4 unidade diferente do catálogo; R5 preço mais de 10% diferente da referência; R6 desconto acima de 15%; R7 produto repetido; IA sugestão não confirmada.

ITENS DO PEDIDO (JSON):
{itens}

TOTAIS: subtotal R$ {subtotal}, descontos R$ {desconto}, total R$ {total}

PENDÊNCIAS ENCONTRADAS PELAS REGRAS (JSON):
{ocorrencias}
"""


# ---------- Chamada à API ----------


def _cliente_gemini(api_key: str):
    from google import genai  # importação tardia: o app abre mesmo sem a biblioteca

    return genai.Client(api_key=api_key)


MODELOS_RESERVA = ["gemini-2.5-flash", "gemini-flash-latest", "gemini-2.0-flash"]


def _modelos(modelo: str) -> list[str]:
    """Modelo configurado primeiro; os de reserva só são usados se ele não existir."""
    return [modelo] + [m for m in MODELOS_RESERVA if m != modelo]


def _erro_de_modelo(texto: str) -> bool:
    return "404" in texto or "NOT_FOUND" in texto or "not found" in texto.lower()


def _erro_de_esquema(texto: str) -> bool:
    return "400" in texto and ("schema" in texto.lower() or "INVALID_ARGUMENT" in texto)


def _gerar_json(prompt: str, esquema: type[BaseModel], api_key: str | None, modelo: str, cliente=None) -> BaseModel:
    """Chama o Gemini pedindo JSON e valida a resposta; tenta de novo se vier inválida."""
    global _modelo_descoberto
    if not api_key and cliente is None:
        raise IAIndisponivel("Chave da API do Gemini não configurada.")

    from google.genai import types

    cliente = cliente or _cliente_gemini(api_key)
    instrucao_json = (
        "\n\nResponda somente com um objeto JSON válido neste formato (JSON Schema):\n"
        + json.dumps(esquema.model_json_schema(), ensure_ascii=False)
    )

    def configuracao(com_esquema: bool):
        if com_esquema:
            return types.GenerateContentConfig(
                temperature=TEMPERATURA, response_mime_type="application/json", response_schema=esquema
            )
        return types.GenerateContentConfig(temperature=TEMPERATURA, response_mime_type="application/json")

    candidatos = _modelos(modelo)
    if _modelo_descoberto and _modelo_descoberto != modelo:
        candidatos.insert(0, _modelo_descoberto)
    indice_modelo = 0
    com_esquema = True
    ultimo_erro: Exception | None = None
    tentativas_restantes = TENTATIVAS + len(candidatos) + 2

    while tentativas_restantes > 0 and indice_modelo < len(candidatos):
        tentativas_restantes -= 1
        atual = candidatos[indice_modelo]
        try:
            resposta = cliente.models.generate_content(
                model=atual,
                contents=prompt if com_esquema else prompt + instrucao_json,
                config=configuracao(com_esquema),
            )
            resultado = esquema.model_validate_json(_limpar_json(resposta.text or ""))
            if atual != modelo:
                _modelo_descoberto = atual
            return resultado
        except (ValidationError, json.JSONDecodeError, ValueError) as erro:
            ultimo_erro = erro  # JSON inválido: tenta novamente
        except Exception as erro:  # noqa: BLE001 - falha de rede, chave inválida, cota...
            ultimo_erro = erro
            texto = str(erro)
            print(f"[OrderCheck AI] Erro do Gemini ({atual}): {texto}", file=sys.stderr)
            if _erro_de_modelo(texto):
                indice_modelo += 1  # modelo não existe mais: tenta o próximo
                if indice_modelo == 1:
                    descoberto = _descobrir_modelo(cliente)
                    if descoberto and descoberto not in candidatos:
                        candidatos.insert(1, descoberto)
            elif _erro_de_esquema(texto) and com_esquema:
                com_esquema = False  # esquema recusado: pede JSON pelo texto do prompt
            elif "API key" in texto or "API_KEY" in texto or "PERMISSION_DENIED" in texto:
                break  # chave inválida: não adianta repetir
            else:
                time.sleep(1.5)
    raise IAIndisponivel(_mensagem_erro(ultimo_erro), detalhe=str(ultimo_erro or "")[:600])


_EXCLUIR = ("lite", "image", "tts", "audio", "live", "embedding", "thinking", "exp", "learnlm", "robotics", "computer")
_modelo_descoberto: str | None = None


def _versao(nome: str) -> float:
    achado = re.search(r"gemini-(\d+(?:\.\d+)?)", nome)
    return float(achado.group(1)) if achado else 0.0


def _descobrir_modelo(cliente) -> str | None:
    """Consulta a API e escolhe o modelo Flash mais recente disponível para a chave."""
    global _modelo_descoberto
    if _modelo_descoberto:
        return _modelo_descoberto
    try:
        modelos = list(cliente.models.list())
    except Exception as erro:  # noqa: BLE001
        print(f"[OrderCheck AI] Não foi possível listar os modelos: {erro}", file=sys.stderr)
        return None
    opcoes = []
    for m in modelos:
        nome = (getattr(m, "name", "") or "").removeprefix("models/")
        acoes = getattr(m, "supported_actions", None) or []
        if "flash" not in nome or any(x in nome for x in _EXCLUIR):
            continue
        if acoes and "generateContent" not in acoes:
            continue
        preview = "preview" in nome
        opcoes.append((not preview, _versao(nome), "latest" not in nome, nome))
    if not opcoes:
        return None
    _modelo_descoberto = max(opcoes)[3]
    print(f"[OrderCheck AI] Modelo escolhido automaticamente: {_modelo_descoberto}", file=sys.stderr)
    return _modelo_descoberto


def _limpar_json(texto: str) -> str:
    """Remove cercas de código (```json ... ```) que alguns modelos incluem."""
    texto = texto.strip()
    if texto.startswith("```"):
        texto = texto.split("\n", 1)[1] if "\n" in texto else ""
        texto = texto.rsplit("```", 1)[0]
    return texto.strip()


def _mensagem_erro(erro: Exception | None) -> str:
    texto = str(erro or "")
    if "API key" in texto or "API_KEY" in texto or "PERMISSION_DENIED" in texto or "401" in texto or "403" in texto:
        return "A chave da API do Gemini foi recusada. Verifique o valor configurado nos secrets."
    if "429" in texto or "RESOURCE_EXHAUSTED" in texto:
        return "Limite de uso do plano gratuito do Gemini atingido. Aguarde alguns instantes e tente novamente."
    if _erro_de_modelo(texto):
        return "O modelo do Gemini configurado não foi encontrado. Ajuste GEMINI_MODEL nos secrets."
    if isinstance(erro, (ValidationError, json.JSONDecodeError, ValueError)):
        return "A IA devolveu uma resposta fora do formato esperado."
    return "Não foi possível falar com a API do Gemini no momento."


def _catalogo_resumido(catalogo: pd.DataFrame) -> str:
    ativos = catalogo[catalogo["ativo"].astype(str).str.lower().isin(["true", "1", "sim"])]
    return "\n".join(f"{r.codigo} | {r.descricao} | {r.unidade}" for r in ativos.itertuples())


# ---------- Funções usadas pelas páginas ----------


def extrair_itens(texto: str, catalogo: pd.DataFrame, api_key: str | None, modelo: str = MODELO_PADRAO, cliente=None) -> Extracao:
    """Extrai itens do texto livre e valida as sugestões contra o catálogo."""
    if not texto.strip():
        raise ValueError("Cole o texto do pedido antes de extrair.")
    prompt = _PROMPT_EXTRACAO.format(catalogo=_catalogo_resumido(catalogo), texto=texto.strip()[:4000])
    extracao: Extracao = _gerar_json(prompt, Extracao, api_key, modelo, cliente)
    return conferir_sugestoes(extracao, catalogo)


def conferir_sugestoes(extracao: Extracao, catalogo: pd.DataFrame) -> Extracao:
    """Descarta códigos que não existem no catálogo (a IA não pode inventar produtos)."""
    codigos = set(catalogo["codigo"].astype(str).str.upper())
    for item in extracao.itens:
        if item.codigo_sugerido:
            item.codigo_sugerido = item.codigo_sugerido.strip().upper()
            if item.codigo_sugerido not in codigos:
                aviso = f"Código {item.codigo_sugerido} sugerido pela IA não existe no catálogo e foi descartado."
                item.observacao = f"{item.observacao} {aviso}".strip() if item.observacao else aviso
                item.codigo_sugerido = None
                item.confianca = "baixa"
        if item.codigo_sugerido is None and item.confianca == "alta":
            item.confianca = "baixa"
    return extracao


def analisar_pedido(itens: list[dict], totais: dict, ocorrencias: list[dict], api_key: str | None, modelo: str = MODELO_PADRAO, cliente=None) -> Analise:
    """Gera explicações das pendências e um resumo. Não envia o nome do cliente."""
    prompt = _PROMPT_ANALISE.format(
        itens=json.dumps(itens, ensure_ascii=False, default=str),
        subtotal=totais.get("subtotal"),
        desconto=totais.get("desconto"),
        total=totais.get("total"),
        ocorrencias=json.dumps(ocorrencias, ensure_ascii=False),
    )
    return _gerar_json(prompt, Analise, api_key, modelo, cliente)
