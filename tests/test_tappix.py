"""Testes contra uma API simulada que confere a assinatura como descrito no OpenAPI."""
import base64, contextlib, hashlib, io, json, os, re, uuid, stat, subprocess, sys, tempfile, threading, unittest
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).parents[1] / "skills/tappix_pay/scripts"))
import tappix as t

OID = "01a26112-cc8a-732a-95b1-36645f8c5a4d"
PREFIX = "/tappix/api/v1"
PIX = "0002015914MAG GROUP LTDA62070503***6304"
PIX += t.pix_crc(PIX)


class API(BaseHTTPRequestHandler):
    def log_message(self, *a): pass

    def reply(self, obj, code=200):
        self.send_response(code); self.end_headers(); self.wfile.write(json.dumps(obj).encode())

    def handle_any(self):
        S = self.server
        body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        path = self.path.split("?")[0][len(PREFIX):]
        msg = "\n".join([self.command, self.path, self.headers["X-Timestamp"], self.headers["X-Nonce"], body.decode()])
        sig = S.tmp / "sig"; sig.write_bytes(base64.b64decode(self.headers["X-Signature"]))
        ok = subprocess.run(["openssl", "dgst", "-sha256", "-verify", S.tmp / "pub.pem", "-signature", sig],
                            input=msg.encode(), capture_output=True).returncode == 0
        ok = ok and self.headers["X-Timestamp"].isdigit() == S.unix
        if not ok or self.headers["X-Api-Key"] != "k123":
            return self.reply({"message": "recusado " + str(self.headers["X-Api-Key"])}, 401)
        if path == "/config/app-features": return self.reply(S.features)
        if path == "/users/status": return self.reply(S.status)
        if path == "/users/wallets": return self.reply({"liquid": {"address": "lq1...", "status": S.wallet}} if S.wallet else {})
        if path == "/orders/buy":
            S.posts.append(json.loads(body))
            oid = OID if len(S.posts) == 1 else str(uuid.uuid4())
            S.orders[oid] = {"id": oid, "type": "buy", "channel": "saas", "status": "pending", "payoutBrl": 1,
                             "amountBrl": S.posts[-1]["amountBrl"], "createdAt": t.datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.5Z"),
                             "expiresAt": "2099-01-01T00:00:00Z"}
            if S.new_api: S.orders[oid].update({k: S.posts[-1][k] for k in ("description", "customerName", "customerPhone") if k in S.posts[-1]})
            if S.fail: return self.reply({}, 502)
            exp = (datetime.now(timezone.utc) + timedelta(minutes=20)).strftime("%Y-%m-%dT%H:%M:%S.123456Z")
            return self.reply({"orderId": oid, "status": "pending", "pixCode": PIX, "pixQrCode": "string",
                               "amountBrl": f"{S.posts[-1]['amountBrl']:.2f}", "expiresAt": exp}, 201)
        if self.command == "PATCH":
            S.patches.append((path, json.loads(body)))
            if S.new_api is not True: return self.reply({}, S.new_api or 404)
            _, _, oid, what = path.split("/"); o, b = S.orders[oid], S.patches[-1][1]
            if what == "details": o.update(b)
            elif not b["fulfilled"]: [o.pop(k, None) for k in ("fulfilledAt", "carrier", "trackingCode")]
            elif o["status"] != "confirmed": return self.reply({"message": "ORDER_NOT_PAID"}, 409)
            else: o.update({"fulfilledAt": "2026-12-23T16:30:00Z", **{k: v for k, v in b.items() if k != "fulfilled"}})
            return self.reply({**o, "orderId": oid})
        if path == "/orders" and S.max_days:
            q = dict(x.split("=") for x in self.path.split("?")[1].split("&"))
            a, b = (datetime.strptime(q[k], "%d-%m-%Y") for k in ("start", "end"))
            if (b - a).days > S.max_days: return self.reply({"message": "periodo"}, 400)
        if path == "/orders" and S.short_ids:
            return self.reply({"orders": [{**o, "id": i[:8]} for i, o in S.orders.items()], "pagination": {"page": 0, "limit": 100, "total": len(S.orders)}})
        if path == "/orders":
            return self.reply({"data": list(S.orders.values()), "pagination": {"limit": 100, "offset": 0, "total": len(S.orders)}})
        if path == "/orders/" + OID:
            return self.reply({"orderId": OID, "status": S.orders.get(OID, {}).get("status", "confirmed"), "pixCode": None, "type": "buy", "amountBrl": 300.0,
                               "expiresAt": S.orders.get(OID, {}).get("expiresAt", "2026-12-10T18:09:11Z")})
        if path[8:] in S.orders:
            return self.reply({**S.orders[path[8:]], "orderId": path[8:]})
        self.reply({}, 404)
    do_GET = do_POST = do_PATCH = handle_any


