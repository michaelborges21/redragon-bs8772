# AGENTS.md

Regras para qualquer pessoa ou IA que trabalhe neste repositório. Leia este arquivo e o [`HARDWARE_FACTS.md`](HARDWARE_FACTS.md) antes de mexer em qualquer coisa.

**Objetivo:** investigar o kit sem fio Redragon BS-8772 e construir um utilitário em user-space para Linux (Ubuntu 24), pronto para um porte futuro para Windows. Driver ou HID-BPF só com evidência real e aprovação explícita do Michael.

**Etapa atual:** 2 coletada em 2026-12-28; a Etapa 3 (Matriz de Viabilidade, [`docs/matriz-viabilidade.md`](docs/matriz-viabilidade.md)) teve o escopo da v1 aprovado pelo Michael em 2026-12-28. A Etapa 4 começou com o protótipo somente leitura `tools/monitor_if1.py`. A escuta passiva longa (somente leitura, interface 1) foi autorizada pelo Michael em 2026-12-29: cerca de 2 horas de uso, com janela de até 24 h porque o PC fica sem uso em parte do tempo. Essa escuta rodou em 2026-12-29 (~50 min de uso em 2 h 40 min de relógio): só `0x01` e `0x03`, nenhum `0x05`; falta ver o canal com bateria fraca. Segue **sem autorização** qualquer escrita no Report ID `0x05`. Da Etapa 0 falta separar "cabo só de energia" de "cabo sem linhas de dados". Atualize esta linha quando uma etapa fechar.

## Regras anti-alucinação (inegociáveis)

1. **Zero invenção.** Nunca apresente como fato `VID:PID`, Report ID, bytes, offsets, nomes de registros, flags de comando, APIs de kernel ou "protocolo típico da Redragon" que não tenham saído deste kit.
2. **Etiqueta obrigatória** em toda afirmação técnica sobre o aparelho:
   - `[CONFIRMADO]`: provado por saída de comando ou imagem enviada pelo Michael.
   - `[HIPÓTESE]`: plausível, mas falta um teste explícito.
   - `[DESCONHECIDO]`: não há dados para afirmar.
3. **Somente leitura primeiro.** Nada de fuzzing nem de `SET_REPORT` ou Feature Report arbitrário antes de ler o HID Report Descriptor completo. Escrita cega pode desparear ou travar o receptor.
4. **Não prometa o impossível.** Driver nenhum cria telemetria que o firmware não transmite. Se o descriptor e as capturas não mostram suporte, diga isso.
5. **Exija evidência.** Faltou saída de terminal? Pare e peça só o necessário. Não suponha que um comando funcionou ou falhou.
6. **Não invente flags de CLI.** Use apenas opções verificáveis de ferramentas comuns do Linux.

## Regras anti-loop

