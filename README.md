# GitHub di casa

Il tuo GitHub sul PC: i tuoi repository, il sito e i progetti in locale, e un pulsante che scarica da GitHub tutte le novità. Funziona anche senza Internet.

Autore: Danilo D'Auria · licenza MIT · versione 1.0.0

## Leggi prima

- **Cosa serve:** Windows 10 o 11 a 64 bit, oppure Linux su base Debian (Debian, Ubuntu, Linux Mint, Zorin OS, Pop!_OS…). Circa 1 GB libero e, per il primo scaricamento, la connessione a Internet.
- **Cosa chiede:** il tuo nome utente GitHub, l'email e una password per l'account di casa (vale solo su quel PC), più la password del computer su Linux. Il token GitHub è facoltativo: serve solo se hai repository privati da scaricare.
- **Cosa fa da solo:** installa Gitea (Windows) o Forgejo (Linux), crea l'utente, la chiave, la configurazione, il programma di sincronizzazione, le pagine locali, i pulsanti sul Desktop e il controllo automatico ogni 30 minuti.
- **Dove trovi tutto dopo:** GitHub di casa su `http://localhost:3000`, sito e progetti su `http://localhost:8080`.
- **Windows 7 e 8.1:** il server moderno non funziona su questi sistemi. Lì si usa l'archivio sfogliabile con `AGGIORNA-ARCHIVIO.bat`.
- **Un solo account GitHub per installazione.** Per un altro account, cambia `"utente_github"` nel file di configurazione (vedi sotto).

## Windows 10 e 11 (64 bit)

1. Vai alla pagina [Releases](../../releases/latest) e scarica **`GitHubDiCasa-Windows.exe`**.
2. Fai doppio clic. Windows chiede il permesso di amministratore: rispondi **Sì**.
3. Compila i campi:
   - **Nome utente GitHub**: il tuo account su GitHub (esempio: `danilodauria`).
   - **Token GitHub**: vuoto se i repository sono pubblici.
   - **Nome utente di casa**: puoi lasciare lo stesso nome.
   - **Email** e **Password di casa** (almeno 8 caratteri, la ripeti due volte).
4. Premi **Installa ora** e aspetta: la finestra mostra i sei passi. Se mancano Git e Python, li installa da sola (winget).
5. Alla fine vedi due pulsanti: **Apri GitHub di casa** e **Apri sito e progetti**.

I pulsanti sono anche sul Desktop e nel menu Start: **Sincronizza con GitHub**, **GitHub di casa**, **Sito e progetti offline**. Ogni 30 minuti il PC controlla da solo e mostra un avviso se ci sono novità.

Dove sta tutto: `C:\GitHubCasa\gitea` (Gitea), `C:\GitHubCasa\programmi` (sincronizza.py e server_pagine.py), la configurazione in `%APPDATA%\github-di-casa\config.json`.

## Linux Debian, Ubuntu, Mint (e derivate)

1. Vai alla pagina [Releases](../../releases/latest) e scarica **`GitHubDiCasa-Linux.deb`**.
2. Installalo con un doppio clic (gestore applicazioni) oppure dal terminale:
   ```
   sudo apt install ./GitHubDiCasa-Linux.deb
   ```
3. Apri il menu applicazioni e avvia **Installa GitHub di casa** (oppure scrivi `github-di-casa-installa` nel terminale).
4. Compila i campi come su Windows, più la **Password del computer** (serve per installare i programmi con sudo; non viene salvata).
5. Premi **Installa ora** e aspetta: la finestra mostra i cinque passi.

Alla fine trovi sulla Scrivania e nel menu tre pulsanti: **Sincronizza con GitHub**, **GitHub di casa**, **Sito e progetti offline**. Il controllo automatico è un timer di systemd che gira ogni 30 minuti.

Dove sta tutto: Forgejo in `/var/lib/forgejo`, la configurazione in `/etc/forgejo/app.ini`, i programmi in `~/.local/share/github-di-casa`, le pagine su http://localhost:8080 (nginx).

## Uso di tutti i giorni

