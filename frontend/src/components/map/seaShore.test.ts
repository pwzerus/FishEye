import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

import { type SeaShore, shoreNear } from "./seaShore";
import { type StatesFile, stateHolding } from "./usStates";

const geo = (name: string) => JSON.parse(readFileSync(join(__dirname, "../../../public/geo", name), "utf8"));
const shore = geo("sea-shore.json") as SeaShore;
const states = geo("us-states.json") as StatesFile;

describe("shoreNear", () => {
  it.each<[string, number, number]>([
    ["Oceanside harbor", 33.2075, -117.3915],
    ["Key West", 24.5551, -81.78],
    ["Galveston", 29.29, -94.79],
    ["Outer Banks", 35.25, -75.53],
    ["Boston", 42.358, -71.05],
    ["Seattle", 47.6, -122.34],
    ["Waikiki", 21.276, -157.827],
    ["Homer, Alaska", 59.6, -151.41],
  ])("knows %s is by the sea", (_, lat, lng) => {
    expect(shoreNear(shore, [lat, lng])).toBe(true);
  });

  it.each<[string, number, number]>([
    ["Escondido, 20 km inland", 33.12, -117.08],
    ["Orlando", 28.54, -81.38],
    ["Clewiston, on Lake Okeechobee", 26.756, -80.92],
    ["Chicago", 41.88, -87.61],
    ["Buffalo", 42.88, -78.88],
    ["Plattsburgh, on Lake Champlain", 44.7, -73.45],
    ["Laredo, on the Rio Grande", 27.5, -99.507],
    ["San Ysidro, on the Mexican border", 32.55, -117.04],
  ])("knows %s is not", (_, lat, lng) => {
    expect(shoreNear(shore, [lat, lng])).toBe(false);
  });

  it("counts shore anywhere in the view's box when given one", () => {
    // Vista, 11 km from the beach, with the beach in the view's corner.
    const vista: [number, number] = [33.2, -117.24];
    expect(shoreNear(shore, vista)).toBe(false);
    expect(shoreNear(shore, vista, "-117.27,33.17,-117.21,33.23")).toBe(false);
    expect(shoreNear(shore, vista, "-117.42,33.1,-117.06,33.3")).toBe(true);
  });

  it("finds the Aleutians on either side of the date line", () => {
    const attu: [number, number] = [52.83, 173.17];
    expect(shoreNear(shore, attu)).toBe(true);
    expect(shoreNear(shore, [attu[0], attu[1] - 360])).toBe(true);
  });
});

describe("stateHolding", () => {
  it("holds a town but not the open sea", () => {
    expect(stateHolding(states, 33.2, -117.24)).toBe("CA");
    expect(stateHolding(states, 33.1, -117.6)).toBeNull();
  });
});
