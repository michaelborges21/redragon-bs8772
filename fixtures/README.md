# fixtures/

Capturas **reais** do aparelho. Elas vão alimentar os testes por mock/replay, sem precisar do receptor plugado.

| Pasta | Conteúdo | Etapa |
|---|---|---|
| `usb/` | Saídas de `lsusb`, `lsusb -t` e afins | 0 |
| `rdesc/` | HID Report Descriptors brutos | 1 |
| `capturas/` | Gravações de `usbmon` e `hid-recorder` | 2 |

## Regras

1. Dado sintético não entra nestas pastas. Se um teste precisar de um, ele fica junto do teste, com `sintetico` no nome.
2. Não edite uma captura bruta. Se precisar cortar um trecho, salve em outro arquivo e diga o que cortou.
3. Anote a origem no `HARDWARE_FACTS.md`: comando, data e ação física feita.

## Cuidado com o que você digita

Captura de teclado grava teclas: senha digitada durante a gravação vira senha versionada. Além disso, uma captura `usbmon` pega todos os aparelhos do mesmo barramento, e o `lsusb -v` pode mostrar números de série.

Por isso, o `.gitignore` bloqueia o conteúdo de `capturas/` e qualquer `.pcap` ou `.pcapng`. Depois de revisar um arquivo, adicione-o de propósito com `git add -f <arquivo>`.
