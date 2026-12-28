#!/usr/bin/env python3
"""Coletor somente leitura das Etapas 0 e 1 do kit Redragon BS-8772.

Compara o USB sem e com o receptor para achar o VID:PID real, registra a
topologia e as interfaces, lista os hidraw e salva os HID Report Descriptors
brutos com uma decodificação legível. No fim sai um relatório em Markdown.

Como ele não encosta no aparelho: tudo é lido do sysfs (/sys), onde o kernel
já guardou os descriptors na hora em que o dispositivo foi plugado. O script
nunca abre /dev/hidraw*, /dev/input/* nem /dev/bus/usb/*. Por isso não envia
SET_REPORT, não vê teclas digitadas e não precisa de sudo.

Uso: python3 tools/coletor_bs8772.py
"""

from __future__ import annotations

import argparse
import datetime
import os
import re
import stat
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

# --------------------------------------------------------------------------
# Decodificador de HID Report Descriptor (USB HID 1.11, seção 6.2.2)
# --------------------------------------------------------------------------

# Nomes públicos das HID Usage Tables (USB-IF). Página fora da lista aparece
# só com o número: melhor sem nome do que com nome chutado.
USAGE_PAGES = {
    0x01: "Generic Desktop",
    0x02: "Simulation Controls",
    0x03: "VR Controls",
    0x04: "Sport Controls",
    0x05: "Game Controls",
    0x06: "Generic Device Controls",
    0x07: "Keyboard/Keypad",
    0x08: "LEDs",
    0x09: "Button",
    0x0A: "Ordinal",
    0x0B: "Telephony",
    0x0C: "Consumer",
    0x0D: "Digitizers",
    0x0E: "Haptics",
    0x0F: "Physical Input Device",
    0x10: "Unicode",
    0x12: "Eye and Head Trackers",
    0x14: "Auxiliary Display",
    0x20: "Sensors",
    0x40: "Medical Instrument",
    0x41: "Braille Display",
    0x59: "Lighting and Illumination",
    0x80: "Monitor",
    0x81: "Monitor Enumerated",
    0x82: "VESA Virtual Controls",
    0x84: "Power Device",
    0x85: "Battery System",
    0x8C: "Barcode Scanner",
    0x8D: "Scales",
    0x8E: "Magnetic Stripe Reader",
    0x90: "Camera Control",
    0x91: "Arcade",
    0x92: "Gaming Device",
    0xF1D0: "FIDO Alliance",
}

USAGES = {
    (0x01, 0x01): "Pointer",
    (0x01, 0x02): "Mouse",
    (0x01, 0x06): "Keyboard",
    (0x01, 0x07): "Keypad",
    (0x01, 0x30): "X",
    (0x01, 0x31): "Y",
    (0x01, 0x38): "Wheel",
    (0x01, 0x48): "Resolution Multiplier",
    (0x01, 0x80): "System Control",
    (0x01, 0x81): "System Power Down",
    (0x01, 0x82): "System Sleep",
    (0x01, 0x83): "System Wake Up",
    (0x06, 0x20): "Battery Strength",
    (0x08, 0x01): "Num Lock",
    (0x08, 0x02): "Caps Lock",
    (0x08, 0x03): "Scroll Lock",
    (0x0C, 0x01): "Consumer Control",
    (0x0C, 0x238): "AC Pan",
}

COLECOES = {
    0: "Physical",
    1: "Application",
    2: "Logical",
    3: "Report",
    4: "Named Array",
    5: "Usage Switch",
    6: "Usage Modifier",
}

PRINCIPAIS = {0x8: "Input", 0x9: "Output", 0xB: "Feature"}
NOMES_GLOBAIS = {
    0x0: "Usage Page",
    0x1: "Logical Minimum",
    0x2: "Logical Maximum",
    0x3: "Physical Minimum",
    0x4: "Physical Maximum",
    0x5: "Unit Exponent",
    0x6: "Unit",
    0x7: "Report Size",
    0x8: "Report ID",
    0x9: "Report Count",
    0xA: "Push",
    0xB: "Pop",
}
NOMES_LOCAIS = {
    0x0: "Usage",
    0x1: "Usage Minimum",
    0x2: "Usage Maximum",
    0x3: "Designator Index",
    0x4: "Designator Minimum",
    0x5: "Designator Maximum",
    0x7: "String Index",
    0x8: "String Minimum",
    0x9: "String Maximum",
    0xA: "Delimiter",
}


def pagina_sem_nome(pagina: int) -> bool:
    """Nem padrão conhecida nem na faixa oficial Vendor Defined."""
    return pagina not in USAGE_PAGES and not 0xFF00 <= pagina <= 0xFFFF


def nome_pagina(pagina: int) -> str:
    if 0xFF00 <= pagina <= 0xFFFF:
        nome = "Vendor Defined"
    else:
        nome = USAGE_PAGES.get(pagina, "fora do padrão")
    return f"0x{pagina:02X} {nome}"


