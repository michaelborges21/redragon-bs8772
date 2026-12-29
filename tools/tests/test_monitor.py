"""Testes do monitor da interface 1. Bytes de pacotes e árvores de sysfs escritos
aqui são SINTÉTICOS (sintetico) e não dizem nada sobre o BS-8772. A exceção é
TestDescriptorReal, que lê fixtures/rdesc/ (descriptor real da interface 1)."""

import os
import sys
import tempfile
import threading
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import monitor_if1 as m  # noqa: E402

RAIZ = Path(__file__).resolve().parents[2]
RDESC_IF1 = RAIZ / "fixtures" / "rdesc" / "receptor-062a-4101-if1.bin"


def sysfs_sintetico(raiz: Path, hidraw: str, vid: str, pid: str, interface: str, rdesc: bytes) -> None:
    """Monta .../usb/dev/<intf>/hid e o link class/hidraw/<hidraw>/device -> hid."""
    dev = raiz / "devices" / f"usb_{hidraw}"
    intf = dev / "intf"
    hid = intf / "hid"
    hid.mkdir(parents=True)
    (dev / "idVendor").write_text(vid + "\n")
    (dev / "idProduct").write_text(pid + "\n")
    (intf / "bInterfaceNumber").write_text(interface + "\n")
    (hid / "report_descriptor").write_bytes(rdesc)
    no = raiz / "class" / "hidraw" / hidraw
    no.mkdir(parents=True)
    (no / "device").symlink_to(hid)


class TestDescriptorReal(unittest.TestCase):
    @unittest.skipUnless(RDESC_IF1.exists(), "fixture ausente")
    def test_tamanhos_batem_com_a_ficha(self):
        # HARDWARE_FACTS.md, Etapa 1: 0x01=2, 0x02=1, 0x03=6, 0x05=5 bytes de Input.
        self.assertEqual(m.tamanhos_input(RDESC_IF1.read_bytes()), {1: 2, 2: 1, 3: 6, 5: 5})


class TestClassificar(unittest.TestCase):
    TAM = {1: 2, 2: 1, 3: 6, 5: 5}

    def test_declarado_com_tamanho_certo(self):
        ev = m.classificar(bytes.fromhex("01 b5 00"), self.TAM)
        self.assertTrue(ev.declarado)
        self.assertTrue(ev.tamanho_ok)
        self.assertIsNone(ev.botoes)

    def test_mouse_expoe_so_o_byte_de_botoes(self):
        ev = m.classificar(bytes.fromhex("03 06 00 00 00 00 00"), self.TAM)
        self.assertEqual(ev.botoes, 0x06)

    def test_tamanho_diferente(self):
        self.assertFalse(m.classificar(bytes.fromhex("01 b5"), self.TAM).tamanho_ok)

    def test_id_nao_declarado(self):
        ev = m.classificar(bytes.fromhex("09 00 00"), self.TAM)
        self.assertFalse(ev.declarado)
        self.assertIsNone(ev.tamanho_ok)

    def test_pacote_vazio(self):
        with self.assertRaises(ValueError):
            m.classificar(b"", self.TAM)


class TestEstatisticas(unittest.TestCase):
    def test_taxa_com_pares_de_4ms_e_12ms_da_8ms_de_media(self):
        est = m.Estatisticas()
        t = 0.0
        for i in range(40):  # intervalos sintéticos alternando 4 ms e 12 ms
            est.somar(t, 0x03)
            t += 0.004 if i % 2 == 0 else 0.012
        self.assertAlmostEqual(est.taxa_mouse_hz(), 125, delta=2)

    def test_poucos_dados_nao_inventam_taxa(self):
        est = m.Estatisticas()
        for i in range(5):
            est.somar(i * 0.008, 0x03)
        self.assertIsNone(est.taxa_mouse_hz())

    def test_pausas_longas_nao_entram_na_taxa(self):
        est = m.Estatisticas()
        t = 0.0
        for _ in range(30):
            est.somar(t, 0x03)
            t += 0.008
        t += 5.0  # pausa entre rajadas
        for _ in range(30):
            est.somar(t, 0x03)
            t += 0.008
        self.assertAlmostEqual(est.taxa_mouse_hz(), 125, delta=2)

    def test_conta_por_report_id(self):
        est = m.Estatisticas()
        for rid in (1, 1, 3):
            est.somar(0.0, rid)
        self.assertEqual(est.contagem, {1: 2, 3: 1})


