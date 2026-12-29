#!/usr/bin/env python3
"""Monitor somente leitura da interface 1 do receptor 062a:4101 (BS-8772).

Etapa 4, protótipo da v1 aprovada (ver docs/matriz-viabilidade.md).

O que faz:
  - acha pelo sysfs o hidraw da interface 1 (o número do hidraw muda a cada
    replug) e lê os tamanhos dos reports Input do próprio descriptor;
  - abre o hidraw só com O_RDONLY e lê pacotes, nunca escreve nada no aparelho
    (nem Output Report 0x05, nem SET_REPORT, nem chamada de controle);
  - mostra cada pacote em hexadecimal, resumindo as rajadas do mouse, e no fim
    traz contagem por Report ID e uma ESTIMATIVA de taxa de pacotes no host.

O que não faz:
  - não abre a interface 0 (teclado, carrega as teclas digitadas): recusa;
  - não interpreta os bytes do Report ID 0x05 nem os eixos do 0x03, porque o
    formato é [DESCONHECIDO] ou não foi validado. Só mostra o hexadecimal.

Uso: python3 tools/monitor_if1.py --segundos 30
"""

from __future__ import annotations

import argparse
import os
import select
import sys
import time
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import coletor_bs8772 as c  # noqa: E402  (reaproveita o decodificador de descriptor)

VID, PID, INTERFACE = "062a", "4101", "01"
LIMITE_RAJADA_S = 0.05  # pacotes mais próximos que isso contam como a mesma rajada
SILENCIO_RAJADA_S = 0.5  # sem pacote por esse tempo fecha a rajada


class MonitorErro(Exception):
    pass


# --------------------------------------------------------------------------
# Descoberta pelo sysfs
# --------------------------------------------------------------------------


def _ler(caminho: Path) -> str | None:
    try:
        return caminho.read_text().strip()
    except OSError:
        return None


def achar_hidraw(sysfs: Path = Path("/sys")) -> tuple[str, bytes]:
    """Devolve (caminho em /dev, descriptor) do hidraw da interface 1 de 062a:4101."""
    for no in sorted((sysfs / "class" / "hidraw").glob("hidraw*")):
        hid = no / "device"
        if _ler(hid / ".." / "bInterfaceNumber") != INTERFACE:
            continue
        if _ler(hid / ".." / ".." / "idVendor") != VID:
            continue
        if _ler(hid / ".." / ".." / "idProduct") != PID:
            continue
        try:
            bruto = (hid / "report_descriptor").read_bytes()
        except OSError as erro:
            raise MonitorErro(f"não consegui ler o descriptor de {no.name}: {erro}")
        return f"/dev/{no.name}", bruto
    raise MonitorErro(f"receptor {VID}:{PID}, interface {INTERFACE}, não encontrado em {sysfs}")


def conferir_interface(caminho_dev: str, sysfs: Path = Path("/sys")) -> None:
    """Recusa qualquer hidraw que não seja a interface 1 do receptor."""
    hid = sysfs / "class" / "hidraw" / Path(caminho_dev).name / "device"
    if (
        _ler(hid / ".." / "bInterfaceNumber") != INTERFACE
        or _ler(hid / ".." / ".." / "idVendor") != VID
        or _ler(hid / ".." / ".." / "idProduct") != PID
    ):
        raise MonitorErro(f"{caminho_dev} não é a interface {INTERFACE} de {VID}:{PID}; recusado")


# --------------------------------------------------------------------------
# Decodificação de pacotes
# --------------------------------------------------------------------------