def nome_usage(usage: int) -> str:
    """Nome de uma usage de 32 bits (página nos 16 bits altos)."""
    pagina, codigo = usage >> 16, usage & 0xFFFF
    nome = USAGES.get((pagina, codigo))
    base = f"0x{pagina:02X}:0x{codigo:02X}"
    return f"{base} {nome}" if nome else base


@dataclass
class Campo:
    """Um item Input, Output ou Feature."""

    tipo: str
    report_id: int | None
    offset_bits: int  # dentro do report, sem contar o byte do Report ID
    tamanho_bits: int
    quantidade: int
    flags: int
    pagina: int | None
    usages: list[tuple[int, int]]  # intervalos (mínimo, máximo) de 32 bits
    logico_min: int
    logico_max: int

    @property
    def bits(self) -> int:
        return self.tamanho_bits * self.quantidade

    @property
    def constante(self) -> bool:
        return bool(self.flags & 0x01)

    @property
    def paginas(self) -> set[int]:
        if self.constante and not self.usages:
            return set()  # enchimento: não carrega informação
        if self.usages:
            return {p for a, b in self.usages for p in (a >> 16, b >> 16)}
        return set() if self.pagina is None else {self.pagina}

    @property
    def descricao_flags(self) -> str:
        return ", ".join(
            (
                "Const" if self.flags & 0x01 else "Data",
                "Var" if self.flags & 0x02 else "Array",
                "Rel" if self.flags & 0x04 else "Abs",
            )
        )


@dataclass
class Descriptor:
    bruto: bytes
    campos: list[Campo] = field(default_factory=list)
    aplicacoes: list[tuple[int, list[int | None]]] = field(default_factory=list)
    linhas: list[str] = field(default_factory=list)
    avisos: list[str] = field(default_factory=list)

    def reports(self) -> dict[tuple[int | None, str], list[Campo]]:
        saida: dict[tuple[int | None, str], list[Campo]] = {}
        for campo in self.campos:
            saida.setdefault((campo.report_id, campo.tipo), []).append(campo)
        return saida

    def paginas(self) -> set[int]:
        paginas = {usage >> 16 for usage, _ in self.aplicacoes}
        for campo in self.campos:
            paginas |= campo.paginas
        return paginas


