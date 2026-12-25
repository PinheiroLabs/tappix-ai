#!/usr/bin/env python3
"""Cliente da API Tappix Pay para agentes. Somente biblioteca padrao + openssl.

So existem comandos de consulta e de cobranca (buy). Nao ha venda, saque nem
alteracao de carteira, e isso e proposital.
"""
import argparse
import base64
import contextlib
import csv
import fcntl
import hashlib
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path

HOSTS = {
    "sandbox": "https://saas-sandbox.tappixpay.com/tappix/api/v1",
    "production": "https://saas.tappixpay.com/tappix/api/v1",
}
# Brasilia nao tem horario de verao desde 2019; offset fixo evita depender de tzdata.
BRT = timezone(timedelta(hours=-3))
ENV = os.environ.get("TAPPIX_ENV", "production")
# Pastas separadas: chave e pedidos de teste nunca se misturam com os reais.
HOME = Path(os.environ.get("TAPPIX_HOME", Path.home() / (".tappix-sandbox" if ENV == "sandbox" else ".tappix")))
CONTRACT = Path(__file__).with_name("contract.json")
UUID_RE = re.compile(r"[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}")
SUPORTE = "5511925832923"
# Marca, na descricao, a compra do proprio lojista: ela nao e venda nem precisa de despacho.
PROPRIA = "Compra própria"
FINAL = {"confirmed", "failed", "expired", "cancelled", "blocked", "refunded"}
NAO_PAGAS = FINAL - {"confirmed"}
ABERTAS = {"pending", "pending_pix2fa", "processing"}
MARGEM_REENVIO = timedelta(minutes=5)
ESPERA_INCERTA = timedelta(minutes=3)  # so depois disso a ausencia na listagem prova que nao foi criada


class Erro(Exception):
    def __init__(self, code, msg, detail=None):
        super().__init__(msg)
        self.code, self.detail = code, detail


# ---------- utilidades ----------

def dec(v):
    try:
        d = Decimal(str(v))
    except InvalidOperation:
        raise Erro("valor_invalido", "Valor invalido. Use ponto decimal, ex.: 129.90")
    if not d.is_finite():
        raise Erro("valor_invalido", "Valor invalido.")
    return d


def amount_arg(s):
    if not re.fullmatch(r"\d{1,7}(\.\d{1,2})?", s) or dec(s) <= 0:
        raise Erro("valor_invalido", "Use ponto decimal e sem milhar, ex.: 1290.50")
    return dec(s).quantize(Decimal("0.01"))


def parse_dt(s):
    # Python < 3.11 nao aceita fracao de segundo com tamanho variavel.
    m = re.fullmatch(r"(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)(?:\.\d+)?(Z|[+-]\d\d:\d\d)", s or "")
    if not m:
        raise Erro("resposta_invalida", "Data em formato inesperado na resposta da API.")
    return datetime.fromisoformat(m[1] + ("+00:00" if m[2] == "Z" else m[2]))


def brt(s):
    return parse_dt(s).astimezone(BRT).strftime("%d/%m/%Y %H:%M") + " (horário de Brasília)"


def format_document(d):
    if len(d) == 11:
        return f"{d[:3]}.{d[3:6]}.{d[6:9]}-{d[9:]}"
    return f"{d[:2]}.{d[2:5]}.{d[5:8]}/{d[8:12]}-{d[12:]}"


