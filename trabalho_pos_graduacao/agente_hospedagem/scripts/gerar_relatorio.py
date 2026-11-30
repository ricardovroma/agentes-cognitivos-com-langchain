"""Gera o PDF do relatório técnico a partir de relatorio/relatorio.md.

Uso: uv run python scripts/gerar_relatorio.py
"""

from __future__ import annotations

from pathlib import Path

import markdown
from weasyprint import HTML

RAIZ = Path(__file__).resolve().parents[1]
REL = RAIZ / "relatorio"
PDF = REL / "ricardo_roma_ai-agents_langchain-agents.pdf"

CSS = """
@page { size: A4; margin: 2cm 1.8cm; @bottom-center { content: counter(page); font-size: 9pt; color: #666; } }
body { font-family: "DejaVu Sans", "Noto Sans", Arial, sans-serif; font-size: 10pt; line-height: 1.45; color: #1a1a1a; }
h1 { font-size: 21pt; margin: 0 0 6pt; color: #0b4f6c; }
h2 { font-size: 15pt; margin-top: 22pt; padding-bottom: 3pt; border-bottom: 1.5pt solid #0b4f6c; color: #0b4f6c; page-break-after: avoid; }
h3 { font-size: 12pt; margin-top: 15pt; color: #133c55; page-break-after: avoid; }
p, li { text-align: left; }
table { border-collapse: collapse; width: 100%; margin: 8pt 0 12pt; font-size: 8.4pt; table-layout: auto; }
th, td { border: 0.6pt solid #b8c4cc; padding: 3.5pt 5pt; vertical-align: top; overflow-wrap: break-word; }
th { background: #e8f1f5; text-align: left; }
tr { page-break-inside: avoid; }
code { font-family: "DejaVu Sans Mono", monospace; font-size: 8.4pt; background: #f1f3f4; padding: 0 2pt; border-radius: 2pt; overflow-wrap: break-word; }
pre { background: #f6f8f9; border: 0.6pt solid #d5dde2; padding: 7pt; font-size: 7pt; line-height: 1.3; white-space: pre-wrap; overflow-wrap: anywhere; page-break-inside: avoid; }
pre code { background: none; padding: 0; font-size: 7pt; }
blockquote { margin: 8pt 0; padding: 4pt 10pt; border-left: 3pt solid #0b4f6c; background: #f4f8fa; }
img { max-width: 100%; border: 0.6pt solid #c9d3da; margin-top: 8pt; }
em { color: #333; }
a { color: #0b4f6c; overflow-wrap: anywhere; }
hr { border: none; border-top: 0.6pt solid #c9d3da; margin: 12pt 0; }
"""


def _capturas_langsmith() -> str:
    arquivos = sorted((REL / "capturas").glob("langsmith_*.png"))
    if not arquivos:
        return ("*As telas do painel do LangSmith não constam desta versão; os dados acima foram lidos "
                "diretamente da API do LangSmith (`relatorio/evidencias/langsmith.md`).*")
    return "\n\n".join(f"![{a.stem}](capturas/{a.name})\n\n*Painel do LangSmith — {a.stem.replace('langsmith_', '').replace('_', ' ')}.*"
                       for a in arquivos)


def main() -> None:
    texto = (REL / "relatorio.md").read_text(encoding="utf-8").replace("LANGSMITH_CAPTURAS", _capturas_langsmith())
    corpo = markdown.markdown(texto, extensions=["tables", "fenced_code", "sane_lists"])
    html = f"<!doctype html><html lang='pt-BR'><head><meta charset='utf-8'><style>{CSS}</style></head><body>{corpo}</body></html>"
    HTML(string=html, base_url=str(REL)).write_pdf(str(PDF))
    print(f"PDF gerado: {PDF} ({PDF.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