def decodificar(bruto: bytes) -> Descriptor:
    """Decodifica o descriptor. Entrada malformada vira aviso, não exceção."""
    d = Descriptor(bruto)
    globais: dict[int, tuple[int, int]] = {}  # tag -> (sem sinal, com sinal)
    pilha: list[dict[int, tuple[int, int]]] = []
    usages: list[tuple[int, int, int]] = []  # (mínimo, máximo, bytes do item)
    minimo: tuple[int, int] | None = None
    offsets: dict[tuple[int | None, str], int] = {}
    colecoes: list[bool] = []  # True quando é Application de nível superior
    pos = 0

    def valor_global(tag: int, padrao: int = 0) -> int:
        return globais.get(tag, (padrao, padrao))[0]

    def completar(usage: int, tamanho: int) -> int:
        # Usage de 4 bytes já traz a página; as menores usam a página global
        # em vigor quando chega o item principal.
        return usage if tamanho == 4 else (valor_global(0x0) << 16) | usage

    while pos < len(bruto):
        inicio = pos
        prefixo = bruto[pos]
        if prefixo == 0xFE:  # item longo
            if pos + 2 >= len(bruto) or pos + 3 + bruto[pos + 1] > len(bruto):
                d.avisos.append(f"Item longo truncado no byte {inicio}.")
                break
            pos += 3 + bruto[pos + 1]
            d.avisos.append(f"Item longo no byte {inicio}, não interpretado.")
            d.linhas.append(f"{bruto[inicio:pos].hex(' ')}  Item longo")
            continue

        tamanho = (0, 1, 2, 4)[prefixo & 0x03]
        tipo, tag = (prefixo >> 2) & 0x03, prefixo >> 4
        pos += 1 + tamanho
        if pos > len(bruto):
            d.avisos.append(f"Item truncado no byte {inicio}.")
            break
        dados = bruto[inicio + 1 : pos]
        valor = int.from_bytes(dados, "little")
        com_sinal = int.from_bytes(dados, "little", signed=True)
        recuo = len(colecoes)
        texto = f"Item reservado (tipo {tipo}, tag 0x{tag:X})"

        if tipo == 0:  # principal
            intervalos = [(completar(a, t), completar(b, t)) for a, b, t in usages]
            if minimo is not None:
                d.avisos.append(f"Usage Minimum sem Maximum antes do byte {inicio}.")
            if tag in PRINCIPAIS:
                nome = PRINCIPAIS[tag]
                report_id = valor_global(0x8) if 0x8 in globais else None
                chave = (report_id, nome)
                log_min = globais.get(0x1, (0, 0))[1]
                log_max = globais.get(0x2, (0, 0))[1 if log_min < 0 else 0]
                campo = Campo(
                    tipo=nome,
                    report_id=report_id,
                    offset_bits=offsets.get(chave, 0),
                    tamanho_bits=valor_global(0x7),
                    quantidade=valor_global(0x9),
                    flags=valor,
                    pagina=valor_global(0x0) if 0x0 in globais else None,
                    usages=intervalos,
                    logico_min=log_min,
                    logico_max=log_max,
                )
                offsets[chave] = campo.offset_bits + campo.bits
                d.campos.append(campo)
                if d.aplicacoes and any(colecoes):
                    ids = d.aplicacoes[-1][1]
                    if report_id not in ids:
                        ids.append(report_id)
                texto = f"{nome} ({campo.descricao_flags})"
            elif tag == 0xA:
                superior = valor == 1 and not any(colecoes)
                if superior:
                    d.aplicacoes.append((intervalos[0][0] if intervalos else 0, []))
                colecoes.append(superior)
                texto = f"Collection ({COLECOES.get(valor, f'0x{valor:02X}')})"
            elif tag == 0xC:
                if colecoes:
                    colecoes.pop()
                else:
                    d.avisos.append(f"End Collection sobrando no byte {inicio}.")
                recuo = len(colecoes)
                texto = "End Collection"
            usages, minimo = [], None
        elif tipo == 1:  # global
            if tag == 0xA:
                pilha.append(dict(globais))
            elif tag == 0xB:
                if pilha:
                    globais = pilha.pop()
                else:
                    d.avisos.append(f"Pop sem Push no byte {inicio}.")
            else:
                globais[tag] = (valor, com_sinal)
            if tag in NOMES_GLOBAIS:
                texto = NOMES_GLOBAIS[tag]
                if tag == 0x0:
                    texto += f" ({nome_pagina(valor)})"
                elif tag in (0x1, 0x3, 0x5):
                    texto += f" ({com_sinal})"
                elif tag in (0x2, 0x4):
                    par = globais.get(tag - 1, (0, 0))[1]
                    texto += f" ({com_sinal if par < 0 else valor})"
                elif tag in (0x6, 0x8):
                    texto += f" (0x{valor:02X})"
                elif tag in (0x7, 0x9):
                    texto += f" ({valor})"
        elif tipo == 2:  # local
            if tag == 0x0:
                usages.append((valor, valor, tamanho))
            elif tag == 0x1:
                minimo = (valor, tamanho)
            elif tag == 0x2:
                if minimo is None:
                    d.avisos.append(f"Usage Maximum sem Minimum no byte {inicio}.")
                else:
                    usages.append((minimo[0], valor, max(minimo[1], tamanho)))
                    minimo = None
            if tag in NOMES_LOCAIS:
                texto = NOMES_LOCAIS[tag]
                if tag <= 0x2:
                    texto += f" ({nome_usage(completar(valor, tamanho))})"
                else:
                    texto += f" ({valor})"

        d.linhas.append(f"{bruto[inicio:pos].hex(' '):<15} {'  ' * recuo}{texto}")

    if colecoes:
        d.avisos.append(f"{len(colecoes)} Collection(s) sem End Collection.")
    return d


# --------------------------------------------------------------------------
# Leitura do sysfs
# --------------------------------------------------------------------------


@dataclass
class HidrawNo:
    nome: str
    permissoes: str


@dataclass
class DispositivoHid:
    nome: str
    interface: int | None
    driver: str | None
    hidraws: list[HidrawNo]
    eventos: list[str]
    bruto: bytes | None


@dataclass
class Endpoint:
    endereco: str
    direcao: str
    tipo: str
    max_pacote: int | None
    intervalo: str


@dataclass
class Interface:
    numero: int
    classe: str
    subclasse: str
    protocolo: str
    driver: str | None
    endpoints: list[Endpoint]
    tamanho_rdesc: int | None  # declarado pelo aparelho no descriptor HID


@dataclass
class DispositivoUsb:
    caminho: str
    vid: str
    pid: str
    classe: str
    atributos: dict[str, str]
    tem_serial: bool
    topologia: list[str]
    interfaces: list[Interface]
    hids: list[DispositivoHid]

    @property
    def vid_pid(self) -> str:
        return f"{self.vid}:{self.pid}"

    @property
    def hub(self) -> bool:
        return self.classe == "09"

    @property
    def tem_hid(self) -> bool:
        return any(i.classe == "03" for i in self.interfaces)


# caminho -> (devnum, vid, pid). O devnum muda a cada replug, então serve para
# perceber um aparelho que saiu e voltou na mesma porta.
Foto = dict[str, tuple[str, str, str]]


