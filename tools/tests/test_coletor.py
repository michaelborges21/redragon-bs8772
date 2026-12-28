"""Testes do coletor. Os bytes, VID:PID e nomes escritos aqui são SINTÉTICOS e
não dizem nada sobre o BS-8772. A exceção é TestCapturaReal, que lê fixtures/."""

import builtins
import contextlib
import random
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import coletor_bs8772 as c  # noqa: E402

# Teclado de exemplo com LEDs, no estilo do apêndice B.1 da especificação HID.
RDESC_TECLADO_SINTETICO = bytes.fromhex(
    "05010906a101050719e029e71500250175019508810295017508810195057501"
    "0508190129059102950175039101950675081500256505071900296581 00c0"
)
# Inventado para o teste: Report ID 0x7E, página vendor e Battery Strength.
RDESC_VENDOR_SINTETICO = bytes.fromhex(
    "0601ff0901a101857e0902150026ff00750895078102"  # Input 7 bytes, vendor
    "0903950fb102"  # Feature 15 bytes, vendor
    "05060920150025647508950181 02c0"  # Input 1 byte, 0x06:0x20
)
SERIAL_SINTETICO = "SERIE-SINTETICA-123"


class SysfsSintetico:
    """Monta um /sys de mentira com a mesma forma do real."""

    def __init__(self, raiz: Path):
        self.sys, self.dev = raiz / "sys", raiz / "dev"
        self.controlador = self.sys / "devices/pci/usb1"
        for pasta in (self.sys / "bus/usb/devices", self.sys / "bus/hid/devices", self.dev):
            pasta.mkdir(parents=True)
        self.devnum = 0
        self.links: dict[str, list[Path]] = {}
        self._dispositivo("usb1", self.controlador, "aaaa", "0001", "09")

    @staticmethod
    def _gravar(pasta: Path, **valores):
        pasta.mkdir(parents=True, exist_ok=True)
        for nome, valor in valores.items():
            dados = valor if isinstance(valor, bytes) else f"{valor}\n".encode()
            (pasta / nome).write_bytes(dados)

    def _link(self, dono: str, link: Path, alvo: Path):
        link.symlink_to(alvo)
        self.links.setdefault(dono, []).append(link)

    def _dispositivo(self, nome, pasta, vid, pid, classe, **extras):
        self.devnum += 1
        self._gravar(
            pasta, idVendor=vid, idProduct=pid, bDeviceClass=classe,
            devnum=self.devnum, busnum=1, bConfigurationValue=1, **extras,
        )
        self._link(nome, self.sys / "bus/usb/devices" / nome, pasta)

    def plugar(self, nome="1-2", vid="dead", pid="beef", rdescs=(), declarado=None):
        pasta = self.controlador / f"{nome}-v{self.devnum}"
        cfg = bytes([9, 2, 0, 0, len(rdescs), 1, 0, 0xA0, 50])
        for i, rdesc in enumerate(rdescs):
            tamanho = (declarado or len(rdesc)).to_bytes(2, "little")
            cfg += bytes([9, 4, i, 0, 1, 3, 1, 1, 0])
            cfg += bytes([9, 0x21, 0x11, 1, 0, 1, 0x22]) + tamanho
            cfg += bytes([7, 5, 0x81 + i, 3, 8, 0, 1])
        self._dispositivo(
            nome, pasta, vid, pid, "00", serial=SERIAL_SINTETICO, manufacturer="Sintético",
            product=f"Aparelho | {SERIAL_SINTETICO}", speed=12, descriptors=bytes([18, 1]) + bytes(16) + cfg,
        )
        for i, rdesc in enumerate(rdescs):
            interface = pasta / f"{nome}:1.{i}"
            self._gravar(
                interface, bInterfaceNumber=f"{i:02x}", bInterfaceClass="03",
                bInterfaceSubClass="01", bInterfaceProtocol="01",
            )
            self._gravar(
                interface / f"ep_8{i + 1}", bEndpointAddress=f"8{i + 1}", direction="in",
                type="Interrupt", wMaxPacketSize="0008", interval="1ms",
            )
            hid = interface / f"0003:{vid}:{pid}.{self.devnum:03X}{i}"
            self._gravar(hid, report_descriptor=rdesc)
            numero = self.devnum * 10 + i
            (hid / f"hidraw/hidraw{numero}").mkdir(parents=True)
            (hid / f"input/input{numero}/event{numero}").mkdir(parents=True)
            (self.dev / f"hidraw{numero}").touch(mode=0o600)
            self._link(nome, self.sys / "bus/hid/devices" / hid.name, hid)

    def desplugar(self, nome="1-2"):
        for link in self.links.pop(nome):
            link.unlink()


