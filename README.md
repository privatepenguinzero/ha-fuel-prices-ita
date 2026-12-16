# Fuel Prices Italy

[Italiano](README_IT.md) | English

![ha-fuel-prices](assets/header.png)

> **This is a fork** of [nuggetz/ha-fuel-prices-ita](https://github.com/nuggetz/ha-fuel-prices-ita).
> It adds a station-list dashboard card with brand logos (see [Fuel Stations card](#fuel-stations-card)),
> plus a few options also offered upstream as pull requests: follow a person's position, a search-radius
> slider, a configurable number of cheapest stations, and the station id and price date in the list.
> To use it, add `https://github.com/privatepenguinzero/ha-fuel-prices-ita` as a custom repository
> (type **Integration**) in the Marketplace/HACS instead of the original.

Monitor real-time Italian fuel prices in Home Assistant using official open data from the Ministry of Enterprises and Made in Italy (MIMIT). Zero authentication, zero cost.

[![hacs_badge](https://img.shields.io/badge/HACS-Default-41BDF5.svg)](https://github.com/hacs/default)
[![License: MIT](https://img.shields.io/github/license/nuggetz/ha-fuel-prices-ita)](LICENSE)
[![Release](https://img.shields.io/github/v/release/nuggetz/ha-fuel-prices-ita?display_name=tag)](https://github.com/nuggetz/ha-fuel-prices-ita/releases)
[![Issues](https://img.shields.io/github/issues/nuggetz/ha-fuel-prices-ita)](https://github.com/nuggetz/ha-fuel-prices-ita/issues)
[![Last commit](https://img.shields.io/github/last-commit/nuggetz/ha-fuel-prices-ita)](https://github.com/nuggetz/ha-fuel-prices-ita/commits/main)

[![Open your Home Assistant instance and open a repository inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=nuggetz&repository=ha-fuel-prices-ita&category=integration)
[![Open your Home Assistant instance and start setting up a new integration.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=fuel_prices_italy)

---

## What it does

| Feature | Detail |
| --- | --- |
| Data source | MIMIT open data CSV (daily update at 08:00 IT) |
| API key required | No |
| Geo filtering | Stations within a configurable radius from your HA home location |
| Fuel types | Gasoline, Diesel, LPG, Methane (CNG), HVO, Blue Diesel |
| Modes | Self-service and full service (servito) separately |
| Statistics | Minimum, average, maximum price per fuel type / mode |
| Cheapest stations | Ranked list of the 5 cheapest stations in range, with price and distance |
| Price history | 7-day rolling average and trend, accumulated locally and kept across restarts |
| Blueprints | Three importable automations: threshold alert, refuel timing, daily digest |
| Update interval | Configurable: 1 / 3 / 6 / 12 h (default 6 h) |
| HA minimum | 2024.1 |
| Python minimum | 3.12 |

---

## Installation

### HACS (recommended)

This integration is part of the **HACS default store** — no custom repository needed.

1. Open HACS and search for **Fuel Prices Italy**
2. Click **Download** and restart Home Assistant
3. Go to **Settings → Devices & Services → Add Integration**
4. Search for **Fuel Prices Italy** and follow the setup wizard

Or use the one-click badges above: the first opens the repository directly in your HACS, the second starts the setup wizard.

> **Reconfigure tip:** After setup, go to the integration options to change the search radius, add or remove fuel types, adjust the update interval, toggle full-service prices, or move the search centre to a different address. You can also pick a person or device tracker under **Follow the position of**: the search then follows their position, and the list is refreshed as soon as they move more than 1 km (handy for one entry per driver). The radius is also a **Search radius** number entity (1–50 km), so you can put a slider on a dashboard: changing it re-filters the stations already downloaded, without reloading the integration. **Stations in the cheapest list** sets how many stations the ranking keeps (1–30, default 5).
>
> **Monitoring multiple areas:** Add the integration more than once. Each entry can have its own search centre (an address override, or your HA home location by default), radius and fuel types — handy for watching prices around home and around work at the same time.

### Manual (only if you don't run HACS)

1. Download the latest release from the [Releases page](https://github.com/nuggetz/ha-fuel-prices-ita/releases)
2. Copy `custom_components/fuel_prices_italy/` into your `config/custom_components/` directory
3. Restart Home Assistant
4. Add the integration from **Settings → Devices & Services**

---

## Sensors

The integration creates up to **12 sensors per fuel type**: six price sensors (min / avg / max × self-service / full-service), plus a cheapest-stations ranking, a 7-day average and a 7-day trend for each mode.

Only **gasoline and diesel self-service** are enabled by default, and of the price sensors only min and avg. Everything else can be enabled individually in the entity registry.

### Entity pattern

```text
sensor.fuel_prices_italy_{fuel}_{mode}_{stat}
sensor.fuel_prices_italy_{fuel}_{mode}_cheapest_5
sensor.fuel_prices_italy_{fuel}_{mode}_7_day_average
sensor.fuel_prices_italy_{fuel}_{mode}_7_day_trend
```

Where `{fuel}` = `gasoline | diesel | lpg | methane | hvo | blue_diesel`, `{mode}` = `self_service | full_service`, `{stat}` = `min | avg | max`.

### Cheapest stations and history sensors

These follow the same fuel × mode pattern as the price sensors; the gasoline self-service ones are listed here as an example.

| Entity ID | Unit | Enabled by default | Description |
| --- | --- | --- | --- |
| `sensor.fuel_prices_italy_gasoline_self_service_cheapest_5` | EUR/L | ✅ | Cheapest price in range; the ranked list of stations (5 by default) is in its attributes |
| `sensor.fuel_prices_italy_gasoline_self_service_7_day_average` | EUR/L | ✅ | Mean of the daily area averages collected so far |
| `sensor.fuel_prices_italy_gasoline_self_service_7_day_trend` | % | ✅ | Today's area average vs that mean — negative means cheaper than usual |

### Full price entity list

| Entity ID | Unit | Enabled by default | Description |
| --- | --- | --- | --- |
| `sensor.fuel_prices_italy_gasoline_self_service_min` | EUR/L | ✅ | Cheapest gasoline self-service in radius |
| `sensor.fuel_prices_italy_gasoline_self_service_avg` | EUR/L | ✅ | Average gasoline self-service in radius |
| `sensor.fuel_prices_italy_gasoline_self_service_max` | EUR/L | — | Most expensive gasoline self-service |
| `sensor.fuel_prices_italy_gasoline_full_service_min` | EUR/L | — | Cheapest gasoline full service |
| `sensor.fuel_prices_italy_gasoline_full_service_avg` | EUR/L | — | Average gasoline full service |
| `sensor.fuel_prices_italy_gasoline_full_service_max` | EUR/L | — | Most expensive gasoline full service |
| `sensor.fuel_prices_italy_diesel_self_service_min` | EUR/L | ✅ | Cheapest diesel self-service in radius |
| `sensor.fuel_prices_italy_diesel_self_service_avg` | EUR/L | ✅ | Average diesel self-service in radius |
| `sensor.fuel_prices_italy_diesel_self_service_max` | EUR/L | — | Most expensive diesel self-service |
| `sensor.fuel_prices_italy_diesel_full_service_min` | EUR/L | — | Cheapest diesel full service |
| `sensor.fuel_prices_italy_diesel_full_service_avg` | EUR/L | — | Average diesel full service |
| `sensor.fuel_prices_italy_diesel_full_service_max` | EUR/L | — | Most expensive diesel full service |
| `sensor.fuel_prices_italy_lpg_self_service_min` | EUR/L | — | Cheapest LPG self-service |
| `sensor.fuel_prices_italy_lpg_self_service_avg` | EUR/L | — | Average LPG self-service |
| `sensor.fuel_prices_italy_lpg_self_service_max` | EUR/L | — | Most expensive LPG self-service |
| `sensor.fuel_prices_italy_lpg_full_service_min` | EUR/L | — | Cheapest LPG full service |
| `sensor.fuel_prices_italy_lpg_full_service_avg` | EUR/L | — | Average LPG full service |
| `sensor.fuel_prices_italy_lpg_full_service_max` | EUR/L | — | Most expensive LPG full service |
| `sensor.fuel_prices_italy_methane_self_service_min` | EUR/kg | — | Cheapest CNG self-service |
| `sensor.fuel_prices_italy_methane_self_service_avg` | EUR/kg | — | Average CNG self-service |
| `sensor.fuel_prices_italy_methane_self_service_max` | EUR/kg | — | Most expensive CNG self-service |
| `sensor.fuel_prices_italy_methane_full_service_min` | EUR/kg | — | Cheapest CNG full service |
| `sensor.fuel_prices_italy_methane_full_service_avg` | EUR/kg | — | Average CNG full service |
| `sensor.fuel_prices_italy_methane_full_service_max` | EUR/kg | — | Most expensive CNG full service |
| `sensor.fuel_prices_italy_hvo_self_service_min` | EUR/L | — | Cheapest HVO/biodiesel self-service |
| `sensor.fuel_prices_italy_hvo_self_service_avg` | EUR/L | — | Average HVO/biodiesel self-service |
| `sensor.fuel_prices_italy_hvo_self_service_max` | EUR/L | — | Most expensive HVO/biodiesel self-service |
| `sensor.fuel_prices_italy_hvo_full_service_min` | EUR/L | — | Cheapest HVO/biodiesel full service |
| `sensor.fuel_prices_italy_hvo_full_service_avg` | EUR/L | — | Average HVO/biodiesel full service |
| `sensor.fuel_prices_italy_hvo_full_service_max` | EUR/L | — | Most expensive HVO/biodiesel full service |
| `sensor.fuel_prices_italy_blue_diesel_self_service_min` | EUR/L | — | Cheapest Blue Diesel self-service |
| `sensor.fuel_prices_italy_blue_diesel_self_service_avg` | EUR/L | — | Average Blue Diesel self-service |
| `sensor.fuel_prices_italy_blue_diesel_self_service_max` | EUR/L | — | Most expensive Blue Diesel self-service |
| `sensor.fuel_prices_italy_blue_diesel_full_service_min` | EUR/L | — | Cheapest Blue Diesel full service |
| `sensor.fuel_prices_italy_blue_diesel_full_service_avg` | EUR/L | — | Average Blue Diesel full service |
| `sensor.fuel_prices_italy_blue_diesel_full_service_max` | EUR/L | — | Most expensive Blue Diesel full service |

### Sensor attributes

Every **price sensor** (min / avg / max) exposes these extra attributes:

| Attribute | Type | Description |
| --- | --- | --- |
| `stations_count` | int | Number of stations in radius reporting this fuel type |
| `cheapest_station` | string | Manager / brand of the cheapest station |
| `cheapest_station_address` | string | Full address of the cheapest station |
| `cheapest_station_distance_km` | float | Distance in km to the cheapest station |
| `last_updated` | string | Timestamp of the MIMIT data (`dd/MM/yyyy HH:mm:ss`) |
| `radius_km` | float | Search radius currently in use |

The **cheapest 5** sensor carries the ranking itself:

| Attribute | Type | Description |
| --- | --- | --- |
| `stations` | list | Up to 5 entries (or the number set in the options), cheapest first, each with `id` (MIMIT station id), `name`, `brand`, `address`, `price`, `updated` (when the station reported that price, `dd/MM/yyyy HH:mm:ss`), `distance_km`, `latitude`, `longitude`. Not stored in the recorder history |
| `last_updated` | string | Timestamp of the MIMIT data |
| `radius_km` | float | Search radius currently in use |

A station that sells several products of the same kind (for example "Benzina" and "Benzina 100 ottani") appears **once**, at its cheapest matching price, so a single station cannot fill the whole ranking.

The **7-day average** sensor exposes the window it was computed from:

| Attribute | Type | Description |
| --- | --- | --- |
| `min_7d` / `max_7d` | float | Cheapest and dearest price seen across the window |
| `days_collected` | int | Days of data gathered so far (1–7) |
| `history` | list | One entry per day: `date`, `min`, `avg`, `max` |

The **7-day trend** sensor exposes `today_avg`, `avg_7d` and `days_collected`.

> **How the history works.** MIMIT publishes only the current price — there is no historical endpoint — so the 7-day window is built on your own instance: one snapshot per day, stored in `.storage` so it survives restarts. This means **the history starts empty at install time**: the 7-day sensors stay _unknown_ until a second day has been recorded, and the window is only fully populated after a week. The trend is computed on the area average rather than the minimum, because a single station changing its price would swing the minimum on its own.

---

## Configuration

### Setup options (initial wizard)

| Field | Default | Range | Notes |
| --- | --- | --- | --- |
| Search radius | 5 km | 1 – 50 km | Slider |
| Fuel types | Gasoline, Diesel | All types | Multi-select |
| Centre address | HA home location | Any Italian address | Optional — leave empty to use the HA home location |

> The centre defaults to your HA home location. Fill in the optional **Centre address** field to override it — useful when adding the integration multiple times to monitor different areas. If your HA home location is not configured (latitude/longitude = 0), the address step is required instead. Addresses are resolved via [Nominatim / OpenStreetMap](https://nominatim.openstreetmap.org) — no API key required.

### Options (reconfigure at any time)

| Field | Default | Notes |
| --- | --- | --- |
| Search radius | 5 km | 1 – 50 km slider |
| Fuel types | Gasoline, Diesel | Multi-select; changes take effect on next update |
| Centre address | _(unchanged)_ | Optional; enter an address to move the search centre, leave empty to keep the current one |
| Update interval | 6 h | 1 / 3 / 6 / 12 hours |
| Include full-service prices | On | Toggle to hide all _full_service_ entities |

---

## Fuel Stations card

The integration ships a card and loads it by itself: no resource to add. Add a card, pick
**Fuel Stations** and choose one of the "cheapest" sensors.

![Fuel Stations card](assets/fuel-stations-card.png)

Each row shows the brand logo, price, distance and when the station reported the price ("today 07:12"
or the date). Tapping a station asks which app to open it with: Apple Maps, Google Maps, OpenStreetMap, a
map inside Home Assistant, or the share sheet. On Android it opens your default maps app directly.

```yaml
type: custom:fuel-stations-card
entity: sensor.fuel_prices_italy_gasoline_self_service_cheapest_5
title: Petrol        # optional
max_rows: 10         # optional, default: every station the sensor has
show_date: true      # optional
```

Logos are downloaded the first time a brand shows up near you, from the OpenStreetMap brand index and
Wikidata (the logo on Wikimedia Commons, else the Facebook page picture; a few regional brands by their
website's icon), and kept in `.storage/fuel_prices_italy_logos`. Only those fixed hosts are contacted, and
only PNG, JPEG and WebP images are kept. Brands without a known logo get a pump icon and are tried again
after a week (after an hour if the network was down). Logos are trademarks of their owners; nothing is
bundled with the integration.

## Dashboard card examples

### Markdown card — quick price overview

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

### Markdown card — cheapest 5 stations

```yaml
type: markdown
content: >
  ## ⛽ Cheapest gasoline near you

  {% for s in state_attr('sensor.fuel_prices_italy_gasoline_self_service_cheapest_5', 'stations') %}
  **{{ loop.index }}. {{ s.name }}** — {{ s.price }} €/L ({{ s.distance_km }} km)
  {{ s.address }}
  {% endfor %}

  _7-day trend: {{ states('sensor.fuel_prices_italy_gasoline_self_service_7_day_trend') }}%
  vs an average of {{ states('sensor.fuel_prices_italy_gasoline_self_service_7_day_average') }} €/L_
```

### Statistics card — 7-day price history

```yaml
type: statistics-graph
title: Gasoline, last 7 days
entities:
  - sensor.fuel_prices_italy_gasoline_self_service_min
  - sensor.fuel_prices_italy_gasoline_self_service_7_day_average
days_to_show: 7
stat_types:
  - mean
```

### Entities card — all default sensors

```yaml
type: entities
title: Fuel Prices
entities:
  - entity: sensor.fuel_prices_italy_gasoline_self_service_min
    name: Gasoline min
  - entity: sensor.fuel_prices_italy_gasoline_self_service_avg
    name: Gasoline avg
  - entity: sensor.fuel_prices_italy_diesel_self_service_min
    name: Diesel min
  - entity: sensor.fuel_prices_italy_diesel_self_service_avg
    name: Diesel avg
```

---

## Automation examples

### Alert when gasoline drops below a threshold

```yaml
automation:
  alias: "Gasoline price alert"
  trigger:
    - platform: numeric_state
      entity_id: sensor.fuel_prices_italy_gasoline_self_service_min
      below: 1.75
  action:
    - service: notify.mobile_app
      data:
        title: "Cheap fuel nearby!"
        message: >
          Gasoline at {{ states('sensor.fuel_prices_italy_gasoline_self_service_min') }} EUR/L
          at {{ state_attr('sensor.fuel_prices_italy_gasoline_self_service_min', 'cheapest_station') }}
          ({{ state_attr('sensor.fuel_prices_italy_gasoline_self_service_min', 'cheapest_station_distance_km') }} km away)
```

### Daily price report at a fixed time

```yaml
automation:
  alias: "Daily fuel price report"
  trigger:
    - platform: time
      at: "08:30:00"
  action:
    - service: notify.mobile_app
      data:
        title: "Today's fuel prices"
        message: >
          ⛽ Benzina self: {{ states('sensor.fuel_prices_italy_gasoline_self_service_min') }} – {{ states('sensor.fuel_prices_italy_gasoline_self_service_max') }} EUR/L
          🛢️ Gasolio self: {{ states('sensor.fuel_prices_italy_diesel_self_service_min') }} – {{ states('sensor.fuel_prices_italy_diesel_self_service_max') }} EUR/L
          ({{ state_attr('sensor.fuel_prices_italy_gasoline_self_service_min', 'stations_count') }} stazioni nel raggio)
```

### Notify when prices rise above a warning level

```yaml
automation:
  alias: "Fuel price high warning"
  trigger:
    - platform: numeric_state
      entity_id: sensor.fuel_prices_italy_gasoline_self_service_avg
      above: 2.00
  action:
    - service: notify.mobile_app
      data:
        title: "Fuel prices are high"
        message: >
          Average gasoline in your area reached
          {{ states('sensor.fuel_prices_italy_gasoline_self_service_avg') }} EUR/L.
```

---

## Automation blueprints

Three ready-made blueprints ship with the integration. Click a badge to import it into your instance, then create an automation from it under **Settings → Automations & scenes → Blueprints**.

| Blueprint | What it does | Import |
| --- | --- | --- |
| **Price below threshold** | Notifies when a price sensor crosses below a value you set. Fires once per drop, not on every update. | [![Import blueprint](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fnuggetz%2Fha-fuel-prices-ita%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Ffuel_prices_italy%2Fprice_below_threshold.yaml) |
| **Good time to refuel** | Notifies when prices fall a chosen percentage below their recent average, using the 7-day trend sensor. Adapts as the market moves, unlike a fixed threshold. | [![Import blueprint](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fnuggetz%2Fha-fuel-prices-ita%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Ffuel_prices_italy%2Fgood_time_to_refuel.yaml) |
| **Cheapest stations digest** | Sends the ranked list of cheapest stations at a time and on the days you pick. | [![Import blueprint](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fnuggetz%2Fha-fuel-prices-ita%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Ffuel_prices_italy%2Fcheapest_stations_digest.yaml) |

All three take the notification action as an input, so they work with `notify.mobile_app_*`, `notify.persistent_notification`, or any other notify action you have.

> **Note:** blueprints are imported separately from the integration — HACS installs the component, not the blueprints. They require **Home Assistant 2024.10 or newer** (the integration itself still runs on 2024.1). **Good time to refuel** does nothing until the history has at least two days of data.

---

## Development status

| Milestone | Description | Status |
| --- | --- | --- |
| v0.1.0 | Core integration: CSV download, geo filter, sensors, config flow | ✅ Done |
| v0.1.0 | HACS compliance, CI/CD, full test suite | ✅ Done |
| v0.2.0 | Per-entry centre override / multi-area monitoring | ✅ Done |
| v0.3.0 | Top-5 cheapest stations sensor | ✅ Done |
| v0.3.0 | 7-day rolling price history and trend | ✅ Done |
| v0.3.0 | Automation blueprints | ✅ Done |
| v1.1.0 | LNG (GNL) support | 🔲 Planned |

---

## Data source

Prices are sourced from the **Ministero delle Imprese e del Made in Italy (MIMIT)** open data portal, licensed under [IODL 2.0](https://www.dati.gov.it/iodl/2.0/).

- Price CSV: updated every morning at **08:00 Italian time**
- Station registry CSV: updated when active stations change
- Coordinates in the station registry are provided voluntarily by operators and are not verified by MIMIT. Stations with missing, zero, or out-of-Italy coordinates are automatically excluded.
