# Regels voor gokreclame in Nederland, per regel met bron

Uitgegeven door [onlinecasinozondercruks.io](https://onlinecasinozondercruks.io/regels-gokreclame/), waar dezelfde tijdlijn als gewone pagina staat.

Dit is een lijst van de Nederlandse regels over reclame voor kansspelen sinds de opening van de online markt in 2021. Elke regel is
één rij: wat er mag of niet mag, voor wie dat geldt, vanaf welke dag, en de officiële publicatie waar het staat. De uitleg
is van ons; de bron staat er altijd naast, zodat je het zelf kunt nalezen.

Dit is geen juridisch advies en geen volledige wettekst. Voor de geldende tekst van een artikel kijk je in de officiële
publicatie, niet hier.

## Inhoud van de repository

| Bestandspad | Omschrijving |
|---|---|
| `data/regels.json` | Alle regels, gesorteerd op volgorde van invoering. |
| `data/regels.csv` | Dezelfde rijen als CSV (UTF-8, komma, lijsten gescheiden door `;`). |
| `data/status.json` | De laatste controle: stond de controlezin nog op de bronpagina? |
| `scripts/bijwerken.py` | Controleert de opbouw en de bronnen. |

Velden per rij:

| Veldnaam | Uitleg |
|---|---|
| `id` | Vaste naam van de rij, bijvoorbeeld `orka-2ab-lid-1-ongerichte-reclame-2023`. |
| `type` | `regel` (bindend), `uitleg` (beleidsregel van de toezichthouder) of `aankondiging` (nog geen regel). |
| `ingangsdatum` | De dag waarop de regel gaat gelden, `jjjj-mm-dd`. Leeg bij een aankondiging. |
| `besluitdatum` | De datum van het besluit of de wet zelf. |
| `gepubliceerd_op` | De dag van publicatie in het Staatsblad, de Staatscourant of op de site van de Rijksoverheid. |
| `onderwerp` | Onderwerplabels, zoals `bonus`, `sponsoring`, `rolmodellen`. |
| `regel` | De regel in gewone woorden, door ons geschreven. |
| `geldt_voor` | Op wie de regel van toepassing is. |
| `bron_titel`, `bron_kenmerk`, `bron_url` | De officiële publicatie en het artikel. |
| `aanvullende_bronnen` | Andere publicaties waarop de datum of de inhoud steunt. |
| `controle_zin` | Een zin die letterlijk op de bronpagina moet staan, voor de controle. |
| `gelezen_op` | De dag waarop wij de bron hebben gelezen. |
| `opmerking` | Een feitelijke toelichting, bijvoorbeeld als de datum van een aankondiging later is veranderd. |

## Hoe we de regels hebben vastgesteld

We begonnen bij de wet die de online markt opende (Stb. 2019, 127) en bij de twee uitvoeringsbesluiten van 2021, en volgden
daarna elke wijziging die reclame raakt: bonussen, rolmodellen, doelgroepen, sponsoring en de ongerichte reclame. Alleen
wat we in de Staatsblad- of Staatscourantpublicatie zelf hebben gelezen, staat erin als regel. Wat een toezichthouder
daarover zegt, staat als `uitleg`, en wat een ministerie alleen aankondigt als `aankondiging`.

Niet opgenomen: de reclamecodes van de branche, regels uit de Mediawet die buiten de kansspelregels vallen, en alles wat we
niet in een officiële publicatie konden nalezen.

## Controle en onderhoud

```
python -I scripts/bijwerken.py --valideer      # opbouw van data/regels.json controleren, zonder netwerk
python -I scripts/bijwerken.py --controleer    # elke bronpagina lezen en de controlezin zoeken
python -I scripts/bijwerken.py --csv           # CSV opnieuw maken uit de JSON
```

Het programma zoekt zelf geen nieuwe regels en schrijft nooit een regel. Het meldt alleen als een bron niet meer bereikbaar
is of de controlezin niet meer op de pagina staat. Een nieuwe publicatie vinden en lezen doet een mens; die zet de rij erbij,
met bron, datum en controlezin, en draait daarna `--valideer` en `--controleer`.

Het programma gebruikt alleen de standaardbibliotheek van Python 3, doet hoogstens één verzoek per seconde, meldt zich met een
eigen User-Agent en volgt `robots.txt`. Staat `ALL_PROXY` op een `socks5h://`-adres, dan loopt het verkeer via `curl`.
Tests: `python -m unittest discover -s tests`.

## Bronnen en licentie

- Alle regels komen uit publicaties op [officielebekendmakingen.nl](https://zoek.officielebekendmakingen.nl/) en uit
  nieuwsberichten van de [Rijksoverheid](https://www.rijksoverheid.nl/). We lezen alleen losse publicaties en kopiëren geen
  tekst; de formuleringen in `regel` zijn van ons.
- Voor de gegevens en de tekst geldt [CC BY 4.0 (Naamsvermelding)](https://creativecommons.org/licenses/by/4.0/); voor de
  code de [MIT-licentie](LICENSE).
- Geef bij hergebruik de bron: “onlinecasinozondercruks.io, naar officiële publicaties”.

Aanvullingen en correcties zijn welkom via een issue of pull request; geef er de officiële publicatie bij. In deze repository
staan geen casino's, aanbiedingen of affiliatelinks.