class Base(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup)
        self.tmp = Path(d.name)
        self.s = HTTPServer(("127.0.0.1", 0), API)
        self.s.tmp, self.s.posts, self.s.fail, self.s.orders = self.tmp, [], False, {}
        self.s.unix = False
        self.s.new_api, self.s.short_ids, self.s.patches = False, False, []
        self.s.wallet, self.s.max_days = "validated", None
        self.s.features = {"buyEnabled": True, "maintenanceMode": False}
        self.s.status = {"commerceEnabled": True, "dailyUsed": 0, "dailyLimit": 6000.0, "partnerFees": [
            {"asset": "DEPIX", "kycLimitNoKyc": 100.0, "kycLimitWithKyc": 6000.0}]}
        threading.Thread(target=self.s.serve_forever, daemon=True).start()
        self.addCleanup(self.s.server_close); self.addCleanup(self.s.shutdown)
        for p in (mock.patch.object(t, "HOME", self.tmp / "home"), mock.patch.object(t, "ENV", "sandbox"),
                  mock.patch.dict(t.HOSTS, sandbox=f"http://127.0.0.1:{self.s.server_port}{PREFIX}")):
            p.start(); self.addCleanup(p.stop)
        self.run_("keygen"); self.run_("set-key", stdin="k123\n")
        (self.tmp / "pub.pem").write_bytes(t.openssl("ec", "-in", str(t.HOME / "device_private.pem"), "-pubout"))

    def run_(self, *a, stdin=""):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), mock.patch("sys.stdin", io.StringIO(stdin)):
            t.main(list(a))
        return json.loads(out.getvalue())

    def buy(self, amount, *x, customer="Ana", **k):
        return self.run_("buy", "--amount", amount, "--customer", customer, "--description", "Tenis", "--approved", *x, **k)