class Relogio:
    """Relógio falso: dormir() avança o tempo e dispara as ações agendadas."""

    def __init__(self, *acoes):
        self.t, self.acoes = 0.0, sorted(acoes, key=lambda a: a[0])

    def agora(self):
        return self.t

    def dormir(self, segundos):
        self.t += segundos
        while self.acoes and self.acoes[0][0] <= self.t:
            self.acoes.pop(0)[1]()


class TestDecodificador(unittest.TestCase):
    def test_teclado_sintetico(self):
        d = c.decodificar(RDESC_TECLADO_SINTETICO)
        self.assertEqual(d.avisos, [])
        self.assertEqual(d.aplicacoes, [(0x00010006, [None])])
        bits = {chave: sum(x.bits for x in campos) for chave, campos in d.reports().items()}
        self.assertEqual(bits, {(None, "Input"): 64, (None, "Output"): 8})
        self.assertEqual(d.paginas(), {0x01, 0x07, 0x08})
        self.assertEqual(d.campos[-1].offset_bits, 16)

    def test_vendor_sintetico(self):
        d = c.decodificar(RDESC_VENDOR_SINTETICO)
        bits = {chave: sum(x.bits for x in campos) for chave, campos in d.reports().items()}
        self.assertEqual(bits, {(0x7E, "Input"): 64, (0x7E, "Feature"): 120})
        self.assertEqual(d.campos[0].logico_max, 255)
        texto = "\n".join(c.achados(d))
        self.assertIn("Declara Vendor Defined (faixa `0xFF00–0xFFFF`) (`0xFF01`)", texto)
        self.assertIn("Battery Strength", texto)
        self.assertIn("Feature Reports declarados: `0x7E`", texto)
        self.assertIn("Não declara Battery System", texto)

    def test_push_pop_e_usage_estendida(self):
        d = c.decodificar(bytes.fromhex("050175089501a4050c7510b40b01000cff8102"))
        self.assertEqual((d.campos[0].tamanho_bits, d.campos[0].pagina), (8, 0x01))
        self.assertEqual(d.campos[0].usages, [(0xFF0C0001, 0xFF0C0001)])

    def test_logico_negativo(self):
        campo = c.decodificar(bytes.fromhex("1581257f750895018106")).campos[0]
        self.assertEqual((campo.logico_min, campo.logico_max), (-127, 127))
        self.assertIn("Rel", campo.descricao_flags)

    def test_lixo_nao_derruba(self):
        sorteio = random.Random(8772)
        for _ in range(2000):
            bruto = sorteio.randbytes(sorteio.randrange(80))
            hid = c.DispositivoHid("sintetico", 0, None, [], [], bruto)
            c.secao_descriptor(hid, None, "sintetico.bin")

    def test_truncado_avisa(self):
        self.assertTrue(c.decodificar(bytes.fromhex("0501 26ff")).avisos)


class TestCapturaReal(unittest.TestCase):
    """Descriptors reais do receptor, colados pelo Michael em 2026-12-28."""

    def ler(self, interface):
        pasta = Path(__file__).resolve().parents[2] / "fixtures/rdesc"
        return c.decodificar((pasta / f"receptor-062a-4101-if{interface}.bin").read_bytes())

    def test_canal_fora_do_padrao_ganha_destaque(self):
        d = self.ler(1)
        self.assertEqual(d.avisos, [])
        texto = "\n".join(c.achados(d))
        self.assertIn("**Declara a página `0xF1F2`", texto)
        self.assertIn("`0x05` Output (6 bytes), `0x05` Input (5 bytes)", texto)

    def test_teclado_nao_gera_alarme_falso(self):
        self.assertNotIn("fora da tabela", "\n".join(c.achados(self.ler(0))))


