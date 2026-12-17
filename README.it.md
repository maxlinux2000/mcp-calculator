🇪🇸 [Español](README.md) · 🇬🇧 [English](README.en.md) · 🇫🇷 [Français](README.fr.md) · 🇮🇹 [Italiano](README.it.md)

# MCP Calcolatrice 🧮

## Cosa fa

I modelli linguistici, soprattutto quelli piccoli, sbagliano i conti. Questo server MCP dà loro una
calcolatrice che fa le operazioni **davvero**, con aritmetica decimale a 60 cifre: somme, potenze, radici,
logaritmi, trigonometria, arrotondamenti e fattoriali.

- **Sicura:** non esegue codice. Capisce solo numeri, operatori e un elenco chiuso di funzioni, con limiti
  perché nessun calcolo possa bloccarla.
- **Locale:** ascolta solo su questo computer (127.0.0.1), funziona offline e non salva nulla.
- **In quattro lingue:** spagnolo, inglese, francese e italiano, la stessa usata da KASAII.
- Funziona su Linux, macOS e Windows, con processori x64 e ARM64.

Anche le estensioni del browser (per esempio Page Assist) possono usarla. Se non lo vuoi, attiva il token
(vedi «Configurazione iniziale»).

## Schermate

Non ci sono ancora schermate.

## Installazione dal negozio di KASAII

In KASAII, apri il negozio dei server MCP, cerca **Calcolatrice** e premi **Installa**. Non serve
nient'altro: KASAII la avvia da solo.

## Installazione a mano

Scarica il codice dell'ultima versione e, dalla sua cartella:

| Sistema | Comando |
| --- | --- |
| Linux | `./install.sh` |
| macOS | `./install.sh` |
| Windows | doppio clic su `install.bat` |

Si installa in `~/IA/MCP/calculator/` (o in `IA_DIR/MCP/calculator/`) senza creare alcun servizio. Alla
fine, apri KASAII o premi ▶ in 🧠 → Server MCP.

Opzioni utili: `-y` (senza domande), `--status` (stato), `--uninstall` (disinstallare), `--lang es|en|fr|it`.
Su Windows: `install.bat -Yes`, `-Status`, `-Uninstall`, `-Lang`. L'elenco completo è in
[docs/desarrollo.md](docs/desarrollo.md) (in spagnolo).

## Configurazione iniziale

Non ne serve nessuna. Se vuoi, puoi richiedere un token: installa con `--token` (su Windows, `-Token`) e
potranno usarla solo quelli che lo conoscono, come KASAII. Il token viene salvato in `mcp-calculator.env`,
nella sua cartella.

## Strumenti

| Strumento | Cosa fa | Esempio di domanda |
| --- | --- | --- |
| `calcular` | Calcola un'espressione matematica con 60 cifre di precisione | «Quanto fa la radice quadrata di 2 con 20 decimali?» |

Accetta `+ - * / ^ % //`, `sqrt`, `cbrt`, `exp`, `ln`, `log10`, `log2`, `log(x, base)`, `abs`, `floor`,
`ceil`, `round`, `factorial`, `sin`, `cos`, `tan`, `asin`, `acos`, `atan`, `sinh`, `cosh`, `tanh`,
`radians`, `degrees`, `min`, `max`, `pow` e le costanti `pi` ed `e`.

## Requisiti

- **Da KASAII:** niente; Python lo fornisce KASAII.
- **A mano:** Python 3.10 o superiore. Su Debian e Ubuntu, anche `python3-venv`. Su macOS, il Python di
  Homebrew (`brew install python`) o di python.org; quello di Apple non va bene. Su Windows, quello di
  python.org o del Microsoft Store.
- Circa 60 MB di disco e 50 MB di memoria. Usa internet solo durante l'installazione, per scaricare le sue
  librerie Python.

## Licenza

GPL-3.0-or-later. Vedi [LICENSE](LICENSE) e, per le librerie scaricate durante l'installazione,
[THIRD_PARTY.md](THIRD_PARTY.md).