class Tests(Base):
    def test_files_are_private(self):
        for n in ("device_private.pem", "api_key"):
            self.assertEqual(stat.S_IMODE(os.stat(t.HOME / n).st_mode), 0o600)

    def test_small_sale_needs_no_document(self):
        r = self.buy("99.99")
        self.assertEqual((r["decision"], r["pixCode"]), ("ok", PIX))
        self.assertIn("horário de Brasília", r["expiresAtBrasilia"])
        self.assertNotIn("cpfCnpj", self.s.posts[0])

    def test_exact_limit_needs_no_document(self):
        self.assertEqual(self.buy("100")["decision"], "ok")
        self.assertNotIn("cpfCnpj", self.s.posts[0])

    def test_document_above_limit(self):
        self.assertEqual(self.buy("100.01")["decision"], "precisa_documento")
        self.assertEqual(self.s.posts, [])
        self.assertEqual(self.buy("300", "--document-stdin", stdin="529.982.247-25")["decision"], "ok")
        self.assertEqual(self.s.posts[0]["cpfCnpj"], "529.982.247-25")
        self.assertEqual({k: self.s.posts[0][k] for k in ("toAsset", "toNetwork", "flagCommerce")},
                         {"toAsset": "depix", "toNetwork": "liquid", "flagCommerce": True})
        self.assertNotIn("982", (t.HOME / "vendas.json").read_text())

    def test_document_rule_is_per_charge(self):
        self.assertEqual(self.buy("60")["decision"], "ok")
        self.assertEqual(self.buy("50")["decision"], "ok")

    def test_holder_warning_only_with_document(self):
        aviso, parceiro = "conta no seu próprio nome", "O Pix é processado por um parceiro da Tappix Pay"
        m = self.buy("100")["customerMessage"]
        self.assertNotIn(aviso, m); self.assertNotIn("recusado", m); self.assertIn(parceiro, m)
        m = self.buy("100.01", "--document-stdin", stdin="529.982.247-25")["customerMessage"]
        self.assertIn(aviso, m); self.assertIn(parceiro, m)
        self.assertNotIn(aviso, self.run_("resend", OID)["customerMessage"])

    def test_blocks(self):
        self.s.status["dailyUsed"] = 5950
        self.assertEqual(self.buy("60")["decision"], "limite_insuficiente")
        self.s.status["commerceEnabled"] = False
        self.assertEqual(self.buy("10")["decision"], "sem_modo_comercio")
        self.s.features["buyEnabled"] = False
        self.assertEqual(self.buy("10")["decision"], "indisponivel")
        self.assertEqual(self.s.posts, [])

    def test_schema_strings_and_minimum(self):
        self.s.status.update(dailyUsed="0", dailyLimit="6000.00", partnerFees=[
            {"asset": "depix", "network": "liquid", "kycLimitNoKyc": "100.00", "kycLimitWithKyc": "6000.00"}])
        self.assertEqual(self.buy("50")["decision"], "ok")
        self.assertEqual(self.buy("9.99")["decision"], "abaixo_do_minimo")

    def test_signed_query_string(self):
        self.assertEqual(self.run_("report", "--days", "7")["sales"]["paidCount"], 0)

    def test_missing_kyc_limit_fails_safe(self):
        self.s.status["partnerFees"] = []
        self.assertEqual(self.buy("15")["decision"], "precisa_documento")

    def test_needs_approval(self):
        r = self.run_("buy", "--amount", "10", "--customer", "Ana", "--description", "x")
        self.assertEqual(r["error"], "falta_aprovacao")

    def test_duplicate_and_uncertain(self):
        self.buy("20"); self.assertEqual(self.buy("20")["error"], "ordem_duplicada")
        self.s.fail = True
        self.assertEqual(self.buy("30")["error"], "ordem_incerta")
        self.s.fail = False
        self.assertEqual(self.buy("30")["error"], "ordem_incerta")
        self.assertEqual(len(self.s.posts), 2)

    def test_wait_updates_ledger(self):
        self.buy("20"); self.s.orders[OID]["status"] = "confirmed"
        r = self.run_("wait", OID)
        self.assertTrue(r["final"]); self.assertEqual(r["status"], "confirmed")
        self.assertEqual(self.run_("sync")["paid"], [])  # wait ja avisou

    def count(self):
        return {k: v["count"] for k, v in self.run_("orders").items() if isinstance(v, dict) and v["count"]}

    def test_order_lifecycle(self):
        for n, v in (("Ana", "20"), ("Mateus", "30"), ("Tiago", "40")):
            self.buy(v, customer=n)
        self.assertEqual(self.count(), {"pendente": 3})
        self.assertEqual(self.run_("finish", OID)["error"], "nao_pago")
        ids = list(self.s.orders)
        self.s.orders[ids[0]].update(status="confirmed", confirmedAt="2026-12-22T21:12:00.1Z"); self.s.orders[ids[1]]["status"] = "expired"
        r = self.run_("sync")
        self.assertEqual([x["customer"] for x in r["paid"]], ["Ana"])
        self.assertIn("18:12", r["paid"][0]["paidAt"])
        self.assertEqual([x["customer"] for x in r["expired"]], ["Mateus"]); self.assertEqual(r["openCount"], 1)
        self.assertEqual(self.run_("sync")["paid"], [])
        self.assertEqual(self.count(), {"pendente": 1, "pago": 1, "vencido": 1})
        self.assertEqual(self.run_("finish", OID, "--tracking", "BR1")["tracking"], "BR1")
        self.assertEqual(self.count(), {"pendente": 1, "finalizado": 1, "vencido": 1})
        self.run_("finish", OID, "--undo"); self.assertEqual(self.count()["pago"], 1)

    def test_check_interval(self):
        self.buy("20")
        self.assertEqual(self.run_("sync")["nextCheckMinutes"], 1)
        with t.editing() as rows: rows[0]["createdAt"] = "2026-01-01T00:00:00Z"
        self.assertEqual(self.run_("sync")["nextCheckMinutes"], 5)
        self.assertEqual(self.run_("resend", OID)["nextCheckMinutes"], 1)
        self.assertEqual(self.run_("sync")["nextCheckMinutes"], 1)
        with t.editing() as rows: rows[0]["sentAt"] = "2026-01-01T00:00:00Z"
        self.s.orders[OID]["status"] = "processing"
        self.assertEqual(self.run_("orders")["nextCheckMinutes"], 1)

    def test_paid_seen_in_orders_is_still_announced(self):
        self.buy("20"); self.s.orders[OID]["status"] = "confirmed"; self.run_("orders")
        self.assertEqual(len(self.run_("sync")["paid"]), 1)

    def seed(self):
        def iso(days): return (datetime.now(timezone.utc) - timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")
        def row(n, st, days, fin=None, **k):
            i = str(uuid.UUID(int=n))
            self.s.orders[i] = {"id": i, "type": "buy", "channel": "saas", "status": st, "amountBrl": 10, "payoutBrl": 9, "createdAt": iso(days), "expiresAt": iso(days)}
            return {"localId": str(n), "orderId": i, "status": st, "customer": f"C{n}", "description": "x", "amountBrl": "10", "withDocument": False,
                    "createdAt": iso(days), "expiresAt": iso(days), "notified": True, "finishedAt": iso(fin) if fin is not None else None, **k}
        with t.editing() as rows:
            rows += [row(1, "confirmed", 100, 99), row(2, "expired", 90), row(3, "confirmed", 80), row(4, "blocked", 80),
                     row(5, "confirmed", 20, 3), row(6, "confirmed", 20, 10), row(7, "expired", 1), row(8, "expired", 4)]

    def names(self, group, *x):
        return [o["customer"] for o in self.run_("orders", *x)[group]["orders"]]

    def test_list_retention_and_clear(self):
        self.seed()
        self.assertEqual(self.names("finalizado"), ["C5"])  # conta da finalizacao, nao da criacao
        self.assertEqual(self.names("vencido"), ["C7"]); self.assertEqual(self.names("pago"), ["C3"])
        self.run_("config", "--finished-days", "15"); self.assertEqual(self.names("finalizado"), ["C5", "C6"])
        self.assertEqual(self.run_("config", "--expired-days", "0")["error"], "periodo")
        self.run_("clear", "finalizados"); self.assertEqual(self.names("finalizado"), [])
        self.assertEqual(self.names("finalizado", "--days", "30"), ["C5", "C6"]); self.assertEqual(len(t.ledger()), 8)

    def test_purge(self):
        self.seed()
        self.assertEqual(self.run_("purge", "--older-than-days", "5")["error"], "periodo")
        r = self.run_("purge", "--older-than-days", "60")
        self.assertEqual((r["deleted"], r["count"], r["keptOpen"], r["confirmPhrase"]), (False, 2, 2, "APAGAR 2"))
        self.assertEqual(self.run_("purge", "--older-than-days", "60", "--confirm", "sim")["error"], "confirmacao_errada")
        self.assertEqual(len(t.ledger()), 8); self.assertEqual(self.run_("report", "--days", "200")["sales"]["paidCount"], 4)
        self.assertEqual(self.run_("export", "--older-than-days", "60")["count"], 2)
        self.assertTrue(self.run_("purge", "--older-than-days", "60", "--confirm", "apagar 2")["deleted"])
        self.assertEqual(sorted(r["customer"] for r in t.ledger()), ["C3", "C4", "C5", "C6", "C7", "C8"])
        rep = self.run_("report", "--days", "200")
        self.assertEqual(rep["sales"]["paidCount"], 3); self.assertIsNone(rep["grossChangePct"])
        self.run_("orders", "--days", "90"); self.assertEqual(len(t.ledger()), 6)  # a API nao traz de volta

    def test_history_is_restored_on_new_install(self):
        self.s.new_api = True
        self.buy("20", customer="Marcos 1234"); self.s.orders[OID].update(status="confirmed", confirmedAt="2026-12-23T16:10:00Z")
        self.assertEqual({k: self.s.posts[0][k] for k in ("description", "customerName", "customerPhone")},
                         {"description": "Tenis", "customerName": "Marcos", "customerPhone": "1234"})
        self.assertNotIn("savedOnlyHere", self.run_("finish", OID, "--carrier", "Sedex", "--tracking", "BR1"))
        (t.HOME / "vendas.json").unlink()
        line = self.run_("orders", "--days", "90")["finalizado"]["orders"][0]["line"]
        self.assertIn("Cliente: Marcos, Telefone: 1234, Produto: Tenis", line); self.assertIn("Sedex BR1", line)
        self.assertEqual(self.run_("report", "--days", "7")["byProduct"], {"Tenis": 20.0})
        self.run_("finish", OID, "--undo"); self.assertNotIn("fulfilledAt", self.s.orders[OID])
        self.assertEqual(self.count(), {"pago": 1})

    def test_local_changes_are_sent_later(self):
        for code in (404, 403):  # endpoint ainda nao publicado, apiKey sem o escopo
            self.s.new_api = code; self.s.orders.clear(); self.s.posts.clear(); (t.HOME / "vendas.json").unlink(missing_ok=True)
            self.buy("20", customer="Marcos 1234"); self.s.orders[OID]["status"] = "confirmed"
            self.assertIn("savedOnlyHere", self.run_("finish", OID, "--tracking", "BR1"))
            self.assertEqual(self.count(), {"finalizado": 1})
            self.s.new_api = True; self.run_("orders")
            self.assertEqual((self.s.orders[OID]["customerName"], self.s.orders[OID]["trackingCode"]), ("Marcos", "BR1"))
            n = len(self.s.patches); self.run_("orders"); self.assertEqual(len(self.s.patches), n)

    def test_edit(self):
        self.s.new_api = True; self.buy("20", customer="Marcos 1234"); o = self.s.orders[OID]
        self.assertEqual(self.run_("edit", OID, "--tracking", "X")["error"], "nao_despachado")
        o["status"] = "confirmed"; self.run_("finish", OID, "--carrier", "Sedex", "--tracking", "BR1")
        r = self.run_("edit", OID, "--phone", "4321")
        self.assertIn("Cliente: Marcos, Telefone: 4321, Produto: Tenis", r["line"]); self.assertNotIn("savedOnlyHere", r)
        self.assertEqual((o["customerPhone"], o["customerName"], o["trackingCode"]), ("4321", "Marcos", "BR1"))
        when = t.ledger()[0]["finishedAt"]
        self.assertIn("Sedex BR2", self.run_("edit", OID, "--tracking", "BR2", "--name", "Marcos Lima")["line"])
        self.assertEqual((o["trackingCode"], o["customerName"], t.ledger()[0]["finishedAt"]), ("BR2", "Marcos Lima", when))
        self.assertIn("Telefone: 4321", self.run_("orders")["finalizado"]["orders"][0]["line"])
        for bad in ("abc", "12", "1" * 21): self.assertEqual(self.run_("edit", OID, "--phone", bad)["error"], "telefone_invalido")
        self.assertEqual(self.run_("edit", OID)["error"], "nada_para_editar"); self.assertEqual(len(self.s.posts), 1)

    def test_offline_edit_is_kept_and_sent_later(self):
        self.s.new_api = True; self.buy("20", customer="Marcos 1234"); self.s.new_api = 403
        self.assertIn("savedOnlyHere", self.run_("edit", OID, "--phone", "4321"))
        self.assertIn("4321", self.run_("orders")["pendente"]["orders"][0]["line"]); self.assertEqual(self.s.orders[OID]["customerPhone"], "1234")
        self.s.new_api = True; self.run_("orders"); self.assertEqual(self.s.orders[OID]["customerPhone"], "4321")

    def test_changes_made_elsewhere_win(self):
        self.s.new_api = True; self.buy("20"); o = self.s.orders[OID]; o["status"] = "confirmed"
        o.update(customerName="Ana Lima", fulfilledAt="2026-12-23T16:30:00Z")
        self.assertEqual(self.count(), {"finalizado": 1}); self.assertEqual(t.ledger()[0]["customer"], "Ana Lima")
        del o["fulfilledAt"]; self.assertEqual(self.count(), {"pago": 1})

    def test_truncated_ids_are_refused(self):
        self.buy("20"); self.s.short_ids = True
        self.assertEqual(self.run_("orders")["error"], "lista_incompativel")

    def test_detail_limits(self):
        f = t.detail_fields("J" * 100 + " +(11) 99999-1234 5678 9999", "a\x00b\n" + "x" * 300)
        self.assertEqual((len(f["customerName"]), len(f["description"])), (80, 255)); self.assertLessEqual(len(f["customerPhone"]), 20)
        self.assertTrue(f["description"].startswith("a b x")); self.assertEqual(t.detail_fields("Sem nome", "Sem descrição"), {})

    def test_own_purchase_without_commerce(self):
        self.s.new_api = True; self.s.status["commerceEnabled"] = False
        self.assertEqual(self.buy("20")["decision"], "sem_modo_comercio")
        self.assertEqual(self.run_("self-buy", "--amount", "300")["error"], "falta_aprovacao")
        for w in (None, "cancelled"):
            self.s.wallet = w
            self.assertEqual(self.run_("self-buy", "--amount", "300", "--approved")["decision"], "sem_carteira")
        self.assertEqual(self.s.posts, []); self.s.wallet = "pending"  # a primeira compra ativa a carteira
        r = self.run_("self-buy", "--amount", "300", "--approved")
        self.assertTrue(r["walletPending"]); self.s.wallet = "validated"
        self.assertEqual((r["decision"], self.s.posts[0]["flagCommerce"]), ("ok", False))
        self.assertFalse({"cpfCnpj", "customerName"} & set(self.s.posts[0])); self.assertIn("Sua compra de R$ 300,00", r["customerMessage"])
        self.expire_in(OID, -1); r = self.run_("resend", OID)
        self.assertEqual((r["action"], self.s.posts[1]["flagCommerce"]), ("nova_cobranca", False))
        self.s.orders[r["orderId"]].update(status="confirmed", confirmedAt=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))
        for fresh in (False, True):  # tambem depois de reinstalar
            if fresh: (t.HOME / "vendas.json").unlink()
            o = self.run_("orders"); self.assertEqual((o["pago"]["count"], o["minhasCompras"]["count"] >= 1), (0, True))
            self.assertTrue(o["minhasCompras"]["orders"][-1]["line"].startswith("Compra própria, R$ 300,00, pedido"))
            self.assertEqual(self.run_("report", "--days", "7")["sales"]["paidCount"], 0)
        self.assertEqual(self.run_("finish", r["orderId"])["error"], "compra_propria")

    def test_commerce_change_is_reported_once(self):
        self.s.status["commerceEnabled"] = False
        self.assertNotIn("commerceChanged", self.run_("status"))
        self.s.status["commerceEnabled"] = True
        r = self.run_("self-buy", "--amount", "50", "--approved")
        self.assertEqual((r["commerceChanged"], self.s.posts[-1]["flagCommerce"]), ("liberado", False))  # quem define e o comando
        self.assertNotIn("commerceChanged", self.buy("20")); self.assertIs(self.s.posts[-1]["flagCommerce"], True)
        self.s.status["commerceEnabled"] = False; n = len(self.s.posts)
        r = self.buy("30"); self.assertEqual((r["decision"], r["commerceChanged"]), ("sem_modo_comercio", "suspenso"))
        self.assertEqual(len(self.s.posts), n); self.assertNotIn("commerceChanged", self.buy("30"))

    def test_account_and_wallet_matrix(self):
        #  conta, carteira, modo comercio -> /comprar, /receber
        for acc, wal, com, own, sell in (
                ("active", "pending", False, "ok", "sem_modo_comercio"), ("active", "pending", True, "ok", "carteira_pendente"),
                ("active", "validated", False, "ok", "sem_modo_comercio"), ("active", "validated", True, "ok", "ok"),
                (None, "validated", True, "ok", "ok"),  # API sem o campo
                ("pending", "pending", False, "ok", "carteira_pendente"), ("pending", "validated", True, "ok", "carteira_pendente"),
                ("suspended", "validated", True, "conta_inativa", "conta_inativa"),
                ("blocked", "pending", False, "conta_inativa", "conta_inativa")):
            with self.subTest(acc=acc, wal=wal, com=com):
                (t.HOME / "vendas.json").unlink(missing_ok=True); self.s.posts.clear(); self.s.orders.clear()
                self.s.wallet = wal; self.s.status.update(commerceEnabled=com, status=acc)
                self.assertEqual(self.run_("self-buy", "--amount", "20", "--approved")["decision"], own)
                self.assertEqual(self.buy("30")["decision"], sell)
                self.assertEqual(len(self.s.posts), (own == "ok") + (sell == "ok"))

    def test_inactive_account_cannot_resend(self):
        self.buy("20"); self.s.status["status"] = "blocked"
        for st, dec in (("pending", "carteira_pendente"), ("blocked", "conta_inativa")):
            self.s.status["status"] = st; self.assertEqual(self.run_("resend", OID)["decision"], dec)
        r = self.run_("resend", OID)
        self.assertEqual(r["decision"], "conta_inativa"); self.assertNotIn("pixMessage", r)

    def test_real_status_response(self):
        self.s.status = json.loads("""{"status":"active","level":"vip","dailyUsed":0,"dailyLimit":6000,"feePlan":{"name":"pro"},
            "partnerFees":[{"partner":"eulen","asset":"DEPIX","network":"LIQUID","kycLimitNoKyc":100,"kycLimitWithKyc":6000}],"commerceEnabled":true}""")
        r = self.run_("status")
        self.assertEqual((r["accountStatus"], r["commerceEnabled"], r["documentRequiredAbove"]), ("active", True, 100))
        self.assertEqual(self.buy("100")["decision"], "ok"); self.assertEqual(self.buy("101")["decision"], "precisa_documento")

    def test_history_falls_back_to_shorter_period(self):
        for limit in (91, 31, 8):
            self.s.max_days = limit; (t.HOME / "vendas.json").unlink(missing_ok=True)
            self.assertIn("pendente", self.run_("orders")); self.assertTrue((t.HOME / "vendas.json").exists())

    def test_uncertain_order_is_recovered(self):
        self.s.fail = True; self.buy("30")
        r = self.run_("orders")
        self.assertEqual(r["pendente"]["orders"][0]["customer"], "Ana"); self.assertEqual(r["problema"]["count"], 0)

    def lost(self, amount="20", minutes=0, created=False, **k):
        """Tentativa sem resposta, feita ha alguns minutos."""
        self.s.fail = True; antes = set(self.s.orders)
        self.assertEqual(self.buy(amount, **k)["error"], "ordem_incerta"); self.s.fail = False
        quando = (datetime.now(timezone.utc) - timedelta(minutes=minutes)).strftime("%Y-%m-%dT%H:%M:%SZ")
        with t.editing() as rows: rows[-1]["createdAt"] = quando
        oid = (set(self.s.orders) - antes).pop()
        if created: self.s.orders[oid]["createdAt"] = quando
        else: del self.s.orders[oid]
        return oid

    def test_lost_attempt_waits_before_conclusion(self):
        self.lost(minutes=2); r = self.run_("sync")
        self.assertNotIn("notCreated", r); self.assertEqual((r["openCount"], r["nextCheckMinutes"]), (1, 1))
        self.assertEqual(self.count(), {"problema": 1})
        self.assertEqual(self.buy("20")["error"], "ordem_incerta")

    def test_lost_attempt_not_created_is_told_once_and_can_be_retried(self):
        self.lost(minutes=4); r = self.run_("sync")
        self.assertEqual([x["customer"] for x in r["notCreated"]], ["Ana"]); self.assertEqual(r["openCount"], 0)
        self.assertNotIn("notCreated", self.run_("sync")); self.assertEqual(self.count(), {})
        self.assertEqual(self.buy("20")["decision"], "ok"); self.assertEqual(self.count(), {"pendente": 1})

    def test_lost_attempt_found_is_delivered(self):
        oid = self.lost(minutes=4, created=True); r = self.run_("sync")
        self.assertEqual([x["orderId"] for x in r["found"]], [oid]); self.assertNotIn("found", self.run_("orders"))

    def test_lost_attempt_already_retried_leaves_the_list(self):
        self.lost(minutes=18); self.assertEqual(self.buy("20", "--allow-duplicate")["decision"], "ok")
        self.assertEqual(self.count(), {"pendente": 1}); self.assertNotIn("notCreated", self.run_("sync"))

    def test_stuck_attempt_from_older_version_is_released(self):
        self.lost(minutes=18); self.buy("20", "--allow-duplicate")
        with t.editing() as rows: rows[0].update(status="unknown"); rows[0].pop("notified")
        r = self.run_("orders")
        self.assertNotIn("notCreated", r); self.assertEqual((r["problema"]["count"], r["pendente"]["count"]), (0, 1))

    def test_wrong_clock_keeps_the_doubt(self):
        oid = self.lost(minutes=4, created=True)
        o = self.s.orders[oid]; o["createdAt"] = (datetime.now(timezone.utc) - timedelta(minutes=8)).strftime("%Y-%m-%dT%H:%M:%SZ")
        self.assertNotIn("notCreated", self.run_("sync")); self.assertEqual(self.buy("20")["error"], "ordem_incerta")

    def test_same_value_from_other_customer_does_not_hide_the_answer(self):
        self.buy("20", customer="Bia"); self.lost(minutes=4)
        self.assertEqual([x["customer"] for x in self.run_("sync")["notCreated"]], ["Ana"])

    def test_two_lost_attempts_are_told_apart_by_name(self):
        self.s.new_api = True
        a = self.lost(minutes=4, created=True); b = self.lost(minutes=4, created=True, customer="Bia")
        self.assertEqual({x["customer"]: x["orderId"] for x in self.run_("sync")["found"]}, {"Ana": a, "Bia": b})

    def test_lost_renewal_can_be_repeated(self):
        self.buy("20"); self.expire_in(OID, -1); self.s.orders[OID]["createdAt"] = "2026-01-01T00:00:00Z"
        self.s.fail = True; self.assertEqual(self.run_("resend", OID)["error"], "ordem_incerta"); self.s.fail = False
        del self.s.orders[[i for i in self.s.orders if i != OID][0]]
        with t.editing() as rows: rows[0]["createdAt"], rows[-1]["createdAt"] = "2026-01-01T00:00:00Z", (datetime.now(timezone.utc) - timedelta(minutes=4)).strftime("%Y-%m-%dT%H:%M:%SZ")
        self.assertEqual(len(self.run_("sync")["notCreated"]), 1)
        self.assertEqual(self.run_("resend", OID)["action"], "nova_cobranca")

    def test_order_outside_ledger_appears(self):
        self.buy("20"); (t.HOME / "vendas.json").unlink()
        self.assertEqual(self.run_("orders")["pendente"]["orders"][0]["customer"], "Sem nome")

    def test_parallel_writes_are_not_lost(self):
        self.buy("20")
        with t.editing() as rows: rows[0]["n"] = 0
        def inc():
            for _ in range(20):
                with t.editing() as rows: rows[0]["n"] += 1
        ts = [threading.Thread(target=inc) for _ in range(4)]
        [x.start() for x in ts]; [x.join() for x in ts]
        self.assertEqual(t.ledger()[0]["n"], 80)

    def test_registration_link_has_no_secret(self):
        r = self.run_("pubkey", "--user", "@loja")
        self.assertTrue(r["whatsappLink"].startswith("https://wa.me/5511925832923?text="))
        self.assertNotIn("PRIVATE", r["message"]); self.assertNotIn("k123", r["message"])

    def test_rejected_order_is_not_uncertain(self):
        with mock.patch.object(t, "decide", return_value={"decision": "ok"}):
            with mock.patch.object(t, "api", side_effect=t.Erro("requisicao_recusada", "400")):
                self.assertEqual(self.buy("30")["error"], "requisicao_recusada")
        self.assertEqual(self.buy("30")["decision"], "ok")

    def test_diag_tells_formats_apart_without_secret(self):
        r = self.run_("diag")
        self.assertEqual([x["http"] for x in r["tests"]], [200, 401, 200, 401])
        self.assertEqual(r["conclusion"], "credencial_ok")
        self.assertIn("recusado [apiKey]", r["tests"][1]["reply"]); self.assertNotIn("k123", json.dumps(r))
        with mock.patch.object(t, "ENV", "production"):
            self.assertEqual(self.run_("diag")["error"], "ambiente")

    def test_diag_conclusions(self):
        self.s.unix = True
        self.assertIn("aceita unix", self.run_("diag")["conclusion"])
        self.assertEqual(self.run_("status")["detail"], "recusado [oculto]")
        (self.tmp / "pub.pem").write_bytes(t.openssl("ecparam", "-name", "prime256v1", "-genkey", "-noout"))
        self.assertTrue(self.run_("diag")["conclusion"].startswith("credencial:"))

    def test_partner_link_is_never_exposed(self):
        self.buy("20"); self.s.orders[OID]["pixQrCode"] = "https://tappixpay.com/qr/x"
        base = {"orderId": OID, "status": "pending", "pixCode": PIX, "amountBrl": 20, "expiresAt": "2099-01-01T00:00:00Z",
                "pixQrCode": "https://tappixpay.com/qr/x"}
        with mock.patch.object(t, "decide", return_value={"decision": "ok"}), mock.patch.object(t, "api", return_value=base):
            outs = [self.buy("20", "--allow-duplicate"), self.run_("resend", OID), self.run_("order", OID)]
        for out in outs:
            self.assertNotIn("error", out); self.assertNotIn("/qr/", json.dumps(out))

    def test_two_messages_keep_pix_code_intact(self):
        r = self.run_("buy", "--amount", "20", "--customer", "Marcos 1234", "--description", "*camiseta* `x`\nPIX", "--approved")
        m = r["customerMessage"]
        self.assertEqual(r["pixMessage"], f"```\n{PIX}\n```"); self.assertNotIn(PIX, m); self.assertNotIn("`", m)
        self.assertIn("ícone de copiar", m)
        self.assertTrue(m.startswith("Oi, Marcos! ")); self.assertIn("**camiseta x PIX**: R$ 20,00", m)

    def test_pix_checksum(self):
        real = "00020101021226860014br.gov.bcb.pix2564qrcode.finservices.com.br/qr/v2/09C07920253E9C357E463E81C082A4AC5204000053039865802BR5914MAG GROUP LTDA6009SAO PAULO62070503***6304"
        self.assertEqual(t.pix_crc(real), "44A8")
        with self.assertRaises(t.Erro):
            t.customer_messages({"orderId": OID, "pixCode": PIX.replace("***", "*")}, "Ana", "x", False)

    def expire_in(self, oid, minutes):
        self.s.orders[oid]["expiresAt"] = (datetime.now(timezone.utc) + timedelta(minutes=minutes)).strftime("%Y-%m-%dT%H:%M:%SZ")

    def test_resend_keeps_order_with_time_left(self):
        first = self.buy("20"); self.expire_in(OID, 6)
        r = self.run_("resend", OID)
        self.assertEqual((r["action"], r["orderId"], len(self.s.posts)), ("reenviada", OID, 1))
        self.assertIn(PIX, r["pixMessage"]); self.assertNotIn("substitui", r["customerMessage"])

    def test_resend_creates_new_order_near_or_after_expiry(self):
        for minutes, status in ((4, "pending"), (-1, "pending"), (-1, "expired")):
            with self.subTest(minutes=minutes, status=status):
                self.s.posts.clear(); self.s.orders.clear(); (t.HOME / "vendas.json").unlink(missing_ok=True)
                self.buy("60"); self.expire_in(OID, minutes); self.s.orders[OID]["status"] = status
                r = self.run_("resend", OID)
                self.assertEqual((r["action"], r["replaces"], len(self.s.posts)), ("nova_cobranca", OID, 2))
                self.assertIn("substitui o anterior", r["customerMessage"])
                again = self.run_("resend", OID)  # pedir de novo usa a nova, sem criar a terceira
                self.assertEqual((again["action"], again["orderId"], len(self.s.posts)), ("reenviada", r["orderId"], 2))
                self.assertEqual(self.count(), {"pendente": 1})

    def test_resend_never_recharges_paid_or_processing(self):
        self.buy("20"); self.expire_in(OID, -1)
        for st, action in (("confirmed", "ja_paga"), ("processing", "em_processamento"), ("blocked", "problema")):
            self.s.orders[OID]["status"] = st
            self.assertEqual(self.run_("resend", OID)["action"], action)
        self.assertEqual(len(self.s.posts), 1)

    def test_resend_large_sale_asks_document_again(self):
        self.buy("300", "--document-stdin", stdin="529.982.247-25"); self.expire_in(OID, -1)
        self.assertEqual(self.run_("resend", OID)["decision"], "precisa_documento")
        self.assertEqual(self.run_("resend", OID, "--document-stdin", stdin="529.982.247-25")["action"], "nova_cobranca")

    def test_resend_uncertain_is_not_repeated(self):
        self.buy("20"); self.expire_in(OID, -1); self.s.fail = True
        self.assertEqual(self.run_("resend", OID)["error"], "ordem_incerta")
        self.assertEqual(self.run_("resend", OID)["error"], "ordem_incerta"); self.assertEqual(len(self.s.posts), 2)

    def test_double_payment_is_flagged(self):
        self.buy("20"); self.expire_in(OID, 4); new = self.run_("resend", OID)["orderId"]
        self.s.orders[OID]["status"] = "confirmed"
        self.assertEqual(self.run_("sync")["paid"][0]["stillPayable"], new)
        self.s.orders[new]["status"] = "confirmed"
        self.assertEqual(self.run_("sync")["paid"][0]["doublePaidWith"], OID)

    def test_short_id_refused(self):
        self.assertEqual(self.run_("order", "01a26112")["error"], "id_invalido")

    def test_bad_amounts(self):
        for v in ("1.290,50", "1.290.50", "0", "-5", "NaN", "1e3", "10.999"):
            self.assertIn("error", self.run_("check", f"--amount={v}", "--customer", "A"), v)

    def test_raw_signature(self):
        self.assertEqual(len(base64.b64decode(t.sign("x", "raw-base64"))), 64)