def tamanhos_rdesc(descritores: bytes, configuracao: int | None) -> dict[int, int]:
    """Tamanho do Report Descriptor declarado em cada interface HID."""
    tamanhos: dict[int, int] = {}
    pos, config, interface = 0, None, None
    while pos + 2 <= len(descritores):
        tamanho, tipo = descritores[pos], descritores[pos + 1]
        bloco = descritores[pos : pos + tamanho]
        if tamanho < 2 or len(bloco) < tamanho:
            break
        if tipo == 0x02 and tamanho >= 6:
            config, interface = bloco[5], None
        elif tipo == 0x04 and tamanho >= 3:
            interface = bloco[2]
        elif tipo == 0x21 and interface is not None and tamanho >= 9:
            ativa = configuracao is None or config == configuracao
            if ativa and bloco[6] == 0x22:
                tamanhos.setdefault(interface, int.from_bytes(bloco[7:9], "little"))
        pos += tamanho
    return tamanhos


class Sysfs:
    """Acesso somente leitura ao sysfs. /dev só é consultado com stat()."""

    def __init__(self, sys_raiz: Path = Path("/sys"), dev_raiz: Path = Path("/dev")):
        self.usb = sys_raiz / "bus/usb/devices"
        self.hid = sys_raiz / "bus/hid/devices"
        self.dev = dev_raiz

    @staticmethod
    def _bytes(caminho: Path) -> bytes | None:
        try:
            with open(caminho, "rb") as arquivo:
                return arquivo.read()
        except OSError:  # sumiu no meio da leitura ou o atributo não existe
            return None

    def _texto(self, caminho: Path) -> str:
        bruto = self._bytes(caminho)
        return "" if bruto is None else bruto.decode("utf-8", "replace").strip()

    @staticmethod
    def _listar(pasta: Path, padrao: str = "*") -> list[Path]:
        try:
            return sorted(pasta.glob(padrao))
        except OSError:
            return []

    @staticmethod
    def _driver(pasta: Path) -> str | None:
        link = pasta / "driver"
        return link.resolve().name if link.exists() else None

    def fotografar(self) -> Foto:
        foto: Foto = {}
        for pasta in self._listar(self.usb):
            if ":" in pasta.name:
                continue  # interface, não dispositivo
            vid, pid = self._texto(pasta / "idVendor"), self._texto(pasta / "idProduct")
            if vid and pid:
                foto[pasta.name] = (self._texto(pasta / "devnum"), vid, pid)
        return foto

    def assinatura(self) -> tuple:
        """Muda enquanto o kernel ainda está criando nós para o aparelho."""
        hids = [
            (h.name, len(self._listar(h, "hidraw/hidraw*")), len(self._listar(h, "input/input*/event*")))
            for h in self._listar(self.hid)
        ]
        return tuple(sorted(self.fotografar().items())), tuple(hids)

    def dispositivo(self, caminho: str) -> DispositivoUsb:
        pasta = self.usb / caminho
        serial = self._texto(pasta / "serial")

        def atributo(nome: str) -> str:
            valor = self._texto(pasta / nome)
            # Há aparelho que repete o número de série no nome do produto.
            return valor.replace(serial, "[série removida]") if serial else valor

        nomes = (
            "manufacturer", "product", "bcdDevice", "version", "speed",
            "bMaxPower", "busnum", "devnum", "bConfigurationValue",
        )
        atributos = {nome: atributo(nome) for nome in nomes}
        ativa = atributos["bConfigurationValue"]
        tamanhos = tamanhos_rdesc(
            self._bytes(pasta / "descriptors") or b"",
            int(ativa) if ativa.isdigit() else None,
        )
        return DispositivoUsb(
            caminho=caminho,
            vid=self._texto(pasta / "idVendor"),
            pid=self._texto(pasta / "idProduct"),
            classe=self._texto(pasta / "bDeviceClass"),
            atributos=atributos,
            tem_serial=bool(serial),
            topologia=self._topologia(caminho),
            interfaces=[
                self._interface(p, tamanhos) for p in self._listar(pasta, f"{caminho}:*")
            ],
            hids=self._hids(pasta),
        )

    @staticmethod
    def _topologia(caminho: str) -> list[str]:
        """'1-2.3' vira ['usb1', '1-2', '1-2.3']."""
        barramento, _, portas = caminho.partition("-")
        partes = portas.split(".")
        cadeia = [f"{barramento}-{'.'.join(partes[: i + 1])}" for i in range(len(partes))]
        return [f"usb{barramento}", *cadeia]

    def _interface(self, pasta: Path, tamanhos: dict[int, int]) -> Interface:
        numero = int(self._texto(pasta / "bInterfaceNumber") or "0", 16)
        endpoints = []
        for ep in self._listar(pasta, "ep_*"):
            pacote = self._texto(ep / "wMaxPacketSize")
            endpoints.append(
                Endpoint(
                    endereco=self._texto(ep / "bEndpointAddress"),
                    direcao=self._texto(ep / "direction"),
                    tipo=self._texto(ep / "type"),
                    max_pacote=int(pacote, 16) if pacote else None,
                    intervalo=self._texto(ep / "interval"),
                )
            )
        return Interface(
            numero=numero,
            classe=self._texto(pasta / "bInterfaceClass"),
            subclasse=self._texto(pasta / "bInterfaceSubClass"),
            protocolo=self._texto(pasta / "bInterfaceProtocol"),
            driver=self._driver(pasta),
            endpoints=endpoints,
            tamanho_rdesc=tamanhos.get(numero),
        )

    def _hids(self, usb: Path) -> list[DispositivoHid]:
        raiz_usb = usb.resolve()
        achados = []
        for entrada in self._listar(self.hid):
            real = entrada.resolve()
            if raiz_usb not in real.parents:
                continue
            # A pasta logo abaixo do aparelho é a interface, como '1-2:1.0'.
            pasta_if = raiz_usb / real.relative_to(raiz_usb).parts[0]
            numero = self._texto(pasta_if / "bInterfaceNumber")
            achados.append(
                DispositivoHid(
                    nome=entrada.name,
                    interface=int(numero, 16) if numero else None,
                    driver=self._driver(real),
                    hidraws=[self._hidraw(p.name) for p in self._listar(real, "hidraw/hidraw*")],
                    eventos=[p.name for p in self._listar(real, "input/input*/event*")],
                    bruto=self._bytes(real / "report_descriptor"),
                )
            )
        return achados

    def _hidraw(self, nome: str) -> HidrawNo:
        try:
            modo = stat.filemode(os.stat(self.dev / nome).st_mode)
        except OSError:
            modo = "nó ausente"
        return HidrawNo(nome, modo)


