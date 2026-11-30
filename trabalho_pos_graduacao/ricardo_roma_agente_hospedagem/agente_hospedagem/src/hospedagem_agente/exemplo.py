"""Dados de exemplo da Casa Maré Alta. `popular()` é idempotente: apaga e recria o banco."""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

from . import config, db

DATA_REFERENCIA = date(2026, 11, 10)

HOSPEDES = [
    # nome, telefone, email, país, observações
    ("Marina Costa", "+55 11 98811-0001", "marina.costa@exemplo.com", "Brasil", "Viaja com o marido e uma filha pequena."),
    ("João Pereira", "+55 21 98811-0002", "joao.pereira@exemplo.com", "Brasil", "Hóspede recorrente."),
    ("Ana Beatriz Souza", "+55 31 98811-0003", "ana.souza@exemplo.com", "Brasil", ""),
    ("Carlos Mendes", "+55 11 98811-0004", "carlos.mendes@exemplo.com", "Brasil", "Trabalha remoto; pergunta sempre do wi-fi."),
    ("Fernanda Rocha", "+55 41 98811-0005", "fernanda.rocha@exemplo.com", "Brasil", ""),
    ("Lucas Almeida", "+55 19 98811-0006", "lucas.almeida@exemplo.com", "Brasil", "Surfista."),
    ("Patrícia Nunes", "+55 11 98811-0007", "patricia.nunes@exemplo.com", "Brasil", ""),
    ("Rafael Barbosa", "+55 61 98811-0008", "rafael.barbosa@exemplo.com", "Brasil", ""),
    ("Sofia Martínez", "+54 11 5555-0009", "sofia.martinez@exemplo.com", "Argentina", "Fala espanhol."),
    ("Thomas Becker", "+49 30 5555-0010", "thomas.becker@exemplo.com", "Alemanha", "Fala inglês."),
    ("Juliana Farias", "+55 11 98811-0011", "juliana.farias@exemplo.com", "Brasil", ""),
    ("Bruno Teixeira", "+55 12 98811-0012", "bruno.teixeira@exemplo.com", "Brasil", ""),
    ("Camila Duarte", "+55 13 98811-0013", "camila.duarte@exemplo.com", "Brasil", "Viaja com um cão pequeno."),
    ("Eduardo Lopes", "+55 11 98811-0014", "eduardo.lopes@exemplo.com", "Brasil", ""),
    ("Helena Ribeiro", "+55 27 98811-0015", "helena.ribeiro@exemplo.com", "Brasil", ""),
]

# (hóspede, check-in, noites, pessoas, canal, observações)
RESERVAS = [
    ("Ana Beatriz Souza", "2026-08-01", 3, 2, "airbnb", ""),
    ("Carlos Mendes", "2026-08-06", 4, 1, "direto", "Pediu mesa de trabalho."),
    ("Fernanda Rocha", "2026-08-12", 2, 4, "booking", ""),
    ("Lucas Almeida", "2026-08-15", 7, 3, "airbnb", ""),
    ("Patrícia Nunes", "2026-08-24", 3, 5, "airbnb", ""),
    ("Rafael Barbosa", "2026-08-28", 3, 2, "booking", ""),
    ("Sofia Martínez", "2026-09-04", 3, 4, "airbnb", ""),
    ("Juliana Farias", "2026-09-10", 2, 2, "direto", ""),
    ("João Pereira", "2026-09-14", 5, 2, "direto", "Pediu check-in antecipado."),
    ("Bruno Teixeira", "2026-09-21", 3, 6, "airbnb", ""),
    ("Camila Duarte", "2026-09-25", 2, 2, "booking", "Trouxe um cão pequeno."),
    ("Eduardo Lopes", "2026-10-02", 3, 3, "airbnb", ""),
    ("Helena Ribeiro", "2026-10-09", 4, 4, "airbnb", ""),
    ("Thomas Becker", "2026-10-15", 2, 2, "booking", ""),
    ("Carlos Mendes", "2026-10-19", 7, 1, "direto", ""),
    ("Ana Beatriz Souza", "2026-10-28", 3, 2, "airbnb", ""),
    ("Fernanda Rocha", "2026-11-01", 2, 4, "booking", ""),
    ("Lucas Almeida", "2026-11-05", 3, 2, "airbnb", ""),
    ("Patrícia Nunes", "2026-11-10", 2, 3, "airbnb", ""),
    ("Marina Costa", "2026-11-14", 3, 3, "airbnb", "Chega com criança pequena; pediu berço."),
    ("João Pereira", "2026-11-19", 4, 2, "direto", "Pediu check-in antecipado."),
    ("Rafael Barbosa", "2026-11-27", 3, 2, "booking", ""),
    ("Sofia Martínez", "2026-12-04", 3, 4, "airbnb", ""),
    ("Juliana Farias", "2026-12-11", 2, 2, "direto", "CANCELADA"),
    ("Bruno Teixeira", "2026-12-19", 7, 6, "airbnb", "Natal em família."),
    ("Helena Ribeiro", "2026-12-27", 7, 5, "airbnb", "Réveillon."),
    ("Thomas Becker", "2027-01-05", 5, 2, "booking", ""),
    ("Eduardo Lopes", "2027-01-12", 3, 3, "airbnb", ""),
    ("Camila Duarte", "2027-01-16", 7, 2, "direto", "Vem com o cão pequeno."),
    ("Carlos Mendes", "2027-01-25", 4, 1, "direto", ""),
]

BLOQUEIOS = [("2026-11-24", "2026-11-27", "manutenção do ar-condicionado")]


def _valor(noites: int) -> float:
    i = config.IMOVEL
    bruto = noites * i["diaria_base"]
    if noites >= i["noites_para_desconto"]:
        bruto *= 1 - i["desconto_semanal"]
    return round(bruto, 2)


def popular(caminho: Path | None = None) -> None:
    destino = caminho or config.caminho("CAMINHO_DB")
    for sufixo in ("", "-wal", "-shm"):
        Path(str(destino) + sufixo).unlink(missing_ok=True)
    db.criar_esquema()
    ids = {h[0]: db.criar_hospede(*h) for h in HOSPEDES}
    for nome, checkin_txt, noites, pessoas, canal, obs in RESERVAS:
        checkin = date.fromisoformat(checkin_txt)
        checkout = checkin + timedelta(days=noites)
        if obs == "CANCELADA":
            status, obs = "cancelada", "Cancelada pelo hóspede."
        elif checkout <= DATA_REFERENCIA:
            status = "concluida"
        else:
            status = "confirmada"
        db.criar_reserva(ids[nome], checkin, checkout, pessoas, _valor(noites), canal, obs, status=status)
    for inicio, fim, motivo in BLOQUEIOS:
        db.criar_bloqueio(date.fromisoformat(inicio), date.fromisoformat(fim), motivo)