def tamanhos_input(bruto: bytes) -> dict[int, int]:
    """Report ID -> bytes de dados (sem o byte do ID), dos itens Input do descriptor."""
    bits: Counter[int] = Counter()
    for campo in c.decodificar(bruto).campos:
        if campo.tipo == "Input" and campo.report_id is not None:
            bits[campo.report_id] += campo.bits
    return {rid: (n + 7) // 8 for rid, n in bits.items()}


@dataclass
class Evento:
    report_id: int
    hexa: str
    declarado: bool  # o Report ID consta no descriptor
    tamanho_ok: bool | None  # None quando o ID não é declarado
    botoes: int | None = None  # só o byte de botões do ID 0x03; eixos não são interpretados


def classificar(pacote: bytes, tamanhos: dict[int, int]) -> Evento:
    if not pacote:
        raise ValueError("pacote vazio")
    rid = pacote[0]
    declarado = rid in tamanhos
    tamanho_ok = (len(pacote) - 1 == tamanhos[rid]) if declarado else None
    botoes = pacote[1] if rid == 0x03 and len(pacote) > 1 else None
    return Evento(rid, pacote.hex(" "), declarado, tamanho_ok, botoes)


# --------------------------------------------------------------------------
# Estatísticas (estimativas calculadas no host)
# --------------------------------------------------------------------------


@dataclass
class Estatisticas:
    contagem: Counter = field(default_factory=Counter)
    _tempos_mouse: list[float] = field(default_factory=list)

    def somar(self, t: float, rid: int) -> None:
        self.contagem[rid] += 1
        if rid == 0x03:
            self._tempos_mouse.append(t)

    def taxa_mouse_hz(self) -> float | None:
        """ESTIMATIVA: 1 / intervalo médio entre pacotes 0x03 dentro de rajadas."""
        ivs = [b - a for a, b in zip(self._tempos_mouse, self._tempos_mouse[1:]) if b - a < LIMITE_RAJADA_S]
        if len(ivs) < 10:
            return None
        return len(ivs) / sum(ivs)


# --------------------------------------------------------------------------
# Loop de leitura
# --------------------------------------------------------------------------


def _imprimir(texto: str) -> None:
    print(texto, flush=True)  # com redirecionamento para arquivo, sem isso a saída fica no buffer


def monitorar(caminho: str, tamanhos: dict[int, int], segundos: float, saida=_imprimir) -> Estatisticas:
    fd = os.open(caminho, os.O_RDONLY | os.O_NONBLOCK)  # somente leitura
    est = Estatisticas()
    t0 = time.monotonic()
    rajada: list[float] | None = None  # [início, fim, n]
    ultimo_botoes = 0

    def fechar() -> None:
        nonlocal rajada
        if rajada:
            saida(f"{rajada[0]:8.3f}s..{rajada[1]:.3f}s id=0x03 rajada de movimento: {int(rajada[2])} pacotes")
        rajada = None

    saida(f"# lendo {caminho} (somente leitura) por até {segundos:.0f}s; IDs declarados: "
          + ", ".join(f"0x{k:02x}={v}B" for k, v in sorted(tamanhos.items())))
    try:
        while time.monotonic() - t0 < segundos:
            agora = time.monotonic() - t0
            if rajada and agora - rajada[1] > SILENCIO_RAJADA_S:
                fechar()
            if not select.select([fd], [], [], 0.2)[0]:
                continue
            try:
                dados = os.read(fd, 64)
            except BlockingIOError:
                continue
            except OSError as erro:  # por exemplo, receptor desplugado
                fechar()
                saida(f"# leitura interrompida: {erro}")
                break
            if not dados:
                fechar()
                saida("# leitura interrompida: fim de dados")
                break
            t = time.monotonic() - t0
            ev = classificar(dados, tamanhos)
            est.somar(t, ev.report_id)
            if ev.report_id == 0x03 and ev.botoes == ultimo_botoes:
                rajada = [rajada[0] if rajada else t, t, (rajada[2] if rajada else 0) + 1]
                continue
            fechar()
            extra = ""
            if ev.report_id == 0x03:
                extra = f" botoes {ultimo_botoes:#04x}->{ev.botoes:#04x}"
                ultimo_botoes = ev.botoes
            aviso = ""
            if not ev.declarado:
                aviso = " [ID NÃO DECLARADO NO DESCRIPTOR]"
            elif not ev.tamanho_ok:
                aviso = " [TAMANHO DIFERENTE DO DESCRIPTOR]"
            saida(f"{t:8.3f}s id=0x{ev.report_id:02x} len={len(dados)}{extra} {ev.hexa}{aviso}")
        fechar()
    finally:
        os.close(fd)
    return est


def resumo(est: Estatisticas) -> list[str]:
    linhas = ["# resumo por Report ID: " + (", ".join(f"0x{k:02x}={v}" for k, v in sorted(est.contagem.items())) or "nenhum pacote")]
    hz = est.taxa_mouse_hz()
    linhas.append(
        f"# taxa do mouse (ESTIMATIVA no host, pacotes 0x03 em rajadas): {hz:.0f} Hz"
        if hz
        else "# taxa do mouse: dados insuficientes"
    )
    return linhas


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Monitor somente leitura da interface 1 do receptor 062a:4101.")
    p.add_argument("--segundos", type=float, default=30, help="duração da leitura (padrão: 30)")
    p.add_argument("--hidraw", help="caminho do hidraw; só é aceito se for a interface 1 do receptor")
    args = p.parse_args(argv)
    try:
        caminho, bruto = achar_hidraw()
        if args.hidraw:
            conferir_interface(args.hidraw)
            caminho = args.hidraw
        est = monitorar(caminho, tamanhos_input(bruto), args.segundos)
    except (MonitorErro, OSError) as erro:
        print(f"erro: {erro}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130
    print("\n".join(resumo(est)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
