import { test } from "node:test";
import assert from "node:assert/strict";
import { rows, when, mapLinks, lang, t, STRINGS, formSchema, normalizeConfig }
  from "../custom_components/fuel_prices_italy/frontend/fuel-stations-card.js";

const st = (stations) => ({ attributes: { stations } });
const A = { name: "ENI SPA (Agip Eni)", brand: "Agip Eni", price: 1.789, distance_km: 0.5, latitude: 41.9, longitude: 12.48, updated: "16/12/2026 08:51:00", logo: "/fuel_prices_italy/logos/agip-eni.png" };
const B = { name: "Mario Rossi", brand: "", price: 1.809, distance_km: 2.7, latitude: 41.92, longitude: 12.5, updated: "11/12/2026 19:00:00", logo: null };

test("rows: stations as they come, cut to max", () => {
  assert.equal(rows(st([A, B])).length, 2);
  assert.equal(rows(st([A, B]), 1).length, 1);
  assert.equal(rows(st([A, B]))[1].title, "Mario Rossi"); // no brand -> station name
  assert.equal(rows(st([A, B]))[0].title, "Agip Eni");
});

test("rows: entity missing or without stations gives an empty list", () => {
  assert.deepEqual(rows(undefined), []);
  assert.deepEqual(rows({ attributes: {} }), []);
  assert.deepEqual(rows({ attributes: { stations: "x" } }), []);
});

test("when: today shows the time, other days the date", () => {
  const now = new Date(2026, 11, 16, 12, 0);
  assert.equal(when("16/12/2026 08:51:00", now, "en"), "today 08:51");
  assert.equal(when("16/12/2026 08:51:00", now, "it"), "oggi 08:51");
  assert.equal(when("11/12/2026 19:00:00", now, "en"), "11/12");
  assert.equal(when(undefined, now, "en"), "");
});

test("map links point at the station", () => {
  const L = mapLinks(A);
  assert.match(L.apple, /daddr=41\.9,12\.48/);
  assert.match(L.google, /destination=41\.9,12\.48/);
  assert.match(L.osm, /41\.9%2C12\.48/);
  assert.match(L.geo, /^geo:41\.9,12\.48\?q=41\.9,12\.48\(Agip%20Eni\)$/);
});

test("language and translations", () => {
  assert.equal(lang({ locale: { language: "it" } }), "it");
  assert.equal(lang({ language: "fr" }), "en");
  assert.deepEqual(Object.keys(STRINGS.en).sort(), Object.keys(STRINGS.it).sort());
  assert.equal(t("it", "open_with"), "Apri con");
});

test("config: entity required, empty fields dropped", () => {
  assert.throws(() => normalizeConfig({}), /entity/);
  assert.deepEqual(normalizeConfig({ entity: "sensor.x", title: "", max_rows: null }), { entity: "sensor.x", show_date: true });
});

test("editor form: entity limited to this integration's sensors", () => {
  const s = formSchema("en");
  assert.deepEqual(s.map((f) => f.name), ["entity", "title", "max_rows", "show_date"]);
  assert.deepEqual(s[0].selector.entity, { domain: "sensor", integration: "fuel_prices_italy" });
  assert.equal(s[0].required, true);
});