# --------------------------------------------------------------------------
# Coleta guiada (sem pedir tecla: o único teclado pode ser o do kit)
# --------------------------------------------------------------------------


class ColetaFalhou(Exception):
    pass


@dataclass
class Resultado:
    receptor: list[DispositivoUsb]
    sumiram: set[str]  # VID:PID do que saiu quando o receptor foi removido
    cabo: list[DispositivoUsb] | None = None  # None quando o teste foi pulado
    segundos_cabo: int = 0


class Coletor:
    INTERVALO = 0.5
    ESPERA_REMOVER = 20
    ESPERA_PLUGAR = 120
    ESTAVEL_POR = 2
    ESTAVEL_LIMITE = 15

    def __init__(self, sysfs: Sysfs, dizer=print, dormir=time.sleep, agora=time.monotonic):
        self.sysfs = sysfs
        self.dizer = dizer
        self.dormir = dormir
        self.agora = agora

    def _esperar(self, condicao, limite: float) -> bool:
        fim = self.agora() + limite
        while not condicao():
            if self.agora() >= fim:
                return False
            self.dormir(self.INTERVALO)
        return True

    def _estabilizar(self) -> Foto:
        fim = self.agora() + self.ESTAVEL_LIMITE
        anterior, desde = self.sysfs.assinatura(), self.agora()
        while self.agora() < fim and self.agora() - desde < self.ESTAVEL_POR:
            self.dormir(self.INTERVALO)
            atual = self.sysfs.assinatura()
            if atual != anterior:
                anterior, desde = atual, self.agora()
        return self.sysfs.fotografar()

    @staticmethod
    def _novos(antes: Foto, depois: Foto) -> list[str]:
        return [c for c, ident in depois.items() if antes.get(c) != ident]

    def _esperar_novos(self, antes: Foto, limite: float) -> list[DispositivoUsb]:
        if not self._esperar(lambda: self._novos(antes, self.sysfs.fotografar()), limite):
            return []
        caminhos = self._novos(antes, self._estabilizar())
        return [self.sysfs.dispositivo(c) for c in caminhos]

    def receptor(self) -> Resultado:
        inicial = self.sysfs.fotografar()
        if not inicial:
            raise ColetaFalhou(
                "Não achei nenhum dispositivo USB em /sys. Rode direto no Ubuntu, "
                "fora de contêiner ou WSL."
            )
        self.dizer(
            "\n[1/3] TIRE o receptor da porta USB. Se ele já está fora, é só esperar "
            f"{self.ESPERA_REMOVER} s."
        )
        self._esperar(
            lambda: set(inicial) - set(self.sysfs.fotografar()), self.ESPERA_REMOVER
        )
        sem = self._estabilizar()
        sumiram = {f"{v}:{p}" for c, (_, v, p) in inicial.items() if c not in sem}
        self.dizer("      Foto do USB sem o receptor: feita.")

        self.dizer(
            f"\n[2/3] Agora PLUGUE o receptor (só ele!). Espero até {self.ESPERA_PLUGAR} s."
        )
        novos = self._esperar_novos(sem, self.ESPERA_PLUGAR)
        if not novos:
            raise ColetaFalhou(
                "Nenhum aparelho USB novo apareceu. Confira se o receptor foi mesmo "
                "tirado e replugado, ou tente outra porta."
            )
        for d in novos:
            self.dizer(f"      Apareceu: {d.vid_pid}{' (hub)' if d.hub else ''}")
        return Resultado(receptor=novos, sumiram=sumiram)

    def cabo(self, resultado: Resultado, segundos: int) -> None:
        self.dizer(
            "\n[3/3] Teste do cabo: ligue o TECLADO ao computador pelo USB-C. Se já estava "
            f"ligado, tire e plugue de novo. Espero {segundos} s (Ctrl+C pula)."
        )
        try:
            resultado.cabo = self._esperar_novos(self.sysfs.fotografar(), segundos)
        except KeyboardInterrupt:
            self.dizer("\n      Teste do cabo pulado.")
            return
        resultado.segundos_cabo = segundos
        achados = ", ".join(d.vid_pid for d in resultado.cabo)
        self.dizer(f"      Apareceu: {achados}" if achados else "      Nada novo no USB.")


