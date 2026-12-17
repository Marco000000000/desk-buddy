<p align="center">
  <img src="docs/img/personaggi.png" alt="I personaggi di Clawdy: Clawd, il gatto, il cane, il pinguino e il panda" width="100%">
</p>

<h1 align="center">Clawdy</h1>

<p align="center"><b>Un amichetto da scrivania che ti fa vedere cosa sta facendo Claude Code.</b><br>
Uno schermino sulla scrivania e un'app sul PC: quando Claude lavora, lui lavora; quando aspetti, ti aspetta; quando non fai niente, si addormenta.</p>

<p align="center">
  <a href="release/Installa-Clawdy.exe?raw=true"><b>⬇ Scarica «Installa Clawdy.exe»</b></a><br>
  <sub>(l'ultima versione, nella cartella <a href="release/">release</a>; il firmware della scheda è in <a href="hardware/firmware/">hardware/firmware</a>)</sub>
</p>

---

## Cosa fa

<table>
  <tr>
    <td align="center" width="25%"><img src="docs/img/scena_lavora.png" alt=""><br><b>Claude sta lavorando</b><br>lui è al portatile</td>
    <td align="center" width="25%"><img src="docs/img/scena_legge.png" alt=""><br><b>Claude legge i file</b><br>lui indaga con la lente</td>
    <td align="center" width="25%"><img src="docs/img/scena_comando.png" alt=""><br><b>Claude lancia un comando</b><br>lui fa canestro</td>
    <td align="center" width="25%"><img src="docs/img/scena_dorme.png" alt=""><br><b>Non succede niente</b><br>lui si fa un pisolino</td>
  </tr>
</table>

In alto ci sono sempre **i consumi**: quanto hai usato nella sessione e nella settimana, e fra quanto ripartono.
Sotto il personaggio, una frase dice cosa sta succedendo.

## L'app

<table>
  <tr>
    <td width="50%"><img src="docs/img/app.png" alt="La pagina principale dell'app"></td>
    <td width="50%">
      <p><b>Lo schermo, uguale a quello della scheda.</b></p>
      <p>Sotto, i suoi pulsanti:</p>
      <p>👤 <b>Personaggio</b>: scegli chi c'è sullo schermo<br>
      🔄 <b>Ruota</b>: gira lo schermino<br>
      🔤 <b>Scritte</b>: la frase sì o no<br>
      🖼 <b>Miniatura</b>: un riquadro sempre in vista</p>
      <p>Poi scegli <b>cosa fa lo schermo</b>: segue Claude, segue i consumi, o ti fa solo compagnia.</p>
      <p>Nelle <b>Impostazioni</b> cambi le frasi di ogni personaggio, il collegamento della scheda e poco altro.</p>
    </td>
  </tr>
</table>

## Prima di tutto: Claude Code

Clawdy segue **Claude Code**, quindi serve sul PC. Se non ce l'hai ancora, apri **PowerShell**
(tasto Start, scrivi «PowerShell») e incolla questa riga:

```powershell
irm https://claude.ai/install.ps1 | iex
```

Poi apri un terminale nuovo e scrivi `claude`: si apre il browser per entrare con il tuo account
(serve un abbonamento Pro o superiore). Il comando viene dal [sito ufficiale](https://code.claude.com/docs/en/setup).

## Installare

<table>
  <tr>
    <td align="center" width="33%"><h3>1</h3>Scarica <b>Installa Clawdy.exe</b> e aprilo</td>
    <td align="center" width="33%"><h3>2</h3>Premi <b>Installa</b>: collega da solo Claude Code</td>
    <td align="center" width="33%"><h3>3</h3>Collega la scheda col cavo, o accendila vicino al PC</td>
  </tr>
</table>

Non serve nient'altro. Si disinstalla da *Impostazioni di Windows → App installate*.

### Due avvisi di Windows, normali

Clawdy è un programma nuovo e non firmato, quindi Windows non lo conosce ancora e chiede conferma due volte.
Non è un virus: Windows Defender lo controlla e lo trova pulito.

<p align="center"><img src="docs/img/avvisi.png" alt="1: nel browser, tre puntini e poi Mantieni. 2: all'apertura, Ulteriori informazioni e poi Esegui comunque." width="100%"></p>

## La scheda

<table>
  <tr>
    <td width="45%"><img src="hardware/img/scheda_fronte.png" alt="La scheda Freenove con lo schermo"></td>
    <td>
      Uno schermino da 2,4" con il touch e la batteria, in un case stampato in 3D.<br><br>
      👆 <b>Un tocco</b>: compare il tasto Menu, per cambiare personaggio, modalità e verso<br>
      🔌 <b>Col cavo o in Bluetooth</b>: l'app la trova da sola<br>
      🌙 <b>Da sola</b>: fa compagnia anche senza PC, e quando non serve si spegne
    </td>
  </tr>
</table>

## Ogni personaggio ha le sue scene

<table>
  <tr>
    <td align="center"><img src="docs/img/scena_remo.png" alt=""><br><i>«Remo, remo...»</i></td>
    <td align="center"><img src="docs/img/scena_bob.png" alt=""><br><i>«Via sul bob!»</i></td>
    <td align="center"><img src="docs/img/scena_tamburo.png" alt=""><br><i>«Rullo di tamburi!»</i></td>
    <td align="center"><img src="docs/img/scena_skate.png" alt=""><br><i>«Tengo l'equilibrio!»</i></td>
  </tr>
</table>

Diciannove scene per personaggio, e le frasi le scrivi tu.

## Privacy, in breve

🔒 Clawdy vede solo **quando** Claude fa qualcosa e **quanto** hai usato.
Non legge mai quello che scrivi, né le password. Tutto resta sul tuo PC.

## Vuoi cambiarlo?

Il codice è tutto qui: apri la cartella con **Claude Code** e chiedigli quello che vuoi
(un personaggio nuovo, una scena, un colore). Le regole del progetto sono in [`CLAUDE.md`](CLAUDE.md),
i dettagli tecnici in [`docs/TECNICO.md`](docs/TECNICO.md), la scheda in [`hardware/`](hardware/README.md).

<sub>Clawd è la mascotte di Anthropic, inclusa solo per uso personale. Gli altri personaggi sono originali (CC0).</sub>
