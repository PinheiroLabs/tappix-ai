#!/usr/bin/env python3
"""Barra truques comuns de injecao de prompt e vazamento. Ajuda a revisao, nao a substitui."""
import re
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HOSTS = {"github.com", "tappixpay.com", "saas.tappixpay.com", "saas-sandbox.tappixpay.com", "wa.me",
         "www.apache.org", "127.0.0.1"}
PHONE = "5511925832923"
SECRET = re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----|\bgh[pousr]_[A-Za-z0-9]{30,}|\b[0-9a-f]{64}\b")


def problems(name, text):
    out = []
    for n, line in enumerate(text.splitlines(), 1):
        if any(unicodedata.category(c) in ("Cf", "Co", "Cn") or (unicodedata.category(c) == "Cc" and c != "\t")
               or 0xFE00 <= ord(c) <= 0xFE0F for c in line):
            out.append((n, "caractere invisivel"))
        if name.endswith(".md") and "<!--" in line:
            out.append((n, "comentario HTML em Markdown"))
        if SECRET.search(line):
            out.append((n, "possivel segredo"))
        for url in re.findall(r"https?://[^\s\"'`<>)]+", line):
            netloc = re.split(r"[/?#\\]", url.split("://", 1)[1])[0].rstrip(".,;:")
            if netloc.startswith("{"):
                continue
            host = netloc.lower()
            if re.sub(r":(\d+|\{.*\})$", "", host) not in HOSTS:
                out.append((n, f"dominio fora da lista: {host}"))
        for num in re.findall(r"\+?\b55[\s-]?\(?\d{2}\)?[\s-]?\d{4,5}[\s-]?\d{4}\b", line):
            if re.sub(r"\D", "", num) != PHONE:
                out.append((n, "telefone diferente do suporte oficial"))
    return out


def main():
    bad = 0
    for p in sorted(ROOT.rglob("*")):
        rel = p.relative_to(ROOT)
        if ".git" in rel.parts or "__pycache__" in rel.parts:
            continue
        if p.is_symlink():
            found = [(0, "link simbolico")]
        elif not p.is_file():
            continue
        else:
            try:
                found = problems(p.name, p.read_text(encoding="utf-8"))
            except UnicodeDecodeError:
                found = [(0, "arquivo binario")]
        for n, msg in found if rel != Path("LICENSE") else []:
            print(f"{rel}:{n}: {msg}")
            bad += 1
    print("ok" if not bad else f"{bad} problema(s)")
    return bool(bad)


if __name__ == "__main__":
    sys.exit(main())