# --------------------------------------------------------------------------
# Relatório
# --------------------------------------------------------------------------

DE_INTERESSE = (
    ("Battery System", lambda p: p == 0x85),
    ("Power Device", lambda p: p == 0x84),
    ("LEDs", lambda p: p == 0x08),
    ("Lighting and Illumination", lambda p: p == 0x59),
    ("Vendor Defined (faixa `0xFF00–0xFFFF`)", lambda p: 0xFF00 <= p <= 0xFFFF),
)
BATTERY_STRENGTH = (0x06 << 16) | 0x20


def codigo(texto: str) -> str:
    """Texto vindo do aparelho, seguro dentro de uma célula de tabela."""
    limpo = "".join(c for c in texto if c.isprintable())
    limpo = limpo.replace("`", "'").replace("|", "/").strip()
    return f"`{limpo}`" if limpo else "_vazio_"


def texto_id(report_id: int | None) -> str:
    return "sem ID" if report_id is None else f"0x{report_id:02X}"


def texto_usages(campo: Campo) -> str:
    if not campo.usages:
        return "enchimento" if campo.constante else "nenhuma declarada"
    partes = [
        nome_usage(a) if a == b else f"{nome_usage(a)} a {nome_usage(b)}"
        for a, b in campo.usages[:6]
    ]
    resto = len(campo.usages) - 6
    return ", ".join(partes) + (f" e mais {resto}" if resto > 0 else "")


def tabela(cabecalho: list[str], linhas: list[list[str]]) -> list[str]:
    return [
        "| " + " | ".join(cabecalho) + " |",
        "|" + "---|" * len(cabecalho),
        *("| " + " | ".join(linha) + " |" for linha in linhas),
        "",
    ]


def achados(descriptor: Descriptor) -> list[str]:
    linhas = []
    paginas = descriptor.paginas()
    for nome, pertence in DE_INTERESSE:
        presentes = sorted(p for p in paginas if pertence(p))
        if presentes:
            lista = ", ".join(f"`0x{p:02X}`" for p in presentes)
            linhas.append(f"- `[CONFIRMADO]` Declara {nome} ({lista}).")
        else:
            linhas.append(f"- `[CONFIRMADO]` Não declara {nome}.")
    for pagina in sorted(p for p in paginas if pagina_sem_nome(p)):
        reports = [
            f"`{texto_id(report_id)}` {tipo} ({(sum(x.bits for x in campos) + 7) // 8} bytes)"
            for (report_id, tipo), campos in descriptor.reports().items()
            if any(pagina in x.paginas for x in campos)
        ]
        linhas += [
            f"- `[CONFIRMADO]` **Declara a página `0x{pagina:02X}`, fora da tabela padrão e da "
            f"faixa Vendor Defined.** Reports: {', '.join(reports) or 'nenhum'}.",
            f"- `[HIPÓTESE]` `0x{pagina:02X}` é um canal proprietário. A função é "
            "`[DESCONHECIDO]`.",
        ]
    if any(a <= BATTERY_STRENGTH <= b for c in descriptor.campos for a, b in c.usages):
        linhas.append("- `[CONFIRMADO]` Declara a usage Battery Strength (`0x06:0x20`).")
    ids = list(dict.fromkeys(c.report_id for c in descriptor.campos if c.tipo == "Feature"))
    if ids:
        linhas.append(
            "- `[CONFIRMADO]` Feature Reports declarados: "
            + ", ".join(f"`{texto_id(i)}`" for i in ids)
            + "."
        )
    else:
        linhas.append("- `[CONFIRMADO]` Nenhum Feature Report declarado.")
    return linhas


