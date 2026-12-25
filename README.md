# horisont. for Home Assistant

Vet når sola faktisk treffer stedet ditt, med fjellene regnet med. Bygger på samme måling som
[horisont.naerverk.no](https://horisont.naerverk.no).

Home Assistant vet når sola står opp. Bor du i en dal, kan det gå timer før den når fram. Denne
integrasjonen måler horisonten én gang og regner så ut resten selv, uten nett.

## Det du får

| Enhet | Hva den viser |
|---|---|
| Direkte sol | på når sola er over fjellet, av når den er bak |
| Neste sol, Neste skygge | klokkeslettet sola kommer fram eller forsvinner neste gang |
| Første sol i dag, Siste sol i dag | dagens tider, ukjent hvis sola ikke når fram |
| Sol i dag | hvor lenge det er direkte sol i dag |
| Sola over horisonten | grader over fjellet, under null når den er bak |

Er sola borte hele vinteren, viser «Neste sol» dagen den er tilbake.

Skyer er ikke regnet med. Kombiner med en værintegrasjon hvis det betyr noe.

## Kortet

<img src="docs/kort.png" width="390" alt="Kortet for Gjevilvasshytta: horisonten med solbanen, når sola forsvinner og soltid i dag">

Åpne dashbordet, trykk **Rediger > Legg til kort** og søk etter «horisont.». Velg «Direkte sol» for stedet.
Kortet følger med integrasjonen, så du trenger ikke legge til noe annet. Finner du det ikke, last siden på nytt.

- Et bredere kort viser mer av horisonten. Forholdet mellom høyde og bredde er alltid det samme.
- Fjelltoppene vises med navn og høyde, så mange det er plass til. Slå dem av og på med
  bryteren «Toppnavn» nederst i kortet. Valget huskes i nettleseren eller appen du bruker.
- Er sola bak fjellet, vises den som en stiplet ring.
- Trykk på kortet for å se historikken.

```yaml
type: custom:horisont-card
entity: binary_sensor.hytta_direkte_sol
name: Hytta # valgfritt
```

## Installer

Fra Home Assistant 2026.11 er HACS bygget inn og heter Marketplace.

1. Åpne **Innstillinger > Marketplace > Legg til fra lenke**. I eldre versjoner: åpne HACS, trykk på de tre
   prikkene øverst til høyre og velg **Custom repositories**.
2. Lim inn `https://github.com/Naerverk/horisont-ha` og velg typen **Integration** hvis du blir spurt.
3. Finn «horisont.» og last ned. Start Home Assistant på nytt hvis du blir bedt om det.
4. Gå til **Innstillinger > Enheter og tjenester > Legg til integrasjon** og velg «horisont.».
5. Sett markøren akkurat der sola skal regnes ut, og velg høyde over bakken.

For hånd: kopier `custom_components/horisont` til `custom_components` i oppsettsmappen din.

Du kan legge inn flere steder, for eksempel terrassen, solcellene og hytta. Flytt et sted med
**Konfigurer på nytt**.

## Eksempel

Senk markisen når sola er godt over fjellet, og hev den når sola er borte. Bytt ut navnene med dine.

```yaml
automation:
  - alias: Markise ned i sol
    triggers:
      - trigger: numeric_state
        entity_id: sensor.terrassen_sola_over_horisonten
        above: 3
    actions:
      - action: cover.close_cover
        target:
          entity_id: cover.markise
  - alias: Markise opp når sola er borte
    triggers:
      - trigger: state
        entity_id: binary_sensor.terrassen_direkte_sol
        to: "off"
    actions:
      - action: cover.open_cover
        target:
          entity_id: cover.markise
```

## Godt å vite

- Virker i Norge, der Kartverket har høyder. Nær grensen mangler fjell som ligger på den andre siden.
- «Ta med hus og trær» måler alt innen 400 meter. Trær regnes som tette hele året, og modellen kan være
  noen år gammel. En meter eller to kan bety mye tett på en vegg.
- Koordinatene sendes til Kartverket når horisonten måles og toppnavnene hentes, og ellers ingen steder.
  Horisonten trenger rundt 200 små oppslag, eller rundt 550 med hus og trær. Toppnavnene hentes i bakgrunnen
  rett etterpå.

## Kilder og lisens

Høydedata og stedsnavn: © Kartverket (CC BY 4.0). Koden har MIT-lisens. Et nærverk-prosjekt.
