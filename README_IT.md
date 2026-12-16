# Fuel Prices Italy

Italiano | [English](README.md)

![ha-fuel-prices](assets/header.png)

> **Questo è un fork** di [nuggetz/ha-fuel-prices-ita](https://github.com/nuggetz/ha-fuel-prices-ita).
> Aggiunge una card con la lista dei distributori e i loghi dei marchi (vedi [Card Fuel Stations](#card-fuel-stations)),
> più alcune opzioni proposte anche all'originale come pull request: seguire la posizione di una persona,
> uno slider per il raggio, il numero di distributori più economici a scelta, il codice e la data del prezzo
> di ogni distributore. Per usarlo, aggiungi `https://github.com/privatepenguinzero/ha-fuel-prices-ita` come
> repository personalizzato (tipo **Integrazione**) nel Marketplace/HACS al posto dell'originale.

[![hacs_badge](https://img.shields.io/badge/HACS-Default-41BDF5.svg)](https://github.com/hacs/default)
[![License: MIT](https://img.shields.io/github/license/nuggetz/ha-fuel-prices-ita)](LICENSE)
[![Release](https://img.shields.io/github/v/release/nuggetz/ha-fuel-prices-ita?display_name=tag)](https://github.com/nuggetz/ha-fuel-prices-ita/releases)
[![Issues](https://img.shields.io/github/issues/nuggetz/ha-fuel-prices-ita)](https://github.com/nuggetz/ha-fuel-prices-ita/issues)

[![Apri la tua istanza Home Assistant e apri il repository nell'Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=nuggetz&repository=ha-fuel-prices-ita&category=integration)
[![Apri la tua istanza Home Assistant e avvia la configurazione di una nuova integrazione.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=fuel_prices_italy)

## 🇮🇹 README Versione italiana

## Quick Guide

Custom component per Home Assistant che espone sensori con i **prezzi del carburante in Italia** usando i dati open del MIMIT. Dati pubblici, aggiornati ogni mattina, senza autenticazione.

### Installazione rapida

1. Apri HACS e cerca **Fuel Prices Italy** (è nello store predefinito, nessun repository personalizzato da aggiungere)
2. Clicca **Scarica** e riavvia Home Assistant
3. Impostazioni → Dispositivi e servizi → Aggiungi integrazione → **Fuel Prices Italy**

### Configurazione

Imposta raggio di ricerca e tipi di carburante. Se la posizione di casa in HA non è configurata, viene chiesto un indirizzo italiano per trovare le stazioni vicine (geocoding via OpenStreetMap, nessuna API key).

### Sensori

Per ogni carburante selezionato vengono create fino a 12 entità: i sei prezzi (min / media / max × self / servito) più, per ogni modalità, la classifica delle 5 stazioni più economiche, la media a 7 giorni e il trend a 7 giorni. Di default sono attivi solo benzina e gasolio self. Ogni sensore prezzo espone: stazione più economica, indirizzo, distanza, numero stazioni nel raggio.

### Fonte dati

**MIMIT** open data, licenza [IODL 2.0](https://www.dati.gov.it/iodl/2.0/). CSV prezzi aggiornato ogni mattina alle 08:00.

---

# Guida

Monitora in tempo reale i prezzi dei carburanti in Italia all'interno di Home Assistant, utilizzando gli open data ufficiali del Ministero delle Imprese e del Made in Italy (MIMIT). Zero autenticazione, zero costi.

---

## Funzionalità

| Funzionalità | Dettaglio |
| --- | --- |
| Fonte dati | CSV open data del MIMIT (aggiornato quotidianamente alle 08:00 IT) |
| Chiave API richiesta | No |
| Geo-filtraggio | Stazioni entro un raggio configurabile dalla posizione di casa di HA |
| Tipi di carburante | Benzina, Gasolio, GPL, Metano (CNG), HVO, Blue Diesel |
| Modalità | Self-service e servito separati |
| Statistiche | Prezzo minimo, medio e massimo per tipo di carburante / modalità |
| Stazioni più economiche | Classifica delle 5 stazioni più convenienti nel raggio, con prezzo e distanza |
| Storico prezzi | Media e trend a 7 giorni, accumulati in locale e conservati tra i riavvii |
| Blueprint | Tre automazioni importabili: soglia di prezzo, momento giusto per fare rifornimento, riepilogo giornaliero |
| Intervallo aggiornamento | Configurabile: 1 / 3 / 6 / 12 ore (predefinito 6 ore) |
| Versione minima HA | 2024.1 |
| Versione minima Python | 3.12 |

---

## Installazione

### HACS (consigliato)

Questa integrazione fa parte dello **store predefinito di HACS** — non serve aggiungere nessun repository personalizzato.

1. Apri HACS e cerca **Fuel Prices Italy**
2. Clicca su **Scarica** e riavvia Home Assistant
3. Vai su **Impostazioni → Dispositivi e servizi → Aggiungi integrazione**
4. Cerca **Fuel Prices Italy** e segui la procedura guidata di configurazione

In alternativa usa i badge a un clic in cima alla pagina: il primo apre il repository direttamente nel tuo HACS, il secondo avvia la configurazione.

> **Consiglio per la riconfigurazione:** Dopo la configurazione iniziale, puoi andare nelle opzioni dell'integrazione per modificare il raggio di ricerca, aggiungere o rimuovere tipi di carburante, regolare l'intervallo di aggiornamento, attivare/disattivare i prezzi del servito o spostare il centro di ricerca su un altro indirizzo. Puoi anche scegliere una persona o un dispositivo in **Segui la posizione di**: la ricerca segue la sua posizione e la lista si aggiorna appena si sposta di più di 1 km (comodo con una voce per ogni guidatore). Il raggio è anche un'entità numero **Raggio di ricerca** (1–50 km), da mettere come slider in una dashboard: cambiarlo rifiltra i distributori già scaricati, senza ricaricare l'integrazione. **Distributori nella lista dei più economici** sceglie quanti distributori tiene la classifica (1–30, predefinito 5).
>
> **Monitorare più zone:** Aggiungi l'integrazione più di una volta. Ogni voce può avere il proprio centro di ricerca (un indirizzo personalizzato, oppure la posizione di casa di HA come default), raggio e tipi di carburante — comodo per tenere d'occhio i prezzi vicino a casa e vicino al lavoro contemporaneamente.

### Manuale (solo se non usi HACS)

1. Scarica l'ultima versione dalla [pagina delle Release](https://github.com/nuggetz/ha-fuel-prices-ita/releases)
2. Copia la cartella `custom_components/fuel_prices_italy/` nella tua directory `config/custom_components/`
3. Riavvia Home Assistant
4. Aggiungi l'integrazione da **Impostazioni → Dispositivi e servizi**

---

## Sensori

L'integrazione crea fino a **12 sensori per tipo di carburante**: sei sensori di prezzo (min / med / max × self-service / servito), più la classifica delle stazioni più economiche, la media a 7 giorni e il trend a 7 giorni per ciascuna modalità.

Sono **abilitati per impostazione predefinita** solo **benzina e gasolio self-service**, e fra i sensori di prezzo solo min e media. Tutti gli altri possono essere abilitati singolarmente nel registro delle entità.

### Struttura delle entità (Pattern)

```text
sensor.fuel_prices_italy_{fuel}_{mode}_{stat}
sensor.fuel_prices_italy_{fuel}_{mode}_cheapest_5
sensor.fuel_prices_italy_{fuel}_{mode}_7_day_average
sensor.fuel_prices_italy_{fuel}_{mode}_7_day_trend
```

Dove `{fuel}` = `gasoline | diesel | lpg | methane | hvo | blue_diesel`, `{mode}` = `self_service | full_service`, `{stat}` = `min | avg | max`.

### Sensori classifica e storico

Seguono lo stesso schema carburante × modalità dei sensori di prezzo; qui sono elencati quelli della benzina self-service come esempio.

| ID Entità | Unità | Abilitato di default | Descrizione |
| --- | --- | --- | --- |
| `sensor.fuel_prices_italy_gasoline_self_service_cheapest_5` | EUR/L | ✅ | Prezzo più basso nel raggio; la classifica delle 5 stazioni è negli attributi |
| `sensor.fuel_prices_italy_gasoline_self_service_7_day_average` | EUR/L | ✅ | Media delle medie di zona giornaliere raccolte finora |
| `sensor.fuel_prices_italy_gasoline_self_service_7_day_trend` | % | ✅ | Media di zona di oggi rispetto a quella media — negativo significa più conveniente del solito |

### Elenco completo delle entità di prezzo

| ID Entità | Unità | Abilitato di default | Descrizione |
| --- | --- | --- | --- |
| `sensor.fuel_prices_italy_gasoline_self_service_min` | EUR/L | ✅ | Benzina self-service più economica nel raggio |
| `sensor.fuel_prices_italy_gasoline_self_service_avg` | EUR/L | ✅ | Prezzo medio benzina self-service nel raggio |
| `sensor.fuel_prices_italy_gasoline_self_service_max` | EUR/L | — | Benzina self-service più cara nel raggio |
| `sensor.fuel_prices_italy_gasoline_full_service_min` | EUR/L | — | Benzina servito più economica nel raggio |
| `sensor.fuel_prices_italy_gasoline_full_service_avg` | EUR/L | — | Prezzo medio benzina servito nel raggio |
| `sensor.fuel_prices_italy_gasoline_full_service_max` | EUR/L | — | Benzina servito più cara nel raggio |
| `sensor.fuel_prices_italy_diesel_self_service_min` | EUR/L | ✅ | Gasolio self-service più economico nel raggio |
| `sensor.fuel_prices_italy_diesel_self_service_avg` | EUR/L | ✅ | Prezzo medio gasolio self-service nel raggio |
| `sensor.fuel_prices_italy_diesel_self_service_max` | EUR/L | — | Gasolio self-service più caro nel raggio |
| `sensor.fuel_prices_italy_diesel_full_service_min` | EUR/L | — | Gasolio servito più economico nel raggio |
| `sensor.fuel_prices_italy_diesel_full_service_avg` | EUR/L | — | Prezzo medio gasolio servito nel raggio |
| `sensor.fuel_prices_italy_diesel_full_service_max` | EUR/L | — | Gasolio servito più caro nel raggio |
| `sensor.fuel_prices_italy_lpg_self_service_min` | EUR/L | — | GPL self-service più economico nel raggio |
| `sensor.fuel_prices_italy_lpg_self_service_avg` | EUR/L | — | Prezzo medio GPL self-service nel raggio |
| `sensor.fuel_prices_italy_lpg_self_service_max` | EUR/L | — | GPL self-service più caro nel raggio |
| `sensor.fuel_prices_italy_lpg_full_service_min` | EUR/L | — | GPL servito più economico nel raggio |
| `sensor.fuel_prices_italy_lpg_full_service_avg` | EUR/L | — | Prezzo medio GPL servito nel raggio |
| `sensor.fuel_prices_italy_lpg_full_service_max` | EUR/L | — | GPL servito più caro nel raggio |
| `sensor.fuel_prices_italy_methane_self_service_min` | EUR/kg | — | Metano self-service più economico nel raggio |
| `sensor.fuel_prices_italy_methane_self_service_avg` | EUR/kg | — | Prezzo medio metano self-service nel raggio |
| `sensor.fuel_prices_italy_methane_self_service_max` | EUR/kg | — | Metano self-service più caro nel raggio |
| `sensor.fuel_prices_italy_methane_full_service_min` | EUR/kg | — | Metano servito più economico nel raggio |
| `sensor.fuel_prices_italy_methane_full_service_avg` | EUR/kg | — | Prezzo medio metano servito nel raggio |
| `sensor.fuel_prices_italy_methane_full_service_max` | EUR/kg | — | Metano servito più caro nel raggio |
| `sensor.fuel_prices_italy_hvo_self_service_min` | EUR/L | — | HVO/biodiesel self-service più economico |
| `sensor.fuel_prices_italy_hvo_self_service_avg` | EUR/L | — | Prezzo medio HVO/biodiesel self-service |
| `sensor.fuel_prices_italy_hvo_self_service_max` | EUR/L | — | HVO/biodiesel self-service più caro |
| `sensor.fuel_prices_italy_hvo_full_service_min` | EUR/L | — | HVO/biodiesel servito più economico |
| `sensor.fuel_prices_italy_hvo_full_service_avg` | EUR/L | — | Prezzo medio HVO/biodiesel servito |
| `sensor.fuel_prices_italy_hvo_full_service_max` | EUR/L | — | HVO/biodiesel servito più caro |
| `sensor.fuel_prices_italy_blue_diesel_self_service_min` | EUR/L | — | Blue Diesel self-service più economico |
| `sensor.fuel_prices_italy_blue_diesel_self_service_avg` | EUR/L | — | Prezzo medio Blue Diesel self-service |
| `sensor.fuel_prices_italy_blue_diesel_self_service_max` | EUR/L | — | Blue Diesel self-service più caro |
| `sensor.fuel_prices_italy_blue_diesel_full_service_min` | EUR/L | — | Blue Diesel servito più economico |
| `sensor.fuel_prices_italy_blue_diesel_full_service_avg` | EUR/L | — | Prezzo medio Blue Diesel servito |
| `sensor.fuel_prices_italy_blue_diesel_full_service_max` | EUR/L | — | Blue Diesel servito più caro |

### Attributi dei sensori

Ogni **sensore di prezzo** (min / med / max) espone i seguenti attributi aggiuntivi:

| Attributo | Tipo | Descrizione |
| --- | --- | --- |
| `stations_count` | int | Numero di stazioni nel raggio che distribuiscono questo carburante |
| `cheapest_station` | string | Gestore / marchio della stazione più economica |
| `cheapest_station_address` | string | Indirizzo completo della stazione più economica |
| `cheapest_station_distance_km` | float | Distanza in km dalla stazione più economica |
| `last_updated` | string | Timestamp dei dati MIMIT (`gg/MM/aaaa HH:mm:ss`) |
| `radius_km` | float | Raggio di ricerca attualmente in uso |

Il sensore **cheapest 5** porta con sé la classifica:

| Attributo | Tipo | Descrizione |
| --- | --- | --- |
| `stations` | list | Fino a 5 voci (o il numero scelto nelle opzioni), dalla più economica, ognuna con `id` (codice MIMIT dell'impianto), `name`, `brand`, `address`, `price`, `updated` (quando il distributore ha comunicato quel prezzo, `gg/MM/aaaa HH:mm:ss`), `distance_km`, `latitude`, `longitude`. Non salvato nello storico del recorder |
| `last_updated` | string | Timestamp dei dati MIMIT |
| `radius_km` | float | Raggio di ricerca attualmente in uso |

Una stazione che vende più prodotti dello stesso tipo (per esempio "Benzina" e "Benzina 100 ottani") compare **una sola volta**, al suo prezzo più basso fra quelli corrispondenti: così una singola stazione non può occupare tutta la classifica.

Il sensore **media 7 giorni** espone la finestra da cui è calcolato:

| Attributo | Tipo | Descrizione |
| --- | --- | --- |
| `min_7d` / `max_7d` | float | Prezzo più basso e più alto visti nella finestra |
| `days_collected` | int | Giorni di dati raccolti finora (1–7) |
| `history` | list | Una voce per giorno: `date`, `min`, `avg`, `max` |

Il sensore **trend 7 giorni** espone `today_avg`, `avg_7d` e `days_collected`.

> **Come funziona lo storico.** Il MIMIT pubblica solo il prezzo corrente — non esiste un endpoint storico — quindi la finestra di 7 giorni viene costruita sulla tua installazione: uno snapshot al giorno, salvato in `.storage` per sopravvivere ai riavvii. Questo significa che **lo storico parte vuoto al momento dell'installazione**: i sensori a 7 giorni restano _sconosciuti_ finché non è stato registrato un secondo giorno, e la finestra è piena solo dopo una settimana. Il trend è calcolato sulla media di zona e non sul minimo, perché una sola stazione che cambia prezzo farebbe oscillare il minimo da sola.

---

## Configurazione

### Opzioni di configurazione (procedura iniziale)

| Campo | Predefinito | Intervallo | Note |
| --- | --- | --- | --- |
| Raggio di ricerca | 5 km | 1 – 50 km | Selettore a scorrimento (Slider) |
| Tipi di carburante | Benzina, Gasolio | Tutti i tipi | Selezione multipla |
| Indirizzo del centro | Posizione di casa HA | Qualsiasi indirizzo italiano | Opzionale — lascia vuoto per usare la posizione di casa di HA |

> Il centro corrisponde di default alla posizione di casa di HA. Compila il campo opzionale **Indirizzo del centro** per sovrascriverlo — utile quando aggiungi l'integrazione più volte per monitorare zone diverse. Se la posizione di casa di HA non è configurata (latitudine/longitudine = 0), il passaggio con l'indirizzo diventa obbligatorio. Gli indirizzi vengono risolti tramite [Nominatim / OpenStreetMap](https://nominatim.openstreetmap.org) — nessuna chiave API richiesta.

### Opzioni (riconfigurabili in qualsiasi momento)

| Campo | Predefinito | Note |
| --- | --- | --- |
| Raggio di ricerca | 5 km | Slider da 1 a 50 km |
| Tipi di carburante | Benzina, Gasolio | Selezione multipla; le modifiche si applicano al prossimo aggiornamento |
| Indirizzo del centro | _(invariato)_ | Opzionale; inserisci un indirizzo per spostare il centro della ricerca, lascia vuoto per mantenere quello attuale |
| Intervallo aggiornamento | 6 ore | Opzioni: 1 / 3 / 6 / 12 ore |
| Includi prezzi servito | Attivo | Interruttore per nascondere tutte le entità _full_service_ |

---

## Card Fuel Stations

L'integrazione porta con sé una card e la carica da sola: non serve aggiungere risorse. Aggiungi una card,
scegli **Fuel Stations** e uno dei sensori "più economiche".

![Card Fuel Stations](assets/fuel-stations-card.png)

Ogni riga mostra logo del marchio, prezzo, distanza e quando il distributore ha comunicato il prezzo
("oggi 07:12" o la data). Toccando un distributore chiede con cosa aprirlo: Apple Mappe, Google Maps,
OpenStreetMap, una mappa dentro Home Assistant o il menu Condividi. Su Android apre direttamente l'app di
mappe predefinita.

```yaml
type: custom:fuel-stations-card
entity: sensor.fuel_prices_italy_gasoline_self_service_cheapest_5
title: Benzina       # facoltativo
max_rows: 10         # facoltativo, di default tutti quelli del sensore
show_date: true      # facoltativo
```

I loghi vengono scaricati la prima volta che un marchio compare vicino a te, dall'indice dei marchi di
OpenStreetMap e da Wikidata (il logo su Wikimedia Commons, altrimenti l'immagine della pagina Facebook;
per alcuni marchi regionali l'icona del loro sito), e salvati in `.storage/fuel_prices_italy_logos`. Vengono
contattati solo quegli indirizzi fissi e tenute solo immagini PNG, JPEG e WebP. I marchi senza logo noto
hanno l'icona della pompa e vengono riprovati dopo una settimana (dopo un'ora se mancava la rete). I loghi
sono marchi dei rispettivi proprietari: l'integrazione non ne contiene nessuno.

## Esempi di schede per la Dashboard

### Scheda Markdown — panoramica rapida dei prezzi

```yaml
type: markdown
content: >
  ## ⛽ Carburante vicino a te

  | Tipo | Self min | Self avg |
  |------|----------|----------|
  | Benzina | {{ states('sensor.fuel_prices_italy_gasoline_self_service_min') }} €/L | {{ states('sensor.fuel_prices_italy_gasoline_self_service_avg') }} €/L |
  | Gasolio | {{ states('sensor.fuel_prices_italy_diesel_self_service_min') }} €/L | {{ states('sensor.fuel_prices_italy_diesel_self_service_avg') }} €/L |

  📍 Stazione più economica (benzina):
  {{ state_attr('sensor.fuel_prices_italy_gasoline_self_service_min', 'cheapest_station') }}
  — {{ state_attr('sensor.fuel_prices_italy_gasoline_self_service_min', 'cheapest_station_address') }}
  ({{ state_attr('sensor.fuel_prices_italy_gasoline_self_service_min', 'cheapest_station_distance_km') }} km)

```

### Scheda Markdown — le 5 stazioni più economiche

```yaml
type: markdown
content: >
  ## ⛽ Benzina più economica vicino a te

  {% for s in state_attr('sensor.fuel_prices_italy_gasoline_self_service_cheapest_5', 'stations') %}
  **{{ loop.index }}. {{ s.name }}** — {{ s.price }} €/L ({{ s.distance_km }} km)
  {{ s.address }}
  {% endfor %}

  _Trend 7 giorni: {{ states('sensor.fuel_prices_italy_gasoline_self_service_7_day_trend') }}%
  rispetto a una media di {{ states('sensor.fuel_prices_italy_gasoline_self_service_7_day_average') }} €/L_
```

### Scheda Statistiche — storico prezzi a 7 giorni

```yaml
type: statistics-graph
title: Benzina, ultimi 7 giorni
entities:
  - sensor.fuel_prices_italy_gasoline_self_service_min
  - sensor.fuel_prices_italy_gasoline_self_service_7_day_average
days_to_show: 7
stat_types:
  - mean
```

### Scheda Entità — tutti i sensori predefiniti

```yaml
type: entities
title: Prezzi Carburante
entities:
  - entity: sensor.fuel_prices_italy_gasoline_self_service_min
    name: Benzina min
  - entity: sensor.fuel_prices_italy_gasoline_self_service_avg
    name: Benzina medio
  - entity: sensor.fuel_prices_italy_diesel_self_service_min
    name: Gasolio min
  - entity: sensor.fuel_prices_italy_diesel_self_service_avg
    name: Gasolio medio

```

---

## Esempi di automazioni

### Avviso quando la benzina scende sotto una determinata soglia

```yaml
automation:
  alias: "Avviso prezzo benzina basso"
  trigger:
    - platform: numeric_state
      entity_id: sensor.fuel_prices_italy_gasoline_self_service_min
      below: 1.75
  action:
    - service: notify.mobile_app
      data:
        title: "Carburante economico nelle vicinanze!"
        message: >
          Benzina a {{ states('sensor.fuel_prices_italy_gasoline_self_service_min') }} EUR/L
          presso {{ state_attr('sensor.fuel_prices_italy_gasoline_self_service_min', 'cheapest_station') }}
          (a {{ state_attr('sensor.fuel_prices_italy_gasoline_self_service_min', 'cheapest_station_distance_km') }} km di distanza)

```

### Report giornaliero dei prezzi a un orario fisso

```yaml
automation:
  alias: "Report giornaliero prezzi carburante"
  trigger:
    - platform: time
      at: "08:30:00"
  action:
    - service: notify.mobile_app
      data:
        title: "Prezzi carburante di oggi"
        message: >
          ⛽ Benzina self: {{ states('sensor.fuel_prices_italy_gasoline_self_service_min') }} – {{ states('sensor.fuel_prices_italy_gasoline_self_service_max') }} EUR/L
          🛢️ Gasolio self: {{ states('sensor.fuel_prices_italy_diesel_self_service_min') }} – {{ states('sensor.fuel_prices_italy_diesel_self_service_max') }} EUR/L
          ({{ state_attr('sensor.fuel_prices_italy_gasoline_self_service_min', 'stations_count') }} stazioni nel raggio)

```

### Notifica quando i prezzi superano un livello di allerta

```yaml
automation:
  alias: "Allerta prezzi carburante alti"
  trigger:
    - platform: numeric_state
      entity_id: sensor.fuel_prices_italy_gasoline_self_service_avg
      above: 2.00
  action:
    - service: notify.mobile_app
      data:
        title: "I prezzi del carburante sono alti"
        message: >
          La media della benzina nella tua zona ha raggiunto i
          {{ states('sensor.fuel_prices_italy_gasoline_self_service_avg') }} EUR/L.

```

---

## Blueprint per automazioni

Con l'integrazione vengono distribuiti tre blueprint pronti all'uso. Clicca un badge per importarlo nella tua installazione, poi crea l'automazione da **Impostazioni → Automazioni e scene → Blueprint**.

| Blueprint | Cosa fa | Importa |
| --- | --- | --- |
| **Prezzo sotto soglia** | Notifica quando un sensore di prezzo scende sotto un valore che scegli tu. Scatta una volta per ogni calo, non a ogni aggiornamento. | [![Importa blueprint](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fnuggetz%2Fha-fuel-prices-ita%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Ffuel_prices_italy%2Fprice_below_threshold.yaml) |
| **Momento giusto per fare rifornimento** | Notifica quando i prezzi scendono di una percentuale che scegli sotto la loro media recente, usando il sensore di trend a 7 giorni. Si adatta al mercato, a differenza di una soglia fissa. | [![Importa blueprint](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fnuggetz%2Fha-fuel-prices-ita%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Ffuel_prices_italy%2Fgood_time_to_refuel.yaml) |
| **Riepilogo stazioni più economiche** | Invia la classifica delle stazioni più convenienti all'orario e nei giorni che scegli. | [![Importa blueprint](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fnuggetz%2Fha-fuel-prices-ita%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Ffuel_prices_italy%2Fcheapest_stations_digest.yaml) |

Tutti e tre accettano l'azione di notifica come parametro, quindi funzionano con `notify.mobile_app_*`, `notify.persistent_notification` o qualsiasi altra azione notify tu abbia.

> **Nota:** i blueprint si importano separatamente dall'integrazione — HACS installa il component, non i blueprint. Richiedono **Home Assistant 2024.10 o superiore** (l'integrazione invece gira ancora su 2024.1). **Momento giusto per fare rifornimento** non fa nulla finché lo storico non ha almeno due giorni di dati.

---

## Stato dello sviluppo

| Traguardo (Milestone) | Descrizione | Stato |
| --- | --- | --- |
| v0.1.0 | Integrazione principale: download CSV, geo-filter, sensori, flusso di configurazione | ✅ Completato |
| v0.1.0 | Conformità HACS, CI/CD, suite di test completa | ✅ Completato |
| v0.2.0 | Centro personalizzabile per voce / monitoraggio multi-zona | ✅ Completato |
| v0.3.0 | Sensore con le 5 stazioni più economiche | ✅ Completato |
| v0.3.0 | Storico e trend prezzi a 7 giorni | ✅ Completato |
| v0.3.0 | Blueprint per le automazioni | ✅ Completato |
| v1.1.0 | Supporto GNL (LNG) | 🔲 Pianificato |

---

## Fonte dei dati

I prezzi sono estratti dal portale open data del **Ministero delle Imprese e del Made in Italy (MIMIT)**, rilasciati sotto licenza [IODL 2.0](https://www.dati.gov.it/iodl/2.0/).

* CSV Prezzi: aggiornato ogni mattina alle **08:00 ora italiana**
* CSV Anagrafica impianti: aggiornato quando cambiano le stazioni attive
* Le coordinate nel registro degli impianti sono fornite volontariamente dai gestori e non sono verificate dal MIMIT. Le stazioni con coordinate mancanti, pari a zero o fuori dal territorio italiano vengono escluse automaticamente.