def secao_descriptor(hid: DispositivoHid, declarado: int | None, arquivo: str | None) -> list[str]:
    onde = "interface desconhecida" if hid.interface is None else f"interface {hid.interface}"
    linhas = [f"#### Report Descriptor da {onde}", ""]
    if not hid.bruto:
        return linhas + ["`[DESCONHECIDO]` O kernel não entregou o descriptor.", ""]
    d = decodificar(hid.bruto)
    linhas += [f"{len(hid.bruto)} bytes, salvos em `{arquivo}`.", ""]
    if declarado is not None and declarado != len(hid.bruto):
        linhas += [
            f"> Atenção: o aparelho declara {declarado} bytes e o kernel tem {len(hid.bruto)}. "
            "O driver pode ter corrigido o descriptor; não trate este como o original.",
            "",
        ]
    linhas += [f"> Aviso do decodificador: {a}" for a in d.avisos] + ([""] if d.avisos else [])
    linhas += achados(d) + [""]

    if d.aplicacoes:
        linhas += tabela(
            ["Coleção Application", "Report IDs"],
            [
                [nome_usage(usage), ", ".join(texto_id(i) for i in ids) or "nenhum"]
                for usage, ids in d.aplicacoes
            ],
        )
    resumo = []
    for (report_id, tipo), campos in d.reports().items():
        bits = sum(c.bits for c in campos)
        paginas = sorted(set().union(*(c.paginas for c in campos)))
        resumo.append(
            [
                texto_id(report_id),
                tipo,
                str(bits),
                str((bits + 7) // 8),
                "<br>".join(nome_pagina(p) for p in paginas) or "só enchimento",
            ]
        )
    linhas += tabela(["Report ID", "Tipo", "Bits", "Bytes sem o ID", "Usage Pages"], resumo)

    linhas += ["<details><summary>Campos, bytes brutos e decodificação</summary>", ""]
    linhas += tabela(
        ["Report ID", "Tipo", "Bit inicial", "Tamanho", "Flags", "Lógico", "Usages"],
        [
            [
                texto_id(c.report_id),
                c.tipo,
                str(c.offset_bits),
                f"{c.quantidade} × {c.tamanho_bits} bits",
                c.descricao_flags,
                f"{c.logico_min} a {c.logico_max}",
                texto_usages(c),
            ]
            for c in d.campos
        ],
    )
    brutos = [hid.bruto[i : i + 16].hex(" ") for i in range(0, len(hid.bruto), 16)]
    linhas += ["```text", *brutos, "```", "", "```text", *d.linhas, "```", "", "</details>", ""]
    return linhas


def secao_dispositivo(d: DispositivoUsb, arquivos: dict[str, str]) -> list[str]:
    a = d.atributos
    linhas = [f"### `{d.vid_pid}`{' (hub)' if d.hub else ''}", ""]
    linhas += tabela(
        ["Campo", "Valor"],
        [
            ["Fabricante (string USB)", codigo(a["manufacturer"])],
            ["Produto (string USB)", codigo(a["product"])],
            ["bcdDevice", codigo(a["bcdDevice"])],
            ["Versão USB", codigo(a["version"])],
            ["Velocidade", codigo(f"{a['speed']} Mbit/s" if a["speed"] else "")],
            ["Consumo máximo declarado", codigo(a["bMaxPower"])],
            ["Número de série", "existe, omitido de propósito" if d.tem_serial else "não informado"],
            ["Topologia", " → ".join(f"`{p}`" for p in d.topologia)],
            ["Barramento (para o `usbmon` da Etapa 2)", codigo(a["busnum"])],
        ],
    )
    if d.interfaces:
        linhas += tabela(
            ["Interface", "Classe/Sub/Protocolo", "Driver", "Endpoints"],
            [
                [
                    str(i.numero),
                    f"`{i.classe}/{i.subclasse}/{i.protocolo}`",
                    codigo(i.driver or "nenhum"),
                    "<br>".join(
                        f"`0x{e.endereco}` {e.direcao} {e.tipo}, {e.max_pacote} bytes, {e.intervalo}"
                        for e in i.endpoints
                    )
                    or "nenhum",
                ]
                for i in d.interfaces
            ],
        )
    if d.hids:
        linhas += tabela(
            ["Interface", "Driver HID", "hidraw", "Permissões", "Eventos"],
            [
                [
                    "?" if h.interface is None else str(h.interface),
                    codigo(h.driver or "nenhum"),
                    "<br>".join(f"`/dev/{n.nome}`" for n in h.hidraws) or "nenhum",
                    "<br>".join(f"`{n.permissoes}`" for n in h.hidraws) or "nenhuma",
                    ", ".join(f"`{e}`" for e in h.eventos) or "nenhum",
                ]
                for h in d.hids
            ],
        )
    declarados = {i.numero: i.tamanho_rdesc for i in d.interfaces}
    for h in d.hids:
        linhas += secao_descriptor(h, declarados.get(h.interface), arquivos.get(h.nome))
    return linhas


def conclusao_receptor(r: Resultado) -> list[str]:
    candidatos = [d for d in r.receptor if not d.hub and d.tem_hid]
    if len(candidatos) == 1:
        unico = candidatos[0]
        linhas = [
            f"`[CONFIRMADO]` `VID:PID` do aparelho plugado: **`{unico.vid_pid}`**. "
            "Foi o único aparelho HID que apareceu na comparação."
        ]
        if r.sumiram and unico.vid_pid not in r.sumiram:
            linhas += [
                "",
                "> Atenção: o aparelho que saiu no passo 1 tem outro `VID:PID`. "
                "Confira se foi mesmo o receptor que voltou.",
            ]
    elif candidatos:
        lista = ", ".join(f"`{d.vid_pid}`" for d in candidatos)
        linhas = [
            f"`[HIPÓTESE]` Mais de um aparelho HID apareceu: {lista}. "
            "Repita a coleta plugando só o receptor."
        ]
    else:
        linhas = [
            "`[DESCONHECIDO]` Nada do que apareceu tem interface HID, então não dá "
            "para dizer que é o receptor."
        ]
    return linhas + [""]


def conclusao_cabo(r: Resultado) -> list[str]:
    if r.cabo is None:
        return ["`[DESCONHECIDO]` Teste pulado.", ""]
    aparelhos = [d for d in r.cabo if not d.hub]
    if aparelhos:
        lista = ", ".join(f"`{d.vid_pid}`" for d in aparelhos)
        return [
            f"`[CONFIRMADO]` Apareceu no USB durante o teste: {lista}. Se só o cabo do "
            "teclado foi plugado, ele leva dados.",
            "",
        ]
    return [
        f"`[CONFIRMADO]` Nenhum aparelho novo em {r.segundos_cabo} s.",
        "",
        "`[HIPÓTESE]` O cabo ou o teclado só usa energia. Isso ainda não é prova: um cabo "
        "sem linhas de dados, uma chave no teclado ou uma falha de enumeração dão o mesmo "
        "resultado. O `sudo dmesg -w` durante o plug desempata.",
        "",
    ]


def montar_relatorio(r: Resultado, arquivos: dict[str, str], data: str, kernel: str) -> str:
    linhas = [
        "# Coleta das Etapas 0 e 1: Redragon BS-8772",
        "",
        f"Data: {data}. Kernel: `{kernel}`. Ferramenta: `tools/coletor_bs8772.py`.",
        "",
        "Leitura feita só pelo sysfs. Sem números de série, sem teclas digitadas e sem os "
        "outros aparelhos do computador.",
        "",
        "## Etapa 0: receptor USB",
        "",
        *conclusao_receptor(r),
        "## Etapa 0: cabo USB-C do teclado",
        "",
        *conclusao_cabo(r),
        "## Etapa 1: detalhes e Report Descriptors",
        "",
        "Os `[CONFIRMADO]` abaixo dizem o que o descriptor declara, não o que o firmware "
        "de fato envia. Isso é assunto da Etapa 2.",
        "",
    ]
    for d in [*r.receptor, *(r.cabo or [])]:
        linhas += secao_dispositivo(d, arquivos)
    return "\n".join(linhas).rstrip() + "\n"


def salvar(r: Resultado, pasta: Path, data: str, kernel: str) -> Path:
    (pasta / "rdesc").mkdir(parents=True)
    arquivos: dict[str, str] = {}
    for origem, dispositivos in (("receptor", r.receptor), ("cabo", r.cabo or [])):
        for d in dispositivos:
            for h in d.hids:
                if not h.bruto:
                    continue
                interface = "x" if h.interface is None else h.interface
                # O sufixo é o contador do kernel: evita nomes repetidos.
                sufixo = re.sub(r"\W", "", h.nome.rpartition(".")[2])
                nome = f"rdesc/{origem}-{d.vid}-{d.pid}-if{interface}-{sufixo}.bin"
                (pasta / nome).write_bytes(h.bruto)
                arquivos[h.nome] = nome
    relatorio = pasta / "relatorio.md"
    relatorio.write_text(montar_relatorio(r, arquivos, data, kernel), encoding="utf-8")
    return relatorio


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Coletor somente leitura das Etapas 0 e 1 do Redragon BS-8772."
    )
    parser.add_argument(
        "--saida", type=Path, default=Path("saida"), help="pasta de saída (padrão: saida/)"
    )
    parser.add_argument(
        "--sem-cabo", action="store_true", help="pula o teste do cabo USB-C do teclado"
    )
    parser.add_argument(
        "--espera-cabo", type=int, default=60, metavar="S",
        help="segundos de espera no teste do cabo (padrão: 60)",
    )
    args = parser.parse_args(argv)

    print("Coletor BS-8772: só olha, não encosta. Não precisa de sudo nem de apertar teclas.")
    coletor = Coletor(Sysfs())
    agora = datetime.datetime.now()
    try:
        resultado = coletor.receptor()
        if not args.sem_cabo:
            coletor.cabo(resultado, args.espera_cabo)
        relatorio = salvar(
            resultado,
            args.saida / agora.strftime("%Y%m%d-%H%M%S"),
            agora.strftime("%Y-%m-%d"),
            os.uname().release,
        )
    except ColetaFalhou as erro:
        print(f"\nNão rolou: {erro}", file=sys.stderr)
        return 1
    except OSError as erro:
        print(f"\nNão consegui salvar a coleta: {erro}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\nColeta cancelada. Nada foi salvo.", file=sys.stderr)
        return 130
    print(f"\nPronto! Cole de volta o conteúdo de:\n  {relatorio}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