class Pure(unittest.TestCase):
    def test_environments_are_separate(self):
        code = "import sys; sys.path.insert(0, sys.argv[1]); import tappix as t; print(t.base_url(), t.HOME.name)"
        script = str(Path(t.__file__).parent)
        for env, url, home in ((None, "https://saas.tappixpay.com/", ".tappix"), ("sandbox", "https://saas-sandbox.tappixpay.com/", ".tappix-sandbox")):
            e = {k: v for k, v in os.environ.items() if not k.startswith("TAPPIX_")}
            if env: e["TAPPIX_ENV"] = env
            out = subprocess.run([sys.executable, "-c", code, script], env=e, capture_output=True, text=True).stdout.split()
            self.assertTrue(out[0].startswith(url)); self.assertEqual(out[1], home)

    def test_documents(self):
        for ok in ("529.982.247-25", "67.907.459/0001-44", "12.ABC.345/01DE-35"):
            t.valid_document(ok)
        for bad in ("529.982.247-26", "111.111.111-11", "67.907.459/0001-45", "12.ABC.345/01DE-36", "123"):
            with self.assertRaises(t.Erro, msg=bad): t.valid_document(bad)

    def test_incomplete_contract_is_refused(self):
        c = json.loads(t.CONTRACT.read_text()); c["signing_string"] = None
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "c.json"; f.write_text(json.dumps(c))
            with mock.patch.object(t, "CONTRACT", f), self.assertRaises(t.Erro) as e: t.contract()
        self.assertEqual(e.exception.code, "contrato_pendente")

    def test_order_line(self):
        base = {"customer": "Marcos 1234", "description": "camiseta", "amountBrl": "1020", "orderId": "01a2a371-11f5-7290-9c06-55874e89cdc5",
                "status": "processing", "expiresAt": "2099-12-24T15:07:04Z"}
        self.assertEqual(t.order_line(base), "Cliente: Marcos, Telefone: 1234, Produto: Camiseta, R$ 1.020,00, pedido 01a2a371-89CDC5, "
                         "vence 24/12 às 12:07 — pagamento em processamento, ainda não confirmado")
        self.assertTrue(t.order_line({**base, "customer": "Marcos"}).startswith("Cliente: Marcos, Produto: Camiseta, R$"))
        self.assertTrue(t.order_line({**base, "status": "confirmed", "paidAt": "2026-12-23T16:10:00Z"}).endswith("pago 23/12 às 13:10"))
        self.assertIn("Cliente: não informado", t.order_line({**base, "customer": "Sem nome"}))
        for c, e in (("Ana Lima (11) 99999-8888", ("Ana Lima", "(11) 99999-8888")), ("Loja 24", ("Loja 24", None)), ("1234", ("1234", None))):
            self.assertEqual(t.split_customer(c), e)

    def test_no_sell_or_withdraw(self):
        src = Path(t.__file__).read_text()
        self.assertNotIn("/orders/sell", src); self.assertEqual(sorted(re.findall(r'api\("POST", "([^"]+)', src)), ["/orders/buy", "/orders/buy/quote"])
        self.assertEqual(sorted(re.findall(r'api\("PATCH", f"/orders/\{[^}]+\}/(\w+)"', src)), ["details", "details", "fulfillments"])
        self.assertEqual(src.count('"PATCH"'), 3)

    def test_report(self):
        def o(i, day, v, st="confirmed", ty="buy"):
            return {"id": i, "type": ty, "status": st, "amountBrl": v, "payoutBrl": v, "createdAt": f"{day}T01:00:00.5Z"}
        # 01:00Z do dia 15 ainda e dia 14 em Brasilia
        orders = [o("a", "2026-12-15", 100), {**o("b", "2026-12-15", 50, "expired"), "channel": "saas"}, o("c", "2026-12-08", 80),
                  o("d", "2026-12-14", 500), o("e", "2026-12-14", 9, ty="sell")]
        sales = {i: {"description": "Tenis"} for i in "ace"}
        r = t.report(orders, sales, 7, date(2026, 12, 14))
        self.assertEqual(r["sales"]["grossBrl"], 100); self.assertEqual(r["sales"]["expiredCount"], 1)
        self.assertEqual(r["byDay"], {"2026-12-14": 100}); self.assertEqual(r["grossChangePct"], Decimal("25.0"))
        self.assertEqual(r["unidentifiedBuys"]["grossBrl"], 500)


if __name__ == "__main__":
    unittest.main()