class TestSysfs(unittest.TestCase):
    RDESC = bytes.fromhex("05010906a101050719e029e71500250175019508810295017508810195057501c0")

    def test_acha_so_a_interface_1_do_receptor(self):
        with tempfile.TemporaryDirectory() as d:
            raiz = Path(d)
            sysfs_sintetico(raiz, "hidraw0", "062a", "4101", "00", self.RDESC)
            sysfs_sintetico(raiz, "hidraw1", "062a", "4101", "01", self.RDESC)
            sysfs_sintetico(raiz, "hidraw2", "ffff", "0001", "01", self.RDESC)  # outro aparelho
            caminho, bruto = m.achar_hidraw(raiz)
            self.assertEqual(caminho, "/dev/hidraw1")
            self.assertEqual(bruto, self.RDESC)

    def test_numero_do_hidraw_pode_mudar(self):
        with tempfile.TemporaryDirectory() as d:
            raiz = Path(d)
            sysfs_sintetico(raiz, "hidraw7", "062a", "4101", "01", self.RDESC)
            self.assertEqual(m.achar_hidraw(raiz)[0], "/dev/hidraw7")

    def test_sem_receptor_da_erro_claro(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "class" / "hidraw").mkdir(parents=True)
            with self.assertRaises(m.MonitorErro):
                m.achar_hidraw(Path(d))

    def test_recusa_a_interface_0(self):
        with tempfile.TemporaryDirectory() as d:
            raiz = Path(d)
            sysfs_sintetico(raiz, "hidraw0", "062a", "4101", "00", self.RDESC)
            with self.assertRaises(m.MonitorErro):
                m.conferir_interface("/dev/hidraw0", raiz)

    def test_recusa_outro_aparelho(self):
        with tempfile.TemporaryDirectory() as d:
            raiz = Path(d)
            sysfs_sintetico(raiz, "hidraw2", "ffff", "0001", "01", self.RDESC)
            with self.assertRaises(m.MonitorErro):
                m.conferir_interface("/dev/hidraw2", raiz)


class TestMonitorar(unittest.TestCase):
    def test_le_pacotes_e_encerra_limpo_quando_o_dispositivo_some(self):
        # FIFO sintético no lugar do hidraw: o escritor fecha e a leitura devolve fim de dados.
        with tempfile.TemporaryDirectory() as d:
            fifo = os.path.join(d, "sintetico")
            os.mkfifo(fifo)

            def escritor():
                fd = os.open(fifo, os.O_WRONLY)
                os.write(fd, bytes.fromhex("01 b5 00"))
                os.close(fd)

            th = threading.Thread(target=escritor)
            th.start()
            linhas = []
            est = m.monitorar(fifo, {1: 2}, 5, saida=linhas.append)
            th.join()
            self.assertEqual(est.contagem, {1: 1})
            self.assertTrue(any("01 b5 00" in l for l in linhas))
            self.assertTrue(any("leitura interrompida" in l for l in linhas))

    def test_saida_padrao_descarrega_a_cada_linha(self):
        import contextlib
        import io
        buf = io.StringIO()
        buf.flush = lambda: setattr(buf, "descarregou", True)  # type: ignore[method-assign]
        with contextlib.redirect_stdout(buf):
            m._imprimir("x")
        self.assertTrue(getattr(buf, "descarregou", False))


class TestSomenteLeitura(unittest.TestCase):
    def test_codigo_nunca_escreve_no_aparelho(self):
        fonte = (RAIZ / "tools" / "monitor_if1.py").read_text()
        for proibido in ("os.write", "O_WRONLY", "O_RDWR", "ioctl", ".write("):
            self.assertNotIn(proibido, fonte)


if __name__ == "__main__":
    unittest.main()