1. **Um passo por vez** na investigação guiada: no máximo uma etapa ou um conjunto curto de comandos por resposta, e espere o retorno.
2. **Gate da Etapa 3.** Nada de código completo de daemon, GUI ou driver antes do "APROVADO" do Michael na Matriz de Viabilidade.
3. **Limite de 2 tentativas.** Falhou duas vezes seguidas? Pare de tentar variações. Reavalie o diagnóstico, troque de ferramenta ou declare o bloqueio e peça uma decisão.
4. **Memória de descartados.** Caminho testado e descartado vai para a seção [`DESCARTADOS`](HARDWARE_FACTS.md#descartados), para ninguém repetir.
5. **Encerramento honesto.** Se ficar provado que o firmware não expõe um recurso, marque-o como `[INVIÁVEL POR SOFTWARE — FIRMWARE MUDO]` e proponha no máximo uma alternativa realista no host.

## Anti-escopo (o que não fazer agora)

- Módulo de kernel (`.ko`), DKMS ou código C de kernel.
- Driver `.sys`, KMDF ou UMDF para Windows.
- Trocar o driver USB por WinUSB/Zadig no Windows, porque isso desativa o teclado e o mouse.
- GUI bonita, refatoração estética ou otimização antes de validar o protocolo.

## Roteiro por etapas

Siga em ordem. Os resultados de cada etapa vão para `HARDWARE_FACTS.md`, os arquivos brutos para `fixtures/` e o relatório para `docs/`.

As Etapas 0 e 1 têm um atalho: `python3 tools/coletor_bs8772.py` faz as duas só lendo o sysfs. Os comandos abaixo continuam valendo para conferir ou completar.

### Etapa 0: inventário USB e teste do cabo USB-C

Descobrir o `VID:PID`, a topologia, as interfaces e se o cabo USB-C do teclado leva dados ou só energia.

```bash
lsusb
lsusb -t
ls -l /dev/hidraw*
# Depois de conhecer o VID:PID real:
sudo lsusb -v -d <VID:PID>
# Rode antes de plugar o cabo USB-C e observe as novas linhas:
sudo dmesg -w
```

### Etapa 1: HID Report Descriptors (somente leitura)

Listar Report IDs, tamanhos e tipos (Input, Output, Feature) e procurar as Usage Pages `0x85` (Battery System), `0x84` (Power Device), `0x08` (LEDs) e `0xFF00–0xFFFF` (Vendor Defined).

```bash
sudo ls -la /sys/kernel/debug/hid/
# O asterisco precisa ser expandido como root, por isso o sh -c:
sudo sh -c 'cat /sys/kernel/debug/hid/*/rdesc'
# Alternativa, depois de confirmar o VID:PID:
sudo usbhid-dump -m <VID:PID> -e descriptor
# Decodificação legível, se o hid-tools estiver instalado:
sudo hid-decode /sys/kernel/debug/hid/<ID_DO_DISPOSITIVO>/rdesc
```

### Etapa 2: captura passiva

Ver se ações físicas geram pacotes além de teclas e movimento comuns.

```bash
sudo modprobe usbmon
sudo tshark -i usbmon<BUS> -w captura_bs8772.pcapng
# Ou, em nível de report HID:
sudo hid-recorder
# Ou eventos de entrada e intervalos:
sudo evtest
```

> Essas capturas registram tudo o que for digitado. Não digite senhas nem textos pessoais enquanto grava, e leia [`fixtures/README.md`](fixtures/README.md) antes de versionar qualquer coisa.

Uma ação por vez, anotando o horário:

1. Ficar parado por 10 s (linha de base).
2. Alternar a iluminação do teclado (`FN + Esc`, `FN + ~` ou o atalho do manual físico).
3. Percorrer os 5 níveis no botão de DPI do mouse.
4. Alternar o polling rate do mouse, se houver chave ou atalho físico.
5. Plugar e desplugar o cabo USB-C com o teclado conectado no 2.4G.
6. Esperar o teclado dormir (cerca de 1 min) e acordá-lo.

Não execute `ESC + K` (possível reemparelhamento) sem confirmar no manual físico.

### Etapa 3: leitura segura e Matriz de Viabilidade (GATE OBRIGATÓRIO)

- Só se a Etapa 1 revelar Feature Reports ou Vendor Pages: script Python curto que **apenas lê** (`get_feature_report`) os Report IDs que constam literalmente no descriptor.
- Entregar a matriz das 5 metas e o escopo exato da v1, separando o que vem do hardware do que é estimativa no host.
- **Parar e aguardar o "APROVADO" do Michael.**

### Etapa 4: protótipo e arquitetura

- Protótipo Python somente leitura, com logs hexadecimais e testes por mock/replay sobre `fixtures/`.
- Depois, a implementação em Rust: protocolo puro em `core/`, integração em `platform-linux/` e, no futuro, `platform-windows/`.

## Metas

Avalie cada meta em separado, só com base em capturas reais, e use sempre um destes estados: `[CONFIRMADO NO HARDWARE]`, `[EM INVESTIGAÇÃO]`, `[INVIÁVEL POR SOFTWARE — FIRMWARE MUDO]` ou `[VIÁVEL APENAS POR ESTIMATIVA/HOST]`.

| Meta | Estado |
|---|---|
| 1. Bateria do teclado | `[EM INVESTIGAÇÃO]` |
| 2. Bateria do mouse | `[EM INVESTIGAÇÃO]` |
| 3. Iluminação do teclado (ler e, se possível, controlar) | `[EM INVESTIGAÇÃO]` |
| 4. Medições e telemetria (polling rate, sleep, conexão, tempo de uso, carregamento) | `[EM INVESTIGAÇÃO]` |
| 5. DPI do mouse (ler e, se possível, ajustar) | `[EM INVESTIGAÇÃO]` |

## Formato das respostas na investigação guiada

Vale para o passo a passo das etapas com o Michael, não para PRs. Respostas curtas, em português, com:

- **Etapa atual**
- **Confirmado até aqui** (no máximo 5 itens com `[CONFIRMADO]`)
- **Descartados** (lista acumulada ou "Nenhum ainda")
- **Único próximo passo** (comando exato ou ação única)
- **Evidência que preciso de você** (exatamente o que colar de volta)