class TestColeta(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.raiz = Path(temp.name)
        self.falso = SysfsSintetico(self.raiz)
        # Outro aparelho do computador, que não pode vazar para o relatório.
        self.falso.plugar("1-9", "cafe", "0009")

    def rodar(self, *acoes, cabo=False):
        relogio = Relogio(*acoes)
        coletor = c.Coletor(
            c.Sysfs(self.falso.sys, self.falso.dev), lambda _: None, relogio.dormir, relogio.agora
        )
        resultado = coletor.receptor()
        if cabo:
            coletor.cabo(resultado, 60)
        return resultado

    def relatorio(self, resultado):
        caminho = c.salvar(resultado, self.raiz / "saida", "2000-01-01", "kernel-sintetico")
        return caminho.read_text(encoding="utf-8")

    def plugar(self, **opcoes):
        self.falso.plugar(rdescs=(RDESC_TECLADO_SINTETICO, RDESC_VENDOR_SINTETICO), **opcoes)

    def test_tirar_e_replugar(self):
        self.plugar()
        resultado = self.rodar((3, self.falso.desplugar), (30, self.plugar))
        self.assertEqual([d.vid_pid for d in resultado.receptor], ["dead:beef"])
        self.assertEqual(resultado.sumiram, {"dead:beef"})
        texto = self.relatorio(resultado)
        self.assertIn("`[CONFIRMADO]` `VID:PID` do aparelho plugado: **`dead:beef`**", texto)
        self.assertIn("`-rw-------`", texto)
        self.assertNotIn("Atenção", texto)
        salvos = {p.read_bytes() for p in (self.raiz / "saida/rdesc").iterdir()}
        self.assertEqual(salvos, {RDESC_TECLADO_SINTETICO, RDESC_VENDOR_SINTETICO})

    def test_receptor_ja_estava_fora(self):
        resultado = self.rodar((40, self.plugar))
        self.assertEqual([d.vid_pid for d in resultado.receptor], ["dead:beef"])

    def test_replug_atrasado_na_mesma_porta(self):
        # Só tirou depois do prazo do passo 1: o devnum novo denuncia o replug.
        self.plugar()
        resultado = self.rodar((50, self.falso.desplugar), (50, self.plugar))
        self.assertEqual([d.vid_pid for d in resultado.receptor], ["dead:beef"])

    def test_nada_plugado(self):
        with self.assertRaises(c.ColetaFalhou):
            self.rodar()

    def test_dois_aparelhos_viram_hipotese(self):
        def plugar_dois():
            self.plugar()
            self.plugar(nome="1-3", pid="bee0")

        texto = self.relatorio(self.rodar((30, plugar_dois)))
        self.assertIn("`[HIPÓTESE]` Mais de um aparelho HID", texto)

    def test_privacidade(self):
        texto = self.relatorio(self.rodar((30, self.plugar)))
        self.assertNotIn(SERIAL_SINTETICO, texto)
        self.assertIn("existe, omitido de propósito", texto)
        self.assertNotIn("cafe", texto)

    def test_tamanho_diferente_do_declarado(self):
        texto = self.relatorio(self.rodar((30, lambda: self.plugar(declarado=999))))
        self.assertIn("o aparelho declara 999 bytes", texto)

    def test_cabo_com_e_sem_dados(self):
        sem = self.rodar((30, self.plugar), cabo=True)
        self.assertIn("ainda não é prova", "\n".join(c.conclusao_cabo(sem)))
        self.falso.desplugar()
        com = self.rodar(
            (30, self.plugar), (50, lambda: self.plugar(nome="1-4", pid="0c0b")), cabo=True
        )
        self.assertEqual([d.vid_pid for d in com.cabo], ["dead:0c0b"])
        self.assertIn("### `dead:0c0b`", self.relatorio(com))

    def test_so_abre_sysfs_e_so_para_leitura(self):
        abertos = []
        original = builtins.open

        def espiao(caminho, modo="r", *args, **kwargs):
            abertos.append((Path(caminho), modo))
            return original(caminho, modo, *args, **kwargs)

        def plugar_sem_espiao():
            with mock.patch("builtins.open", original):
                self.plugar()

        with contextlib.ExitStack() as pilha:
            pilha.enter_context(mock.patch("builtins.open", espiao))
            self.rodar((30, plugar_sem_espiao))
        self.assertTrue(abertos)
        for caminho, modo in abertos:
            self.assertEqual(modo, "rb")
            self.assertTrue(caminho.is_relative_to(self.falso.sys), caminho)


if __name__ == "__main__":
    unittest.main()
