"""
Cliente HTTP da API do TCC RPG, autenticado pela chave de integração.

A regra do que a chave pode fazer é toda do backend (`Usuario/integracao.py`):
aqui não há lista de permissões, só a tradução das respostas de erro em
mensagens que a IA consiga usar para se corrigir ou explicar ao usuário.
"""

from __future__ import annotations

import os
from typing import Any

import httpx

URL_PADRAO = "http://127.0.0.1:8000"
PREFIXO_CHAVE = "tccrpg_"
# A importação de 100 itens passa cada um pelo serializer: no plano grátis do
# Render, com o servidor acordando, passa fácil dos 5 s padrão do httpx.
TEMPO_LIMITE = httpx.Timeout(60.0, connect=15.0)


class ErroDeConfiguracao(RuntimeError):
    """Faltou a chave ou ela não tem cara de chave de integração."""


class ErroDaApi(RuntimeError):
    def __init__(self, status: int, mensagem: str, corpo: Any = None):
        super().__init__(mensagem)
        self.status = status
        self.corpo = corpo


def _mensagem(status: int, corpo: Any) -> str:
    # `detail` é o padrão do DRF; várias views antigas do backend respondem
    # `{"erro": ...}`, e sem ler as duas a IA receberia só "A API respondeu 400".
    detalhe = (corpo.get("detail") or corpo.get("erro")) if isinstance(corpo, dict) else None
    if status == 401:
        # O backend responde 401 tanto para chave inválida quanto para rota ou
        # campanha fora do alcance da chave (deny by default): a mensagem
        # dele diz qual foi, então ela vai junto.
        return (
            "A chave de integração foi recusada"
            + (f": {str(detalhe).rstrip('.')}." if detalhe else ".")
            + " Confira se a chave está ativa, se tem o escopo certo e se a campanha está entre as permitidas."
        )
    if status == 403:
        return f"Sem permissão: {detalhe or 'só o mestre ou um moderador da campanha pode fazer isso.'}"
    if status == 404:
        return f"Não encontrado: {detalhe or 'confira o id.'}"
    if status == 429:
        # Importar tem o seu balde (60/h); editar o Mundo, o Escudo e a Loja,
        # enviar imagens e restaurar dividem outro (120/h). A simulação conta: a mensagem
        # não pode citar só um deles.
        return (
            "Limite de requisições atingido (importar aceita 60 lotes por hora; editar o Mundo, enviar imagens, editar o Escudo "
            "e a Loja e restaurar, 120 somados; "
            "simular também conta). Espere alguns minutos antes de tentar de novo."
        )
    if status >= 500:
        return f"O servidor do TCC RPG falhou ({status}). Tente de novo em instantes."
    return detalhe or f"A API respondeu {status}."


class ApiTccrpg:
    def __init__(self, url: str, chave: str, transporte: httpx.AsyncBaseTransport | None = None):
        if not chave:
            raise ErroDeConfiguracao(
                "Defina TCCRPG_TOKEN com uma chave criada em Perfil → Integrações no TCC RPG."
            )
        if not chave.startswith(PREFIXO_CHAVE):
            raise ErroDeConfiguracao(f'TCCRPG_TOKEN deve começar com "{PREFIXO_CHAVE}".')
        self._http = httpx.AsyncClient(
            base_url=url.rstrip("/"),
            headers={"Authorization": f"Token {chave}", "Accept": "application/json"},
            timeout=TEMPO_LIMITE,
            transport=transporte,
        )

    @classmethod
    def do_ambiente(cls) -> "ApiTccrpg":
        return cls(os.environ.get("TCCRPG_API_URL", URL_PADRAO), os.environ.get("TCCRPG_TOKEN", "").strip())

    async def _pedir(self, metodo: str, caminho: str, **kwargs: Any) -> Any:
        try:
            resposta = await self._http.request(metodo, caminho, **kwargs)
        except httpx.TimeoutException as exc:
            raise ErroDaApi(0, "A API do TCC RPG demorou demais para responder. Tente de novo.") from exc
        except httpx.HTTPError as exc:
            raise ErroDaApi(0, f"Não consegui falar com a API do TCC RPG ({self._http.base_url}): {exc}") from exc
        try:
            corpo = resposta.json()
        except ValueError:
            corpo = None
        if resposta.is_error:
            raise ErroDaApi(resposta.status_code, _mensagem(resposta.status_code, corpo), corpo)
        return corpo

    async def get(self, caminho: str, params: dict[str, Any] | None = None) -> Any:
        return await self._pedir("GET", caminho, params=params)

    async def post(self, caminho: str, dados: Any) -> Any:
        return await self._pedir("POST", caminho, json=dados)

    async def fechar(self) -> None:
        await self._http.aclose()
