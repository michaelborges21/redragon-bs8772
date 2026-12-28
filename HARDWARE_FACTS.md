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

- `[DESCONHECIDO]` `VID:PID` do receptor.
- `[DESCONHECIDO]` Chip/SoC do receptor, do teclado e do mouse.
- `[DESCONHECIDO]` Se o cabo USB-C do teclado conecta as linhas de dados (`D+`/`D-`) ou só energia.
- `[DESCONHECIDO]` Conteúdo do HID Report Descriptor: Report IDs, Usage Pages proprietárias, Feature e Output Reports.
- `[DESCONHECIDO]` Se o firmware expõe bateria, iluminação ou DPI pela interface USB/HID.

## 4. Dados reais do aparelho

Preencha só com saída de comando. Campo vazio é melhor que campo inventado.

### Etapa 0: receptor USB

| Campo | Valor | Comando | Data |
|---|---|---|---|
| `VID:PID` | _a preencher_ | `lsusb` | |
| Fabricante e produto (strings USB) | _a preencher_ | `lsusb -v` | |
| Interfaces e drivers | _a preencher_ | `lsusb -t` | |
| Nós `hidraw` | _a preencher_ | `ls -l /dev/hidraw*` | |

### Etapa 0: cabo USB-C do teclado

| Campo | Valor | Comando | Data |
|---|---|---|---|
| Aparece dispositivo novo ao plugar? | _a preencher_ | `sudo dmesg -w` | |
| `VID:PID` por cabo, se houver | _a preencher_ | `lsusb` | |

### Etapa 1: Report Descriptors

Uma linha por Report ID, copiada do descriptor. O arquivo bruto fica em `fixtures/rdesc/`.

| Interface | Report ID | Tipo (Input/Output/Feature) | Tamanho | Usage Page | Arquivo |
|---|---|---|---|---|---|
| _a preencher_ | | | | | |

### Etapa 2: pacotes observados

| Ação física | Pacote extra? | Bytes observados | Arquivo |
|---|---|---|---|
| _a preencher_ | | | |

## DESCARTADOS

Caminhos já testados que não deram em nada, para ninguém cair duas vezes no mesmo buraco.

| Data | O que foi tentado | Resultado | Evidência |
|---|---|---|---|
| | Nenhum ainda | | |
