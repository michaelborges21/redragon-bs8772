# HARDWARE_FACTS.md

Ficha de fatos do kit Redragon BS-8772. Aqui só entra dado com origem: nada de palpite com cara de certeza. As etiquetas estão definidas no [`AGENTS.md`](AGENTS.md#regras-anti-alucinação-inegociáveis).

**Para mudar algo para `[CONFIRMADO]`,** cole a saída real, a data e o comando usado, ou aponte para o arquivo em `fixtures/`.

## 1. Confirmado na caixa

Origem: caixa do produto, conferida pelo Michael. São as especificações impressas, não medições.

### Kit

- `[CONFIRMADO]` Redragon BS-8772: teclado e mouse sem fio 2.4 GHz com um único receptor USB nano.

### Teclado `BK-8772`

- `[CONFIRMADO]` Layout 70%, switch mecânico low-profile silencioso.
- `[CONFIRMADO]` Bateria interna de lítio e cabo USB-C destacável, especificado para carregamento.
- `[CONFIRMADO]` Retroiluminação azul com padrões programados.
- `[CONFIRMADO]` 349 × 103 × 23 mm, 368 g ± 20 g.

### Mouse `BM-2509`

- `[CONFIRMADO]` 2 botões laterais e botão de DPI independente.
- `[CONFIRMADO]` 5 níveis de DPI, máximo de 2400.
- `[CONFIRMADO]` Sem iluminação, alimentado por 1 pilha AA.
- `[CONFIRMADO]` 104 × 71 × 38 mm, 69 g ± 10 g.

## 2. Referências externas (a confirmar na unidade física)

Origem: pesquisa anterior do Michael, sem link registrado. Tudo aqui é `[HIPÓTESE]` até ser conferido no aparelho.

| Item | Valor de referência | Estado |
|---|---|---|
| OEM | Eastern Times Technology Co., Ltd. | `[HIPÓTESE]` |
| Teclado: FCC ID | `TUVET-8652D` (`ET-8652D`) | `[HIPÓTESE]` |
| Teclado: bateria | 1600 mAh | `[HIPÓTESE]` |
| Teclado: rádio | 2408–2474 MHz | `[HIPÓTESE]` |
| Teclado: sleep | cerca de 1 min | `[HIPÓTESE]` |
| Teclado: bateria fraca | LED `M` piscando vermelho lentamente | `[HIPÓTESE]` |
| Teclado: atalhos de luz | `FN + Esc` / `FN + ~` | `[HIPÓTESE]` |
| Teclado: reemparelhamento | `ESC + K` (**não executar** sem confirmar no manual físico) | `[HIPÓTESE]` |
| Mouse: FCC ID | `TUVDS-2509G` | `[HIPÓTESE]` |
| Mouse: sensor | PixArt PAW3212 | `[HIPÓTESE]` |
| Mouse: faixa de DPI | 800–2400 | `[HIPÓTESE]` |
| Mouse: polling rate | 125/250 Hz, alternável no hardware | `[HIPÓTESE]` |
| Mouse: sleep | cerca de 8 min | `[HIPÓTESE]` |

## 3. DESCONHECIDOS (proibido chutar)

- `[DESCONHECIDO]` Chip/SoC do receptor, do teclado e do mouse. O receptor se identifica como `MOSART Semi.`; que o chip seja dessa marca é `[HIPÓTESE]`.
- `[DESCONHECIDO]` Se o cabo USB-C do teclado conecta as linhas de dados (`D+`/`D-`) ou só energia.
- `[DESCONHECIDO]` Para que serve o Report ID `0x05` (página `0xF1F2`) e o que significam os bytes dele.
- `[DESCONHECIDO]` Se o firmware expõe bateria, iluminação ou DPI pela interface USB/HID.

## 4. Dados reais do aparelho

Preencha só com saída de comando. Campo vazio é melhor que campo inventado.

Origem das Etapas 0 e 1: relatório do `tools/coletor_bs8772.py`, rodado pelo Michael em 2026-12-28 (kernel `7.0.0-56-generic`). O que vem do descriptor é o que o receptor **declara**, não o que ele de fato envia.

### Etapa 0: receptor USB

| Campo | Valor | Comando | Data |
|---|---|---|---|
| `VID:PID` | `[CONFIRMADO]` `062a:4101` | coletor | 2026-12-28 |
| Fabricante e produto (strings USB) | `[CONFIRMADO]` `MOSART Semi.` / `2.4G Keyboard Mouse` | coletor | 2026-12-28 |
| `bcdDevice`, versão e velocidade | `[CONFIRMADO]` `0101`, USB 1.10, 12 Mbit/s | coletor | 2026-12-28 |
| Interface 0 | `[CONFIRMADO]` `03/01/01`, `usbhid` + `hid-generic`, endpoint `0x81` IN, 8 bytes, 10 ms | coletor | 2026-12-28 |
| Interface 1 | `[CONFIRMADO]` `03/01/02`, `usbhid` + `hid-generic`, endpoint `0x82` IN, 7 bytes, 2 ms | coletor | 2026-12-28 |
| Nós `hidraw` | `[CONFIRMADO]` interface 0 em `hidraw0`, interface 1 em `hidraw1` (o número pode mudar a cada replug) | coletor | 2026-12-28 |

O intervalo do endpoint é o da USB, não o polling rate medido do mouse.


### Etapa 0: cabo USB-C do teclado

| Campo | Valor | Comando | Data |
|---|---|---|---|
| Aparece dispositivo novo ao plugar? | `[CONFIRMADO]` não, em 60 s | coletor | 2026-12-28 |
| `VID:PID` por cabo, se houver | nenhum observado | coletor | 2026-12-28 |

`[HIPÓTESE]` O cabo só leva energia. Falta descartar cabo sem linhas de dados e falha de enumeração com o `sudo dmesg -w`.

### Etapa 1: Report Descriptors

Uma linha por Report ID, copiada do descriptor. O arquivo bruto fica em `fixtures/rdesc/`.

Tamanhos sem o byte do Report ID. Todas as linhas são `[CONFIRMADO]`. Os `.bin` foram remontados do hexadecimal do relatório e têm os tamanhos informados nele (65 e 168 bytes).

| Interface | Report ID | Tipo (Input/Output/Feature) | Tamanho | Usage Page | Arquivo |
|---|---|---|---|---|---|
| 0 | sem ID | Input | 8 bytes | `0x07` Keyboard | [`if0.bin`](fixtures/rdesc/receptor-062a-4101-if0.bin) |
| 0 | sem ID | Output | 1 byte | `0x08` LEDs: Num, Caps e Scroll Lock | [`if0.bin`](fixtures/rdesc/receptor-062a-4101-if0.bin) |
| 1 | `0x01` | Input | 2 bytes | `0x0C` Consumer | [`if1.bin`](fixtures/rdesc/receptor-062a-4101-if1.bin) |
| 1 | `0x02` | Input | 1 byte | `0x01` System Control | [`if1.bin`](fixtures/rdesc/receptor-062a-4101-if1.bin) |
| 1 | `0x03` | Input | 6 bytes | `0x01` Mouse, `0x09` 5 botões, `0x0C` AC Pan | [`if1.bin`](fixtures/rdesc/receptor-062a-4101-if1.bin) |
| 1 | `0x05` | Input | 5 bytes | `0xF1F2`, fora do padrão | [`if1.bin`](fixtures/rdesc/receptor-062a-4101-if1.bin) |
| 1 | `0x05` | Output | 6 bytes | `0xF1F2`, fora do padrão | [`if1.bin`](fixtures/rdesc/receptor-062a-4101-if1.bin) |

- `[CONFIRMADO]` Nenhum Feature Report. Nenhuma página Battery System (`0x85`), Power Device (`0x84`), Lighting (`0x59`) ou Vendor Defined (`0xFF00–0xFFFF`).
- `[HIPÓTESE]` O Report ID `0x05` é um canal proprietário nos dois sentidos. Não envie nada por ele: o formato é `[DESCONHECIDO]`.

### Etapa 2: pacotes observados

| Ação física | Pacote extra? | Bytes observados | Arquivo |
|---|---|---|---|
| _a preencher_ | | | |

## DESCARTADOS

Caminhos já testados que não deram em nada, para ninguém cair duas vezes no mesmo buraco.

| Data | O que foi tentado | Resultado | Evidência |
|---|---|---|---|
| | Nenhum ainda | | |
