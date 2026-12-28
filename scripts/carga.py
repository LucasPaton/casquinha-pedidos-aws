"""Teste de carga: N clientes disputam a última unidade de um item ao mesmo tempo. Só 1 leva.

    python scripts/carga.py                         # API local (modo AUTH_MODO=local)
    python scripts/carga.py --n 100 --item moqueca-mista
    python scripts/carga.py --url https://<api> --token-gerente <jwt> --token-cliente <jwt>

O gerente deixa 1 unidade no estoque do dia; N pedidos saem juntos (uma barreira solta todas as
threads no mesmo instante). Sai com código 1 se vender mais (ou menos) de uma unidade.
Só usa a biblioteca padrão do Python.
"""

import argparse
import json
import sys
import threading
import uuid
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from urllib.error import HTTPError
from urllib.request import Request, urlopen


def chamar(url, metodo="GET", corpo=None, cabecalhos=None):
    dados = json.dumps(corpo).encode() if corpo is not None else None
    pedido = Request(url, data=dados, method=metodo, headers=cabecalhos or {})
    pedido.add_header("Content-Type", "application/json")
    try:
        with urlopen(pedido, timeout=30) as resposta:
            return resposta.status, json.loads(resposta.read() or "null")
    except HTTPError as erro:
        return erro.code, json.loads(erro.read() or "null")


def identidade(token, sub, grupos):
    if token:
        return {"Authorization": f"Bearer {token}"}
    return {"X-Usuario": sub, "X-Grupos": grupos}


def main():
    args = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    args.add_argument("--url", default="http://127.0.0.1:8000")
    args.add_argument("--n", type=int, default=50, help="pedidos simultâneos")
    args.add_argument("--item", default="moqueca-peixe")
    args.add_argument("--token-gerente")
    args.add_argument("--token-cliente")
    a = args.parse_args()
    base = a.url.rstrip("/")

    gerente = identidade(a.token_gerente, "gerente-carga", "gerente")
    status, corpo = chamar(f"{base}/gerente/estoque/{a.item}", "PUT", {"quantidade": 1}, gerente)
    if status != 200:
        sys.exit(f"não consegui definir o estoque ({status}): {corpo}")

    barreira = threading.Barrier(a.n)
    corpo_pedido = {
        "itens": [{"item_id": a.item, "quantidade": 1}],
        "nome": "Carga",
        "pagamento": {"forma": "pix"},
    }

    def um_pedido(n):
        cabecalhos = identidade(a.token_cliente, f"cliente-carga-{n}", "cliente")
        cabecalhos["Idempotency-Key"] = f"carga-{uuid.uuid4()}"
        barreira.wait()
        return chamar(f"{base}/pedidos", "POST", corpo_pedido, cabecalhos)

    with ThreadPoolExecutor(max_workers=a.n) as grupo:
        resultados = list(grupo.map(um_pedido, range(a.n)))

    por_status = Counter(s for s, _ in resultados)
    restante = next(i["restante"] for i in chamar(f"{base}/cardapio")[1] if i["id"] == a.item)
    print(f"{a.n} pedidos simultâneos por 1 unidade de {a.item}")
    for s, qtd in sorted(por_status.items()):
        exemplo = next(c for st, c in resultados if st == s)
        detalhe = exemplo.get("detail", "") if isinstance(exemplo, dict) else ""
        print(f"  HTTP {s}: {qtd}  {detalhe if s != 202 else '(pedido aceito)'}")
    print(f"  estoque restante: {restante}")

    if por_status[202] != 1 or restante != 0:
        sys.exit("FALHOU: a última unidade não foi vendida exatamente uma vez")
    print("OK: só um pedido levou a última unidade")


if __name__ == "__main__":
    main()
