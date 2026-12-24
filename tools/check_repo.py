#!/usr/bin/env python3
"""Barra truques comuns de injecao de prompt, vazamento e dependencia externa. Ajuda a revisao, nao a substitui."""
import ast
import re
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HOSTS = {"github.com", "tappixpay.com", "saas.tappixpay.com", "saas-sandbox.tappixpay.com", "wa.me", "t.me",
         "www.apache.org", "muse.ai", "127.0.0.1"}
PHONE = "5511925832923"
TELEGRAM = "tappixpay_suporte"
SECRET = re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----|\bgh[pousr]_[A-Za-z0-9]{30,}|\b[0-9a-f]{64}\b")

# Lista fechada: modulo novo, mesmo da biblioteca padrao, exige revisao.
SKILL_MODULES = {"argparse", "base64", "contextlib", "csv", "datetime", "decimal", "fcntl", "hashlib", "json", "os", "pathlib", "re",
                 "subprocess", "sys", "time", "urllib", "uuid"}
DEV_MODULES = SKILL_MODULES | {"ast", "http", "io", "stat", "tappix", "tempfile", "threading",
                               "unicodedata", "unittest"}
SKILL_FILES = {"scripts/tappix.py", "scripts/contract.json"}
MANIFESTS = re.compile(r"(requirements.*\.(txt|in)|constraints.*\.txt|pyproject\.toml|setup\.(py|cfg)|Pipfile.*"
                       r"|poetry\.lock|uv\.lock|package(-lock)?\.json|yarn\.lock|pnpm-lock\.yaml|\.gitmodules)")
INSTALL = re.compile(r"\b(pip3?|pipx|uv|npm|pnpm|yarn|apt|apt-get|brew)\s+(install|add|i)\b|\bnpx\b|\buvx\b"
                     r"|\b(curl|wget)\b", re.I)


def supply_chain(rel, text):
    """Dependencias e codigo baixado de fora."""
    path, out = rel.as_posix(), []
    if MANIFESTS.fullmatch(rel.name):
        out.append((0, "arquivo de dependencias externas"))
    if path.startswith("skills/"):
        if "/scripts/" in path and path.split("/", 2)[2] not in SKILL_FILES:
            out.append((0, "arquivo novo em scripts/ (pode sobrepor modulo do Python)"))
        elif "/scripts/" not in path and rel.suffix not in (".md", ".yaml"):
            out.append((0, "tipo de arquivo nao permitido na skill"))
    if path.startswith(("skills/", ".github/")):
        out += [(n, "instala ou baixa algo de fora") for n, l in enumerate(text.splitlines(), 1) if INSTALL.search(l)]
    if path.startswith(".github/workflows/"):
        for n, l in enumerate(text.splitlines(), 1):
            m = re.search(r"\buses:\s*(\S+)", l)
            if m and not re.search(r"@([0-9a-f]{40}|[0-9a-f]{64})$", m[1]):
                out.append((n, "action sem hash fixo"))
            if "-latest" in l:
                out.append((n, "runner sem versao fixa"))
    if rel.suffix == ".py":
        ok = SKILL_MODULES if path.startswith("skills/") else DEV_MODULES
        for node in ast.walk(ast.parse(text)):
            names = [a.name for a in node.names] if isinstance(node, ast.Import) else \
                [node.module or "."] if isinstance(node, ast.ImportFrom) else []
            out += [(node.lineno, f"import fora da lista: {x}") for x in names if x.split(".")[0] not in ok]
            if isinstance(node, ast.Name) and node.id in ("__import__", "eval", "exec"):
                out.append((node.lineno, f"uso de {node.id}"))
    return out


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
        for tg in re.findall(r"t\.me/([\w+]*)|(?<![\w.])@(tappix\w*)", line, re.I):
            if (tg[0] or tg[1]) != TELEGRAM:
                out.append((n, "Telegram diferente do suporte oficial"))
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
                text = p.read_text(encoding="utf-8")
                found = problems(p.name, text) + supply_chain(rel, text)
            except UnicodeDecodeError:
                found = [(0, "arquivo binario")]
        for n, msg in found if rel != Path("LICENSE") else []:
            print(f"{rel}:{n}: {msg}")
            bad += 1
    print("ok" if not bad else f"{bad} problema(s)")
    return bool(bad)


if __name__ == "__main__":
    sys.exit(main())