- Non devi fare niente: ogni 30 minuti, se c'è linea, il PC controlla GitHub e ti avvisa se ci sono novità.
- Quando vuoi, premi **Sincronizza con GitHub**: scarica commit, rami, versioni con i loro allegati, repository nuovi, e rifà le pagine locali.
- Senza linea il pulsante non scarica nulla, ma GitHub di casa e le pagine funzionano lo stesso.
- Se un ramo o un'etichetta è stato cambiato sia in casa sia su GitHub, il programma non sovrascrive: lo segnala con **ATTENZIONE**.
- Le finestre nere dei comandi non compaiono: i comandi girano nascosti e a priorità bassa.

## Comandi utili

| Per… | Windows | Linux |
|---|---|---|
| sincronizzare dal terminale | `python C:\GitHubCasa\programmi\sincronizza.py` | `python3 ~/.local/share/github-di-casa/sincronizza.py` |
| solo controllare le novità | aggiungi `--controlla` | aggiungi `--controlla` |
| rifare solo le pagine locali | aggiungi `--pagine` | aggiungi `--pagine` |
| leggere l'ultimo resoconto | `%LOCALAPPDATA%\github-di-casa\ultimo-resoconto.txt` | `~/.local/share/github-di-casa/ultimo-resoconto.txt` |
| Gitea/Forgejo è acceso? | servizio «gitea» in Servizi | `systemctl status forgejo` |

## Configurazione

Il file `config.json` (Windows: `%APPDATA%\github-di-casa\config.json`, Linux: `~/.config/github-di-casa/config.json`) contiene:

- `utente_github`: l'account GitHub da scaricare;
- `token_github`: facoltativo, per i repository privati;
- `forgejo_url`, `forgejo_utente`, `forgejo_token`: il GitHub di casa (creati dall'installatore, non serve metterci mano);
- `cartella_pagine`: dove finiscono le pagine locali;
- `automatico`: `true` = il controllo ogni 30 minuti scarica anche da solo, senza premere il pulsante;
- `allegati`: `"ultima"` (solo gli allegati dell'ultima versione), `"tutti"`, `"nessuno"`.

## Se qualcosa non va

- **«Una sincronizzazione è già in corso»**: chiudi le finestre «GitHub di casa» rimaste aperte e riprova.
- **Gitea non si avvia (Windows)**: guarda `C:\GitHubCasa\gitea\log\gitea.log`.
- **Forgejo non si avvia (Linux)**: `systemctl status forgejo` e `sudo journalctl -u forgejo -n 50`.
- **La porta 3000 o 8080 è occupata**: chiudi il programma che la usa e riavvia il servizio.
- **Reinstallare**: rilancia lo stesso eseguibile (Windows) o lo stesso programma dal menu (Linux); riusa ciò che c'è e aggiorna il resto.

## Disinstallare

- **Windows**: rimuovi le due operazioni pianificate in Utilità di pianificazione › GitHubDiCasa, ferma e cancella il servizio `gitea` (`sc delete gitea`), poi cancella `C:\GitHubCasa` e `%APPDATA%\github-di-casa`.
- **Linux**: `sudo apt remove github-di-casa`, poi `sudo systemctl disable --now forgejo`, cancella `/var/lib/forgejo`, `/etc/forgejo`, `~/.local/share/github-di-casa`, `~/.config/github-di-casa` e il file nginx `/etc/nginx/sites-enabled/github-di-casa`.

## Note tecniche

- `installa.py`: l'installatore, con finestra (tkinter) o `--console`; `--prova` controlla i dati senza installare; `--versione` mostra la versione.
- `sincronizza.py`: il motore. Scarica da GitHub tenendo uno specchio locale, invia rami ed etichette al GitHub di casa senza mai forzare, copia le versioni con gli allegati e ricostruisce le pagine locali.
- `server_pagine.py`: su Windows serve le pagine locali sulla porta 8080 (su Linux lo fa nginx).
- La compilazione automatica è in `.github/workflows/build-release.yml`: a ogni release pubblicata crea `GitHubDiCasa-Windows.exe` (PyInstaller, su Windows) e `GitHubDiCasa-Linux.deb` (dpkg-deb, su Ubuntu) e li allega alla release.
- Non vengono copiati da GitHub: Issues, impostazioni e segreti delle Actions. Le pagine locali sono quelle prodotte su GitHub all'ultima sincronizzazione.