def valid_document(raw):
    """Valida CPF ou CNPJ (inclusive alfanumerico) e devolve sem pontuacao."""
    d = re.sub(r"[.\-/\s]", "", raw).upper()
    if re.fullmatch(r"\d{11}", d) and len(set(d)) > 1:
        for n in (9, 10):
            r = sum(int(d[i]) * (n + 1 - i) for i in range(n)) * 10 % 11 % 10
            if r != int(d[n]):
                break
        else:
            return d
    if re.fullmatch(r"[0-9A-Z]{12}\d{2}", d) and len(set(d)) > 1:
        w = [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
        for n in (12, 13):
            r = sum((ord(c) - 48) * k for c, k in zip(d[:n], w[13 - n:])) % 11
            if (0 if r < 2 else 11 - r) != int(d[n]):
                break
        else:
            return d
    raise Erro("documento_invalido", "CPF/CNPJ invalido. Peca para conferir os numeros.")


def private_write(path, data):
    HOME.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.chmod(HOME, 0o700)
    tmp = path.with_name(path.name + ".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "wb") as f:
        f.write(data)
    os.replace(tmp, path)


def openssl(*args, data=None):
    p = subprocess.run(["openssl", *args], input=data, capture_output=True)
    if p.returncode:
        raise Erro("openssl", "Falha ao executar o openssl.")
    return p.stdout


# ---------- registro local (sem CPF, sem chave) ----------

def ledger():
    p = HOME / "vendas.json"
    return json.loads(p.read_text()) if p.exists() else []


@contextlib.contextmanager
def editing():
    """Le, altera e grava com trava: a verificacao em segundo plano roda junto com novas cobrancas."""
    HOME.mkdir(mode=0o700, parents=True, exist_ok=True)
    with open(HOME / ".lock", "w") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        rows = ledger()
        yield rows
        private_write(HOME / "vendas.json", json.dumps(rows, ensure_ascii=False, indent=1).encode())


PADRAO = {"finishedDays": 7, "expiredDays": 2, "finishedHiddenAt": None, "expiredHiddenAt": None, "historyFrom": None,
          "commerce": None}


def settings():
    p = HOME / "configuracoes.json"
    return {**PADRAO, **(json.loads(p.read_text()) if p.exists() else {})}


def save_settings(**kw):
    c = {**settings(), **kw}
    private_write(HOME / "configuracoes.json", json.dumps(c, indent=1).encode())
    return c


def day(s):
    return parse_dt(s).astimezone(BRT).date()


def update_ledger(order_id, **kw):
    with editing() as rows:
        for r in rows:
            if r.get("orderId") == order_id:
                r.update(kw)


# ---------- HTTP ----------

def contract():
    c = json.loads(CONTRACT.read_text())
    req = {
        "headers.api_key": c["headers"]["api_key"],
        "headers.signature": c["headers"]["signature"],
        "signing_string": c["signing_string"],
        "signature_encoding": c["signature_encoding"],
        "timestamp_format": c["timestamp_format"],
        "sign_get": c["sign_get"],
        "buy_fields.amount": c["buy_fields"]["amount"],
        "order_date_format": c["order_date_format"],
    }
    falta = [k for k, v in req.items() if v is None]
    if falta:
        raise Erro("contrato_pendente",
                   "Integracao ainda nao liberada pela Tappix. Falta em contract.json: " + ", ".join(falta))
    return c


def der_to_raw(der):
    i = 2
    out = b""
    for _ in range(2):
        n = der[i + 1]
        out += int.from_bytes(der[i + 2:i + 2 + n], "big").to_bytes(32, "big")
        i += 2 + n
    return out


def sign(text, encoding):
    key = HOME / "device_private.pem"
    if not key.exists():
        raise Erro("sem_chave", "Chave do dispositivo nao encontrada. Rode: keygen")
    der = openssl("dgst", "-sha256", "-sign", str(key), data=text.encode())
    if encoding not in ("der-base64", "raw-base64", "raw-base64url", "der-hex"):
        raise Erro("contrato_invalido", "signature_encoding desconhecido em contract.json")
    if encoding == "der-hex":
        return der.hex()
    raw = der if encoding.startswith("der") else der_to_raw(der)
    if encoding.endswith("url"):
        return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()
    return base64.b64encode(raw).decode()


class SemRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


def base_url():
    if ENV not in HOSTS:
        raise Erro("ambiente", "TAPPIX_ENV deve ser sandbox ou production.")
    return HOSTS[ENV]


def build_request(method, path, query=None, body=None, c=None):
    c = c or contract()
    kf = HOME / "api_key"
    if not kf.exists():
        raise Erro("sem_api_key", "apiKey nao cadastrada. Siga o /cadastrar.")
    url = base_url() + path
    qs = urllib.parse.urlencode(query or {})
    if qs:
        url += "?" + qs
    raw = json.dumps(body, separators=(",", ":"), ensure_ascii=False).encode() if body is not None else b""
    now = datetime.now(timezone.utc)
    formats = {"unix": str(int(now.timestamp())), "unix_ms": str(int(now.timestamp() * 1000)),
               "iso": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
               "iso_ms": now.strftime("%Y-%m-%dT%H:%M:%S.") + f"{now.microsecond // 1000:03d}Z"}
    if c["timestamp_format"] not in formats:
        raise Erro("contrato_invalido", "timestamp_format desconhecido em contract.json")
    ts, nonce, h = formats[c["timestamp_format"]], str(uuid.uuid4()), c["headers"]
    headers = {"Accept": "application/json", "User-Agent": "tappix-ai-skill/0.2.1",
               h["api_key"]: kf.read_text().strip()}
    if body is not None:
        headers["Content-Type"] = "application/json"
    if method != "GET" or c["sign_get"]:
        full = urllib.parse.urlsplit(url).path
        text = c["signing_string"].format(
            method=method, path=path, full_path=full, full_path_query=full + ("?" + qs if qs else ""), query=qs, timestamp=ts, nonce=nonce,
            body=raw.decode(), body_sha256=hashlib.sha256(raw).hexdigest())
        headers[h["signature"]] = sign(text, c["signature_encoding"])
        if h["timestamp"]:
            headers[h["timestamp"]] = ts
        if h["nonce"]:
            headers[h["nonce"]] = nonce
    return urllib.request.Request(url, data=raw or None, headers=headers, method=method)


def api_detail(e, sent):
    """Motivo dado pela API, curto e sem a apiKey nem CPF/CNPJ."""
    try:
        d = json.loads(e.read(2000))
        text = str(d.get("message") or d.get("detail") or d.get("error") or "")
    except (OSError, ValueError, AttributeError):
        return None
    for secret in sent:
        if secret:
            text = text.replace(secret, "[oculto]")
    return re.sub(r"\d[\d./-]{9,}\d", "[oculto]", text)[:200] or None


def api(method, path, query=None, body=None):
    req = build_request(method, path, query, body)
    try:
        with urllib.request.build_opener(SemRedirect).open(req, timeout=20) as r:
            return json.loads(r.read(), parse_float=Decimal)
    except urllib.error.HTTPError as e:
        nomes = {401: "credencial_recusada", 403: "sem_permissao", 404: "nao_encontrado",
                 409: "conflito", 429: "muitas_requisicoes"}
        padrao = "erro_api" if e.code >= 500 or e.code == 408 else "requisicao_recusada"
        raise Erro(nomes.get(e.code, padrao), f"A API respondeu HTTP {e.code}.",
                   api_detail(e, [(HOME / "api_key").read_text().strip()]))
    except (OSError, ValueError):
        raise Erro("sem_resposta", "Sem resposta valida da API.")


# ---------- regras ----------

def partner(st):
    fees = [f for f in st.get("partnerFees") or [] if str(f.get("asset")).lower() == "depix"
            and str(f.get("network", "liquid")).lower() == "liquid"]
    return fees[0] if len(fees) == 1 else {}


def commerce_change(st):
    """Compara com a ultima consulta: a cobranca de clientes pode ser liberada ou suspensa pela Tappix."""
    agora, antes = st.get("commerceEnabled") is True, settings()["commerce"]
    if agora != antes:
        save_settings(commerce=agora)
    return {} if antes is None or agora == antes else {"commerceChanged": "liberado" if agora else "suspenso"}


def account_block(st, own):
    """Ativa: tudo. Pendente: so compra para si, que ativa a conta. Outro status: nada.
    Sem o campo, quem barra e o backend."""
    s = st.get("status")
    s = None if s is None else str(s).lower()
    if s in (None, "active") or (s == "pending" and own):
        return None
    if s == "pending":
        return {"decision": "carteira_pendente",
                "action": "Cobrar clientes exige conta ativa. Oferecer /comprar, que ativa a conta."}
    return {"decision": "conta_inativa", "action": "Nao gerar nem reenviar Pix. Orientar a falar com a Tappix."}


def decide(amount, has_doc, own=False):
    minimo = contract().get("buy_minimum")
    if minimo and amount < dec(minimo):
        return {"decision": "abaixo_do_minimo", "minimum": dec(minimo), "action": "Informar o valor minimo."}
    ft = api("GET", "/config/app-features")
    if ft.get("maintenanceMode", False) is not False or ft.get("buyEnabled") is not True:
        return {"decision": "indisponivel", "action": "Orientar o lojista a falar com o suporte Tappix."}
    st = api("GET", "/users/status")
    bloqueio = account_block(st, own)
    if bloqueio:
        return bloqueio
    mudou = commerce_change(st)
    if not own and st.get("commerceEnabled") is not True:
        return {**mudou, "decision": "sem_modo_comercio",
                "action": "Nao gerar cobranca para terceiros. Explicar ao lojista como habilitar."}
    if st.get("dailyLimit") is None or st.get("dailyUsed") is None:
        raise Erro("resposta_invalida", "A API nao informou o limite diario.")
    left = max(dec(st["dailyLimit"]) - dec(st["dailyUsed"]), Decimal(0))
    out = {**mudou, "dailyRemaining": left}
    if amount > left:
        return {**out, "decision": "limite_insuficiente",
                "action": "Avisar o lojista. Ao cliente, usar a mensagem neutra, sem citar limite."}
    p = partner(st)
    if p.get("kycLimitWithKyc") is not None and amount > dec(p["kycLimitWithKyc"]):
        return {**out, "decision": "acima_do_maximo", "action": "Valor acima do maximo por pagador."}
    # Sem o limite na resposta, exige documento (falha para o lado seguro).
    kyc = dec(p.get("kycLimitNoKyc") or 0)
    w = api("GET", "/users/wallets").get("liquid") or {}
    if not own and w.get("status") != "validated":
        return {**out, "decision": "carteira_pendente",
                "action": "Cobrar clientes exige carteira validada. Oferecer /comprar, que ativa a carteira."}
    if own:
        # Pendente pode: e a primeira compra que ativa a carteira.
        if not w.get("address") or w.get("status") not in ("pending", "validated"):
            return {**out, "decision": "sem_carteira",
                    "action": "Orientar a cadastrar a carteira Liquid no app."}
        if w["status"] == "pending" or str(st.get("status")).lower() == "pending":
            out["walletPending"] = True
        return {**out, "decision": "ok"}  # a Tappix ja tem o documento do titular
    if not has_doc and amount > kyc:
        return {**out, "decision": "precisa_documento",
                "action": "Pedir CPF/CNPJ do pagador. Nao dividir a venda para evitar."}
    return {**out, "decision": "ok"}


def order_view(o):
    oid = o.get("orderId") or o.get("id")
    v = {"orderId": oid, "idShort": o.get("idShort") or oid[:8], "ref": oid[-6:].upper(),
         "status": o.get("status"), "type": o.get("type"), "amountBrl": o.get("amountBrl"),
         "pixCode": o.get("pixCode")}
    if o.get("expiresAt"):
        v["expiresAt"] = o["expiresAt"]
        v["expiresAtBrasilia"] = brt(o["expiresAt"])
    return v


def split_customer(customer):
    """'Marcos 1234' -> ('Marcos', '1234'). O telefone e opcional."""
    m = re.fullmatch(r"(.*?\S)\s+(\+?[\d ()-]*\d{4})", customer.strip())
    return (m[1], m[2].strip()) if m else (customer.strip(), None)


def money(v):
    return "R$ " + f"{dec(v):,.2f}".replace(",", "x").replace(".", ",").replace("x", ".")


def is_own(r):
    return r.get("description") == PROPRIA


def order_line(r):
    """Linha padrao do pedido para o lojista."""
    dia = lambda s: parse_dt(s).astimezone(BRT).strftime("%d/%m às %H:%M")
    nome, fone = split_customer(r["customer"])
    prod = r["description"].strip()
    partes = ["Cliente: " + ("não informado" if nome == "Sem nome" else nome)]
    if fone:
        partes.append("Telefone: " + fone)
    partes.append("Produto: " + ("não informado" if prod == "Sem descrição" else prod[:1].upper() + prod[1:]))
    if is_own(r):
        partes = [PROPRIA]
    partes.append(money(r["amountBrl"]))
    if r.get("orderId"):
        partes.append(f"pedido {r['orderId'][:8]}-{r['orderId'][-6:].upper()}")
    st = r["status"]
    if st in ABERTAS:
        if r.get("expiresAt"):
            venceu = parse_dt(r["expiresAt"]) < datetime.now(timezone.utc)
            partes.append(("venceu " if venceu else "vence ") + dia(r["expiresAt"]))
        fim = "" if st == "pending" else " — pagamento em processamento, ainda não confirmado"
        return ", ".join(partes) + fim
    if st == "confirmed":
        partes.append("pago " + dia(r["paidAt"]) if r.get("paidAt") else "pago")
        if r.get("finishedAt"):
            envio = " ".join(x for x in (r.get("carrier"), r.get("tracking")) if x)
            partes.append("finalizado " + dia(r["finishedAt"]) + (f", {envio}" if envio else ""))
        return ", ".join(partes)
    fim = {"expired": "venceu sem pagamento", "cancelled": "cancelado", "refunded": "devolvido",
           "blocked": "bloqueado", "failed": "falhou", "unknown": "sem confirmação da Tappix",
           "not_created": "não foi criada"}
    return ", ".join(partes + [fim.get(st, "situação desconhecida")])


def pix_crc(text):
    """CRC16 do padrao Pix (BR Code), calculado sobre tudo antes dos 4 ultimos caracteres."""
    c = 0xFFFF
    for b in text.encode():
        c ^= b << 8
        for _ in range(8):
            c = ((c << 1) ^ 0x1021 if c & 0x8000 else c << 1) & 0xFFFF
    return f"{c:04X}"


def customer_messages(o, customer, description, with_document, new_code=False):
    """Duas mensagens para encaminhar juntas: a cobranca e o codigo Pix sozinho.

    Bloco de tres crases, testado no app do banco: o botao copia so o codigo. Com crases simples
    ou texto puro (asteriscos escapados ou nao), o banco recusou. Nao trocar sem testar um pagamento."""
    pix = o["pixCode"]
    if pix[-8:-4] != "6304" or pix_crc(pix[:-4]) != pix[-4:].upper() or "`" in pix or "\n" in pix:
        raise Erro("pix_invalido", f"A ordem {o.get('orderId')} veio com codigo Pix invalido. Nao envie ao cliente.")
    v = order_view(o)
    limpo = lambda s: re.sub(r"\s+", " ", re.sub(r"[*_~`<>\[\]]", "", s)).strip()
    nome = "" if customer == "Sem nome" else split_customer(limpo(customer))[0]
    produto = "Compra" if description == "Sem descrição" else limpo(description)
    linhas = [f"Oi, {nome}! Segue o Pix da sua compra:" if nome else "Oi! Segue o Pix da sua compra:", "",
              f"**{produto}**: {money(v['amountBrl'])}", f"Pedido {v['idShort']}-{v['ref']}",
              f"Válido até {v['expiresAtBrasilia']}", "", "👇 **O código Pix está na próxima mensagem.** Toque no ícone de copiar, no canto do quadro, "
              "e cole no app do seu banco, em Pix copia e cola."]
    if description == PROPRIA:
        linhas = [f"Sua compra de {money(v['amountBrl'])} está pronta para pagar.", "",
                  f"Pedido {v['idShort']}-{v['ref']}", f"Válido até {v['expiresAtBrasilia']}", "",
                  "👇 **O código Pix está na próxima mensagem.** Toque no ícone de copiar, no canto do quadro, "
                  "e cole no app do seu banco, em Pix copia e cola.", "",
                  "**Pague de uma conta no seu nome.** Pix enviado da conta de outra pessoa é recusado. "
                  "O recebedor pode aparecer com o nome de um parceiro da Tappix Pay."]
        return {"customerMessage": "\n".join(linhas), "pixMessage": f"```\n{pix}\n```"}
    if new_code:
        linhas[1:1] = ["", "Este código substitui o anterior. Se você já pagou, não pague de novo."]
    # Sem CPF/CNPJ informado nao ha titular para comparar: o aviso so vale quando o documento foi pedido.
    titular = ("**Pague de uma conta no seu próprio nome.** Pix enviado da conta de outra pessoa é recusado. "
               if with_document else "")
    linhas += ["", titular + "O Pix é processado por um parceiro da Tappix Pay, então o recebedor pode aparecer com nome "
               "diferente do nosso. Confira o valor antes de confirmar."]
    return {"customerMessage": "\n".join(linhas), "pixMessage": f"```\n{pix}\n```"}


def get_order(oid):
    if not UUID_RE.fullmatch(oid):
        raise Erro("id_invalido", "Use o orderId completo; o idShort pode se repetir.")
    o = api("GET", "/orders/" + oid)
    update_ledger(oid, status=o.get("status"))
    return o


def detail_fields(customer, description):
    """Cliente e produto no formato da API, dentro dos limites dela."""
    f = contract()["buy_fields"]
    limpo = lambda s, n: re.sub(r"\s+", " ", re.sub(r"[\x00-\x1f\x7f]", " ", s)).strip()[:n].strip()
    nome, fone = split_customer(customer)
    fone = re.sub(r"[^0-9 +()-]", "", fone or "")
    if len(fone) > 20:
        fone = re.sub(r"\D", "", fone)[-20:]
    out = {f["description"]: "" if description == "Sem descrição" else limpo(description, 255),
           f["customer_name"]: "" if nome == "Sem nome" else limpo(nome, 80), f["customer_phone"]: fone}
    return {k: v for k, v in out.items() if v}


def list_orders(start, end):
    fmt, seen, offset = contract()["order_date_format"], {}, 0
    while True:
        r = api("GET", "/orders", {"start": start.strftime(fmt), "end": end.strftime(fmt),
                                   "limit": 100, "offset": offset})
        data, total = r["data"] if "data" in r else r.get("orders", []), r["pagination"]["total"]
        for o in data:
            o["id"] = o.get("orderId") or o.get("id")
            if not UUID_RE.fullmatch(str(o["id"])):
                # Com id de 8 caracteres, ordens criadas no mesmo minuto se confundem.
                raise Erro("lista_incompativel", "A listagem veio sem o id completo das ordens.")
        novos = [o for o in data if o["id"] not in seen]
        seen.update((o["id"], o) for o in novos)
        if len(seen) >= total:
            return list(seen.values())
        if not novos:
            raise Erro("lista_incompleta", f"A API informou {total} ordens, mas so {len(seen)} vieram.")
        offset += len(data)


# ---------- comandos ----------

def cmd_keygen(a):
    key = HOME / "device_private.pem"
    if key.exists() and not a.force:
        raise Erro("chave_existe", "Ja existe uma chave. Trocar invalida o cadastro atual (--force).")
    private_write(key, openssl("ecparam", "-name", "prime256v1", "-genkey", "-noout"))
    return cmd_pubkey(a)


def cmd_pubkey(a):
    key = HOME / "device_private.pem"
    if not key.exists():
        raise Erro("sem_chave", "Rode keygen primeiro.")
    pem = openssl("ec", "-in", str(key), "-pubout").decode()
    b64 = "".join(l for l in pem.splitlines() if "-----" not in l)
    out = {"publicKey": b64, "fingerprint": hashlib.sha256(base64.b64decode(b64)).hexdigest()[:16]}
    if a.user:
        user = a.user.lstrip("@")
        if not re.fullmatch(r"[A-Za-z0-9._-]{2,40}", user):
            raise Erro("usuario_invalido", "Nome de usuario invalido.")
        out["message"] = f"Gere uma apiKey para o usuario @{user}, publicKey {b64}. Comando: /cadastrar"
        out["whatsappLink"] = f"https://wa.me/{SUPORTE}?text=" + urllib.parse.quote(out["message"], safe="")
    return out


def cmd_set_key(a):
    k = sys.stdin.read().strip()
    if not k or re.search(r"\s", k) or "PRIVATE" in k:
        raise Erro("api_key_invalida", "apiKey vazia ou em formato inesperado.")
    private_write(HOME / "api_key", k.encode())
    return {"ok": True}


def cmd_status(a):
    ft, st = api("GET", "/config/app-features"), api("GET", "/users/status")
    p = partner(st)
    return {**commerce_change(st), "environment": ENV, "accountStatus": st.get("status"),
            "buyEnabled": ft.get("buyEnabled"), "maintenanceMode": ft.get("maintenanceMode"),
            "commerceEnabled": st.get("commerceEnabled"), "level": st.get("level"),
            "dailyUsed": st.get("dailyUsed"), "dailyLimit": st.get("dailyLimit"),
            "documentRequiredAbove": p.get("kycLimitNoKyc")}


def cmd_diag(a):
    """Descobre por que a API recusa a credencial. So GET, so sandbox, sem mostrar segredos."""
    if ENV != "sandbox":
        raise Erro("ambiente", "O diagnostico so roda no sandbox.")
    c = contract()
    kf = HOME / "api_key"
    key = kf.read_text().strip() if kf.exists() else ""
    out = {"fingerprint": cmd_pubkey(argparse.Namespace(user=None))["fingerprint"],
           "apiKeyLength": len(key), "apiKeySha256": hashlib.sha256(key.encode()).hexdigest()[:12], "tests": []}
    for enc, ts in (("der-base64", "iso"), ("der-base64", "unix"), ("der-base64", "iso_ms"), ("der-base64", "unix_ms")):
        req = build_request("GET", "/config/app-features", c={**c, "signature_encoding": enc, "timestamp_format": ts})
        try:
            try:
                r = urllib.request.build_opener(SemRedirect).open(req, timeout=20)
            except urllib.error.HTTPError as e:
                r = e
            with r:
                code, text, when = r.status, r.read(2000).decode("utf-8", "replace"), r.headers.get("Date")
        except OSError:
            raise Erro("sem_resposta", "Sem resposta da API.")
        if when and "clockSkewSeconds" not in out:
            try:
                srv = datetime.strptime(when, "%a, %d %b %Y %H:%M:%S GMT").replace(tzinfo=timezone.utc)
                out["clockSkewSeconds"] = round((datetime.now(timezone.utc) - srv).total_seconds())
            except ValueError:
                pass
        out["tests"].append({"signature": enc, "timestamp": ts, "http": code,
                             "reply": (text.replace(key, "[apiKey]") if key else text)[:300]})
    certos = [t["timestamp"] for t in out["tests"] if t["http"] == 200]
    out["conclusion"] = ("credencial_ok" if c["timestamp_format"] in certos else
                         "formato_de_horario: a API aceita " + ", ".join(certos) if certos else
                         "credencial: conferir se a apiKey esta ativa e ligada a chave publica deste fingerprint")
    return out


def cmd_wallets(a):
    return api("GET", "/users/wallets")


def cmd_check(a):
    return decide(amount_arg(a.amount), a.has_document)


def cmd_quote(a):
    """Simulacao de taxas. Nao cria ordem."""
    x = contract()["buy_extra"]
    q = api("POST", "/orders/buy/quote", body={"amountBrl": float(amount_arg(a.amount)),
                                               "asset": x["toAsset"], "network": x["toNetwork"]})
    return {k: q.get(k) for k in ("grossAmount", "partnerFeeTotal", "tappixFeeTotal", "netAmount", "asset")}


def cmd_buy(a):
    amount = amount_arg(a.amount)
    doc = valid_document(sys.stdin.read()) if a.document_stdin else None
    if a.description.strip().casefold() == PROPRIA.casefold():
        raise Erro("use_comprar", "Para compra do proprio lojista, use self-buy.")
    if not a.approved:
        raise Erro("falta_aprovacao", "Mostre valor, produto e cliente ao lojista e so use --approved apos o sim.")
    return create(a, amount, doc)


def cmd_self_buy(a):
    """/comprar: compra do proprio lojista, paga por ele. Nao serve para cobrar clientes."""
    if not a.approved:
        raise Erro("falta_aprovacao", "Mostre o valor ao lojista e so use --approved apos o sim.")
    a.customer, a.description, a.payer_name = "Sem nome", PROPRIA, None
    return create(a, amount_arg(a.amount), None)


def same_sale(r, s):
    return r["customer"].casefold() == s["customer"].casefold() and dec(r["amountBrl"]) == dec(s["amountBrl"])


def create(a, amount, doc, replaces=None):
    own = a.description == PROPRIA
    now = datetime.now(timezone.utc)
    for r in ledger():
        igual = (r["customer"].casefold() == a.customer.casefold() and dec(r["amountBrl"]) == amount)
        if not igual or a.allow_duplicate or (replaces and r["orderId"] == replaces):
            continue
        if r["status"] == "unknown":
            raise Erro("ordem_incerta", "Uma tentativa igual ficou sem resposta. Rode orders para "
                                        "localizar a ordem antes de repetir com --allow-duplicate.")
        if r["status"] == "pending" and parse_dt(r["expiresAt"]) > now:
            raise Erro("ordem_duplicada", f"Ja existe cobranca aberta igual: {r['orderId']}")
    d = decide(amount, bool(doc), own)
    if d["decision"] != "ok":
        return d
    c = contract()
    body = {**c["buy_extra"], c["buy_fields"]["amount"]: float(amount), **detail_fields(a.customer, a.description)}
    if doc:
        body[c["buy_fields"]["payer_document"]] = format_document(doc)
        if a.payer_name:
            body[c["buy_fields"]["payer_name"]] = a.payer_name.strip()
    if own:
        body["flagCommerce"] = False
    # Grava antes do POST: se a rede cair, a tentativa nao se perde nem e repetida.
    row = {"localId": str(uuid.uuid4()), "orderId": None, "status": "unknown", "customer": a.customer,
           "description": a.description, "amountBrl": str(amount), "withDocument": bool(doc),
           "createdAt": now.strftime("%Y-%m-%dT%H:%M:%SZ"), "expiresAt": None, "replaces": replaces}
    with editing() as rows:
        if a.allow_duplicate:  # o lojista conferiu no app: a tentativa anterior deixa de ser um problema
            for r in rows:
                if r["status"] == "unknown" and same_sale(r, row):
                    r.update(status="not_created", notified=True)
        rows.append(row)
    try:
        o = api("POST", "/orders/buy", body=body)
    except Erro as e:
        if e.code in ("sem_resposta", "erro_api"):
            raise Erro("ordem_incerta", "Sem confirmacao da API. NAO repita: a verificacao (sync) confere em "
                                        "alguns minutos se a cobranca foi criada.")
        with editing() as rows:
            rows[:] = [r for r in rows if r["localId"] != row["localId"]]
        raise
    if not UUID_RE.fullmatch(str(o.get("orderId"))) or not o.get("expiresAt"):
        raise Erro("ordem_incerta", "Resposta incompleta da API. NAO repita: a verificacao (sync) confere.")
    with editing() as rows:
        for r in rows:
            if r["localId"] == row["localId"]:
                r.update(orderId=o["orderId"], status=o.get("status") or "pending", expiresAt=o["expiresAt"],
                         pixCode=o.get("pixCode"))
    if o.get("amountBrl") is not None and dec(o["amountBrl"]) != amount:
        raise Erro("valor_divergente", f"A ordem {o['orderId']} voltou com valor diferente. Nao envie ao cliente.")
    if not o.get("pixCode"):
        o = {**o, **{k: v for k, v in get_order(o["orderId"]).items() if v is not None}}
    if not o.get("pixCode"):
        raise Erro("sem_pix", f"Ordem {o['orderId']} criada sem codigo Pix. Consulte de novo antes de enviar.")
    v = {**order_view(o), **{k: d[k] for k in ("commerceChanged", "walletPending") if k in d},
         "decision": "ok", "customer": a.customer, "description": a.description,
         **customer_messages(o, a.customer, a.description, bool(doc), bool(replaces))}
    # A API pode devolver um link do parceiro: ele nao e repassado, para a cobranca ficar so com a loja.
    qr = str(o.get("pixQrCode") or "")
    m = re.fullmatch(r"(?:data:image/png;base64,)?(iVBOR[A-Za-z0-9+/=]+)", qr)
    if m:
        p = HOME / f"qr-{o['orderId']}.png"
        private_write(p, base64.b64decode(m[1]))
        v["qrFile"] = str(p)
    return v


def cmd_resend(a):
    """/reenviar: devolve a mesma cobranca se ainda da tempo de pagar; senao cria outra igual."""
    if not UUID_RE.fullmatch(a.id):
        raise Erro("id_invalido", "Use o orderId completo; o idShort pode se repetir.")
    rows = ledger()
    r = next((r for r in rows if r["orderId"] == a.id), None)
    if not r:
        raise Erro("nao_encontrado", "Pedido fora do registro. Rode orders primeiro.")
    while True:  # se ja foi substituida, usa sempre a mais nova
        nova = next((x for x in rows if x.get("replaces") == r["orderId"]
                     and x["status"] != "not_created"), None)
        if not nova:
            break
        if not nova["orderId"]:
            raise Erro("ordem_incerta", "A nova cobranca ficou sem resposta. Rode orders antes de repetir.")
        # A antiga pode ter sido paga no ultimo minuto.
        if get_order(r["orderId"]).get("status") == "confirmed":
            break
        r = nova
    o = get_order(r["orderId"])
    st = o.get("status")
    if st == "confirmed":
        return {"action": "ja_paga", **order_view({**o, "pixCode": None})}
    if st in ("processing", "pending_pix2fa"):
        return {"action": "em_processamento", **order_view({**o, "pixCode": None})}
    if st in ("failed", "blocked", "refunded"):
        return {"action": "problema", **order_view({**o, "pixCode": None})}
    if st == "pending" and parse_dt(o["expiresAt"]) - datetime.now(timezone.utc) > MARGEM_REENVIO:
        bloqueio = account_block(api("GET", "/users/status"), is_own(r))
        if bloqueio:
            return {"action": "nao_gerada", **bloqueio}
        o = {**o, "orderId": r["orderId"], "pixCode": o.get("pixCode") or r.get("pixCode")}
        if not o["pixCode"]:
            raise Erro("sem_pix", "A API nao devolveu o codigo Pix desta ordem.")
        update_ledger(r["orderId"], sentAt=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))
        v = {"action": "reenviada", "nextCheckMinutes": 1, **order_view(o), "customer": r["customer"], "description": r["description"],
             **customer_messages(o, r["customer"], r["description"], r["withDocument"], bool(r.get("replaces")))}
        return v
    doc = valid_document(sys.stdin.read()) if a.document_stdin else None
    a.customer, a.description, a.allow_duplicate = r["customer"], r["description"], False
    v = create(a, dec(r["amountBrl"]).quantize(Decimal("0.01")), doc, r["orderId"])
    return {"action": "nova_cobranca", "replaces": r["orderId"], **v} if v["decision"] == "ok" else \
        {"action": "nao_gerada", **v}


def cmd_order(a):
    o = get_order(a.id)
    v = order_view(o)
    r = next((r for r in ledger() if r["orderId"] == a.id), None)
    if r and o.get("pixCode") and o.get("status") in ABERTAS and parse_dt(o["expiresAt"]) > datetime.now(timezone.utc):
        v.update(customer_messages(o, r["customer"], r["description"], r["withDocument"]))
    return v


def cmd_wait(a):
    """Consulta ate status final, expiracao ou --max-seconds."""
    stop, o = time.monotonic() + a.max_seconds, None
    while True:
        try:
            o = get_order(a.id)
        except Erro as e:
            if e.code not in ("sem_resposta", "erro_api", "muitas_requisicoes"):
                raise
        if o:
            venceu = o.get("expiresAt") and datetime.now(timezone.utc) > parse_dt(o["expiresAt"]) + timedelta(seconds=90)
            if o.get("status") in FINAL:
                update_ledger(a.id, notified=True)
            if o.get("status") in FINAL or venceu:
                return {**order_view(o), "final": o.get("status") in FINAL}
        if time.monotonic() + a.interval > stop:
            if not o:
                raise Erro("sem_resposta", "Nao foi possivel consultar a ordem.")
            return {**order_view(o), "final": False, "action": "Continuar consultando depois."}
        time.sleep(a.interval)


def merge(r, o):
    """Traz para o registro local o que a Tappix guarda. E o que restaura o historico em um Muse novo."""
    if r.get("detailsPending"):
        o = {k: v for k, v in o.items() if k not in ("customerName", "customerPhone", "description")}
    if o.get("customerName"):
        r["customer"] = " ".join(x for x in (o["customerName"], o.get("customerPhone")) if x)
    if o.get("description"):
        r["description"] = o["description"]
    r["detailsMissing"] = not (o.get("customerName") or o.get("description"))
    if r.get("finishPending"):
        return  # mudanca local ainda nao enviada vale mais
    if o.get("fulfilledAt"):
        r.update(finishedAt=o["fulfilledAt"], carrier=o.get("carrier"), tracking=o.get("trackingCode"), finishSynced=True)
    elif r.get("finishSynced"):  # despacho desfeito em outro lugar
        r.update(finishedAt=None, carrier=None, tracking=None, finishSynced=False)


def send_finish(r):
    body = {"fulfilled": bool(r.get("finishedAt"))}
    if body["fulfilled"]:
        body.update({k: v[:120] for k, v in (("carrier", r.get("carrier")), ("trackingCode", r.get("tracking"))) if v})
    return api("PATCH", f"/orders/{r['orderId']}/fulfillments", body=body)


def push_local(rows):
    """Envia a Tappix o que so existe aqui. Para no primeiro erro: tenta de novo no proximo /pedidos."""
    for r in [r for r in rows if r["orderId"] and (r.get("finishPending") or r.get("detailsMissing") or r.get("detailsPending"))][:20]:
        try:
            if r.get("finishPending"):
                send_finish(r)
                update_ledger(r["orderId"], finishPending=False, finishSynced=bool(r.get("finishedAt")))
            campos = detail_fields(r["customer"], r["description"])
            if (r.get("detailsMissing") or r.get("detailsPending")) and campos:
                api("PATCH", f"/orders/{r['orderId']}/details", body=campos)
                update_ledger(r["orderId"], detailsMissing=False, detailsPending=False)
        except Erro:
            return


def settle(rows, api_orders, conhecidas, since, now):
    """Resolve as tentativas sem resposta: liga a ordem da API ou conclui que ela nao foi criada."""
    daqui = {r["orderId"] for r in rows if r["orderId"] and "replaces" in r}  # criadas aqui: ja tem dono
    for r in (r for r in rows if r["status"] in ("unknown", "not_created")):
        t0 = parse_dt(r["createdAt"])
        refeita = any(x is not r and same_sale(x, r) and parse_dt(x["createdAt"]) > t0 for x in rows)
        atraso = lambda o: (parse_dt(o["createdAt"]) - t0).total_seconds()
        # Janela larga: com relogio adiantado ou atrasado, a duvida continua, em vez de virar "nao criada".
        perto = [o for i, o in api_orders.items() if i not in daqui and dec(o["amountBrl"]) == dec(r["amountBrl"])
                 and abs(atraso(o)) <= 600]
        livres = [o for o in perto if o["id"] not in conhecidas]
        c = [o for o in livres if -5 <= atraso(o) <= 120]
        nome = detail_fields(r["customer"], "").get(contract()["buy_fields"]["customer_name"])
        if len(c) != 1 and nome:
            c = [o for o in livres if o.get("customerName") == nome]
        if len(c) == 1:
            r.update(orderId=c[0]["id"], status=c[0]["status"], expiresAt=c[0].get("expiresAt"), found=not refeita, notified=False)
            conhecidas.add(r["orderId"])
            daqui.add(r["orderId"])
        elif r["status"] == "unknown" and not perto and now - t0 >= ESPERA_INCERTA and day(r["createdAt"]) >= since:
            r.update(status="not_created", notified=refeita)


def attempts(rows):
    """Resultado das tentativas sem resposta, devolvido uma unica vez."""
    out = {"found": [], "notCreated": []}
    for r in rows:
        if r.pop("found", None) and r["status"] == "pending":
            out["found"].append(row_view(r))
        elif r["status"] == "not_created" and not r.get("notified"):
            r["notified"] = True
            out["notCreated"].append(row_view(r))
    return {k: v for k, v in out.items() if v}


def checking(rows):
    ontem = datetime.now(timezone.utc) - timedelta(days=1)
    return [r for r in rows if r["status"] == "unknown" and parse_dt(r["createdAt"]) > ontem]


def refresh(days):
    """Atualiza o registro local com uma unica listagem da API, em vez de uma consulta por ordem."""
    now, today = datetime.now(timezone.utc), datetime.now(BRT).date()
    nova = not (HOME / "vendas.json").exists()  # instalacao nova: recupera o historico
    for n in ([365, 90, 30] if nova else []) + [days]:
        try:
            lista = list_orders(today - timedelta(days=n), today + timedelta(days=1))
            break
        except Erro as e:  # a API pode limitar o periodo: tenta um menor
            if e.code != "requisicao_recusada" or n == days:
                raise
    api_orders = {o["id"]: o for o in lista
                  if o.get("type") == "buy" and o.get("channel") == "saas"}
    corte = settings()["historyFrom"]
    antigas = [r["orderId"] for r in ledger() if r["status"] in ABERTAS and r["orderId"] not in api_orders]
    avulsas = {i: api("GET", "/orders/" + i).get("status") for i in antigas}
    with editing() as rows:
        conhecidas = {r["orderId"] for r in rows}
        settle(rows, api_orders, conhecidas, today - timedelta(days=n), now)
        for r in rows:
            novo = api_orders.get(r["orderId"], {}).get("status") or avulsas.get(r["orderId"])
            if novo:
                r["status"] = novo
            pago = api_orders.get(r["orderId"], {}).get("confirmedAt")
            if pago:
                r["paidAt"] = pago
            if r["orderId"] in api_orders:
                merge(r, api_orders[r["orderId"]])
        for i, o in api_orders.items():
            if i not in conhecidas and not (corte and day(o["createdAt"]).isoformat() < corte):
                rows.append({"localId": str(uuid.uuid4()), "orderId": i, "status": o["status"], "customer": "Sem nome",
                             "description": "Sem descrição", "amountBrl": str(o["amountBrl"]), "withDocument": True,
                             "createdAt": o["createdAt"], "expiresAt": o.get("expiresAt"),
                             "paidAt": o.get("confirmedAt"), "notified": o["status"] in FINAL})
                merge(rows[-1], o)
        return list(rows)


def row_view(r):
    v = {k: r.get(k) for k in ("orderId", "customer", "description", "amountBrl", "status")}
    v["line"] = order_line(r)
    if r.get("orderId"):
        v.update(idShort=r["orderId"][:8], ref=r["orderId"][-6:].upper())
    v["createdAtBrasilia"] = brt(r["createdAt"])
    if r["status"] in ABERTAS and r.get("expiresAt"):
        v["expiresAtBrasilia"] = brt(r["expiresAt"])
        v["overdue"] = parse_dt(r["expiresAt"]) < datetime.now(timezone.utc)
    for k in ("paidAt", "finishedAt", "carrier", "tracking"):
        if r.get(k):
            v[k] = brt(r[k]) if k.endswith("At") else r[k]
    return v


def with_links(r, rows):
    """Avisa quando a ordem paga tem uma irma (substituida ou substituta) aberta ou tambem paga."""
    v = row_view(r)
    irmas = [x for x in rows if x is not r and x["orderId"] and
             (x["orderId"] == r.get("replaces") or x.get("replaces") == r["orderId"])]
    if r["status"] == "confirmed":
        for x in irmas:
            if x["status"] == "confirmed":
                v["doublePaidWith"] = x["orderId"]
            elif x["status"] in ABERTAS:
                v["stillPayable"] = x["orderId"]
    return v


def cmd_orders(a):
    """/pedidos: pendente, pago (falta despachar) e finalizado; vencidas e problemas a parte."""
    if a.days is not None and not 1 <= a.days <= 90:
        raise Erro("periodo", "Use de 1 a 90 dias.")
    c, now = settings(), datetime.now(timezone.utc)

    def fora(quando, dias, escondido):
        """Com --days o lojista pediu para ver tudo do periodo, inclusive o que limpou."""
        q = parse_dt(quando)
        return q < now - timedelta(days=a.days or dias) or bool(not a.days and escondido and q <= parse_dt(escondido))
    g = {"pendente": [], "pago": [], "finalizado": [], "vencido": [], "problema": [], "minhasCompras": []}
    rows = refresh(max(a.days or 0, 7))
    push_local(rows)
    with editing() as atuais:
        novidades = attempts(atuais)
    trocadas = {r["replaces"] for r in rows if r.get("replaces") and r["orderId"]}
    for r in sorted(rows, key=lambda r: parse_dt(r["createdAt"])):
        st = r["status"]
        if st == "not_created":
            continue
        k = ("pendente" if st in ABERTAS else "vencido" if st in ("expired", "cancelled")
             else "problema" if st != "confirmed" else "finalizado" if r.get("finishedAt") else "pago")
        # Pendentes, pagos sem despacho e problemas aparecem sempre; o resto respeita o periodo.
        if k in ("pendente", "vencido") and r["orderId"] in trocadas:
            continue
        if is_own(r) and k in ("pendente", "pago"):
            if k == "pendente" or not fora(r.get("paidAt") or r["createdAt"], c["finishedDays"], c["finishedHiddenAt"]):
                g["minhasCompras"].append(r)
            continue
        if k == "finalizado" and fora(r["finishedAt"], c["finishedDays"], c["finishedHiddenAt"]):
            continue
        if k == "vencido" and fora(r.get("expiresAt") or r["createdAt"], c["expiredDays"], c["expiredHiddenAt"]):
            continue
        g[k].append(r)
    abertas = [r for r in rows if r["status"] in ABERTAS]
    extra = {"nextCheckMinutes": next_check(abertas + checking(rows))} if abertas or checking(rows) else {}
    return {**extra, **novidades, **{k: {"count": len(v), "totalBrl": sum((dec(r["amountBrl"]) for r in v), Decimal(0)),
                "orders": [with_links(r, rows) for r in v]} for k, v in g.items()}}


def next_check(abertas):
    """1 min com pagamento em processamento ou codigo enviado ha menos de 30 min; senao, 5."""
    limite = datetime.now(timezone.utc) - timedelta(minutes=30)
    rapido = any(r["status"] != "pending" or parse_dt(r.get("sentAt") or r["createdAt"]) > limite for r in abertas)
    return 1 if rapido else 5


def cmd_sync(a):
    """Verificacao em segundo plano. Cada mudanca e devolvida uma unica vez."""
    if not any(r["status"] in ABERTAS | {"unknown"} or (r["status"] in FINAL | {"not_created"} and not r.get("notified"))
               for r in ledger()):
        return {"paid": [], "expired": [], "problems": [], "openCount": 0}
    refresh(1)
    out = {"paid": [], "expired": [], "problems": []}
    with editing() as rows:
        trocadas = {r["replaces"] for r in rows if r.get("replaces") and r["orderId"]}
        for r in rows:
            if r["status"] in FINAL and not r.get("notified"):
                r["notified"] = True
                if r["status"] in ("expired", "cancelled") and r["orderId"] in trocadas:
                    continue  # ja foi trocada por outra: nao ha o que avisar
                out["paid" if r["status"] == "confirmed" else
                    "expired" if r["status"] in ("expired", "cancelled") else "problems"].append(with_links(r, rows))
        out.update(attempts(rows))
        abertas = [r for r in rows if r["status"] in ABERTAS] + checking(rows)
        out["openCount"] = len(abertas)
        if abertas:
            out["nextCheckMinutes"] = next_check(abertas)
    return out


def cmd_config(a):
    """/configurar: por quanto tempo finalizados e vencidos ficam na lista."""
    novo = {k: v for k, v in (("finishedDays", a.finished_days), ("expiredDays", a.expired_days)) if v is not None}
    if any(not 1 <= v <= 90 for v in novo.values()):
        raise Erro("periodo", "Use de 1 a 90 dias.")
    c = save_settings(**novo) if novo else settings()
    return {k: c[k] for k in ("finishedDays", "expiredDays", "historyFrom")}


def cmd_clear(a):
    """/limpar: so esconde da lista. O registro e o relatorio nao mudam."""
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    save_settings(**{"finishedHiddenAt" if a.group == "finalizados" else "expiredHiddenAt": now})
    return {"ok": True, "hidden": a.group, "deleted": 0}


def old_rows(rows, days):
    """Linhas que podem ser apagadas: antigas e encerradas. Pendente, pago sem envio e problema nunca entram."""
    if not 30 <= days <= 3650:
        raise Erro("periodo", "So e possivel apagar vendas com 30 dias ou mais.")
    corte = datetime.now(BRT).date() - timedelta(days=days)
    velhas = [r for r in rows if day(r["createdAt"]) < corte]
    apaga = [r for r in velhas if r["status"] in ("expired", "cancelled", "not_created")
             or (r["status"] == "confirmed" and (r.get("finishedAt") or is_own(r)))]
    return corte, apaga, len(velhas) - len(apaga)


def cmd_purge(a):
    """/apagar: zona de perigo. Sem --confirm, so mostra o que seria apagado."""
    with editing() as rows:
        corte, apaga, ficam = old_rows(rows, a.older_than_days)
        frase = f"APAGAR {len(apaga)}"
        out = {"before": corte.strftime("%d/%m/%Y"), "count": len(apaga), "keptOpen": ficam,
               "paidTotalBrl": sum((dec(r["amountBrl"]) for r in apaga if r["status"] == "confirmed"), Decimal(0))}
        if a.confirm is None:
            return {**out, "deleted": False, "confirmPhrase": frase}
        if a.confirm.strip().upper() != frase:
            raise Erro("confirmacao_errada", f"A frase precisa ser exatamente: {frase}")
        # O corte vem antes: sem ele, a API traria as vendas de volta ao relatorio.
        save_settings(historyFrom=max(corte.isoformat(), settings()["historyFrom"] or ""))
        ids = {r["localId"] for r in apaga}
        rows[:] = [r for r in rows if r["localId"] not in ids]
        return {**out, "deleted": True}


def cmd_export(a):
    """Copia em CSV, para guardar antes de apagar."""
    rows = ledger()
    if a.older_than_days is not None:
        rows = old_rows(rows, a.older_than_days)[1]
    p = HOME / f"vendas-{datetime.now(BRT):%Y%m%d-%H%M%S}.csv"
    seguro = lambda v: "'" + v if v[:1] in ("=", "+", "-", "@") else v  # evita formula ao abrir na planilha
    private_write(p, b"")
    with open(p, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["criado", "cliente", "telefone", "produto", "valor", "status", "pago", "finalizado", "envio", "pedido"])
        for r in sorted(rows, key=lambda r: parse_dt(r["createdAt"])):
            nome, fone = split_customer(r["customer"])
            w.writerow([brt(r["createdAt"])[:16], seguro(nome), seguro(fone or ""), seguro(r["description"]),
                        str(r["amountBrl"]).replace(".", ","), r["status"], brt(r["paidAt"])[:16] if r.get("paidAt") else "",
                        brt(r["finishedAt"])[:16] if r.get("finishedAt") else "",
                        seguro(" ".join(x for x in (r.get("carrier"), r.get("tracking")) if x)), r["orderId"] or ""])
    return {"file": str(p), "count": len(rows)}


def cmd_finish(a):
    """/despachar e /finalizar: marca como finalizado. So aceita ordem paga, conferida na hora."""
    if not any(r["orderId"] == a.id for r in ledger()):
        raise Erro("nao_encontrado", "Pedido fora do registro. Rode orders primeiro.")
    if any(r["orderId"] == a.id and is_own(r) for r in ledger()):
        raise Erro("compra_propria", "Compra do proprio lojista nao precisa de despacho.")
    if a.undo:
        novo = {"finishedAt": None, "carrier": None, "tracking": None}
    else:
        if get_order(a.id).get("status") != "confirmed":
            raise Erro("nao_pago", "Pedido sem pagamento confirmado. Nao libere a mercadoria.")
        novo = {"finishedAt": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "carrier": a.carrier, "tracking": a.tracking, "notified": True}
    aviso = {}
    try:
        send_finish({"orderId": a.id, **novo})
        novo.update(finishPending=False, finishSynced=not a.undo)
    except Erro as e:
        if e.code == "conflito":
            raise Erro("nao_pago", "Pedido sem pagamento confirmado. Nao libere a mercadoria.")
        if e.code == "credencial_recusada":
            raise
        # Sem escopo, sem o endpoint ou sem rede: vale aqui e e enviado depois.
        novo["finishPending"] = True
        aviso = {"savedOnlyHere": e.code}
    update_ledger(a.id, **novo)
    return {**row_view(next(r for r in ledger() if r["orderId"] == a.id)), **aviso}


def cmd_edit(a):
    """/editar: corrige cliente, telefone, produto ou rastreio. Valor e pagamento nao mudam."""
    r = next((r for r in ledger() if r["orderId"] == a.id), None)
    if not r:
        raise Erro("nao_encontrado", "Pedido fora do registro. Rode orders primeiro.")
    if not any((a.name, a.phone, a.description, a.carrier, a.tracking)):
        raise Erro("nada_para_editar", "Informe o que mudar: nome, telefone, produto, transportadora ou rastreio.")
    if a.phone and not (re.fullmatch(r"\+?[\d ()-]*\d{4}", a.phone.strip()) and len(a.phone.strip()) <= 20):
        raise Erro("telefone_invalido", "Use so numeros, no minimo os 4 ultimos.")
    if (a.carrier or a.tracking) and not r.get("finishedAt"):
        raise Erro("nao_despachado", "O rastreio so pode ser editado depois do despacho.")
    nome, fone = split_customer(r["customer"])
    nome = " ".join((a.name or nome).split())
    novo = {"customer": " ".join(x for x in (nome, (a.phone or fone or "").strip()) if x),
            "description": " ".join((a.description or r["description"]).split())}
    aviso = {}
    try:
        if a.name or a.phone or a.description:
            novo["detailsPending"] = True
            api("PATCH", f"/orders/{a.id}/details", body=detail_fields(novo["customer"], novo["description"]))
            novo.update(detailsPending=False, detailsMissing=False)
        if a.carrier or a.tracking:
            novo.update(carrier=a.carrier or r.get("carrier"), tracking=a.tracking or r.get("tracking"), finishPending=True)
            send_finish({**r, **novo})
            novo.update(finishPending=False, finishSynced=True)
    except Erro as e:
        if e.code in ("credencial_recusada", "requisicao_recusada"):
            raise
        if a.carrier or a.tracking:
            novo.update(carrier=a.carrier or r.get("carrier"), tracking=a.tracking or r.get("tracking"), finishPending=True)
        aviso = {"savedOnlyHere": e.code}
    update_ledger(a.id, **novo)
    return {**row_view(next(r for r in ledger() if r["orderId"] == a.id)), **aviso}


def summary(orders):
    paid = [o for o in orders if o["status"] == "confirmed"]
    gross = sum((dec(o["amountBrl"]) for o in paid), Decimal(0))
    return {"paidCount": len(paid), "grossBrl": gross,
            "netBrl": sum((dec(o["payoutBrl"]) for o in paid), Decimal(0))
            if all(o.get("payoutBrl") is not None for o in paid) else None,
            "averageBrl": (gross / len(paid)).quantize(Decimal("0.01")) if paid else None,
            "expiredCount": sum(o["status"] == "expired" for o in orders)}


def pct(now, before):
    return ((now - before) / before * 100).quantize(Decimal("0.1")) if before else None


def buckets(orders, by):
    out = {}
    for o in orders:
        if o["status"] != "confirmed":
            continue
        d = parse_dt(o["createdAt"]).astimezone(BRT).date()
        k = {"dia": d.isoformat(), "semana": (d - timedelta(days=d.weekday())).isoformat(),
             "mes": f"{d:%Y-%m}", "trimestre": f"{d.year}-T{(d.month + 2) // 3}"}[by]
        out[k] = out.get(k, Decimal(0)) + dec(o["amountBrl"])
    return dict(sorted(out.items()))


def report(orders, sales, days, today, history_from=None):
    """sales: {orderId: linha do registro local}. Venda = compra do canal saas (API) ou do registro local."""
    if history_from:  # vendas apagadas pelo lojista: a API ainda as devolve, mas ficam fora
        orders = [o for o in orders if o["id"] in sales or day(o["createdAt"]).isoformat() >= history_from]
    ini, prev = today - timedelta(days=days - 1), today - timedelta(days=2 * days - 1)

    def sale(o):
        propria = PROPRIA in (o.get("description"), sales.get(o["id"], {}).get("description"))
        return not propria and (o["id"] in sales or o.get("channel") == "saas")

    def between(a, b, known):
        return [o for o in orders if o["type"] == "buy" and sale(o) == known
                and a <= parse_dt(o["createdAt"]).astimezone(BRT).date() <= b]
    cur, old = between(ini, today, True), between(prev, ini - timedelta(days=1), True)
    s, sp, prod = summary(cur), summary(old), {}
    for o in cur:
        if o["status"] == "confirmed":
            n = o.get("description") or sales.get(o["id"], {}).get("description", "Sem descrição")
            prod[n] = prod.get(n, Decimal(0)) + dec(o["amountBrl"])
    other = summary(between(ini, today, False))
    return {"period": [ini.isoformat(), today.isoformat()], "sales": s, "previousPeriod": sp,
            "grossChangePct": None if history_from and prev.isoformat() < history_from else pct(s["grossBrl"], sp["grossBrl"]),
            "historyFrom": history_from,
            "byDay": buckets(cur, "dia"), "byWeek": buckets(cur, "semana"),
            "byMonth": buckets(cur, "mes"), "byQuarter": buckets(cur, "trimestre"),
            "byProduct": dict(sorted(prod.items(), key=lambda x: -x[1])),
            "unidentifiedBuys": {"paidCount": other["paidCount"], "grossBrl": other["grossBrl"],
                                 "note": "Compras do proprio lojista, na skill ou no app. Nao somar as vendas."}}


def cmd_report(a):
    if not 1 <= a.days <= 366:
        raise Erro("periodo", "Use de 1 a 366 dias.")
    today = datetime.now(BRT).date()
    # Um dia de folga em cada ponta: a API pode filtrar em UTC; o corte exato e local.
    orders = list_orders(today - timedelta(days=2 * a.days), today + timedelta(days=1))
    return report(orders, {r["orderId"]: r for r in ledger() if r["orderId"]}, a.days, today,
                  settings()["historyFrom"])


def main(argv=None):
    p = argparse.ArgumentParser(description="Cliente Tappix Pay (consulta e cobranca)")
    s = p.add_subparsers(dest="cmd", required=True)

    def add(name, fn, *args):
        q = s.add_parser(name)
        q.set_defaults(fn=fn)
        for n, k in args:
            q.add_argument(n, **k)
    flag, need = {"action": "store_true"}, {"required": True}
    add("keygen", cmd_keygen, ("--force", flag), ("--user", {}))
    add("pubkey", cmd_pubkey, ("--user", {}))
    add("set-key", cmd_set_key)
    add("status", cmd_status)
    add("wallets", cmd_wallets)
    add("diag", cmd_diag)
    add("check", cmd_check, ("--amount", need), ("--customer", {}), ("--has-document", flag))
    add("quote", cmd_quote, ("--amount", need))
    add("buy", cmd_buy, ("--amount", need), ("--customer", need), ("--description", need),
        ("--document-stdin", flag), ("--payer-name", {}), ("--approved", flag), ("--allow-duplicate", flag))
    add("self-buy", cmd_self_buy, ("--amount", need), ("--approved", flag), ("--allow-duplicate", flag))
    add("order", cmd_order, ("id", {}))
    add("wait", cmd_wait, ("id", {}), ("--max-seconds", {"type": int, "default": 100}),
        ("--interval", {"type": int, "default": 10}))
    add("resend", cmd_resend, ("id", {}), ("--document-stdin", flag), ("--payer-name", {}))
    add("orders", cmd_orders, ("--days", {"type": int}))
    add("sync", cmd_sync)
    add("edit", cmd_edit, ("id", {}), ("--name", {}), ("--phone", {}), ("--description", {}), ("--carrier", {}),
        ("--tracking", {}))
    dias = {"type": int}
    add("config", cmd_config, ("--finished-days", dias), ("--expired-days", dias))
    add("clear", cmd_clear, ("group", {"choices": ["finalizados", "vencidos"]}))
    add("purge", cmd_purge, ("--older-than-days", {**dias, "required": True}), ("--confirm", {}))
    add("export", cmd_export, ("--older-than-days", dias))
    add("finish", cmd_finish, ("id", {}), ("--carrier", {}), ("--tracking", {}), ("--undo", flag))
    add("report", cmd_report, ("--days", {"type": int, "required": True}))
    a = p.parse_args(argv)
    try:
        out, rc = a.fn(a), 0
    except Erro as e:
        out, rc = {"error": e.code, "message": str(e)}, 1
        if e.detail:
            out["detail"] = e.detail
    print(json.dumps(out, ensure_ascii=False, indent=2,
                     default=lambda v: float(v) if isinstance(v, Decimal) else str(v)))
    return rc


if __name__ == "__main__":
    sys.exit(main())
