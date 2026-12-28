/**
 * Whether the map is by the sea, where "No lakes in this view" says nothing
 * worth reading (the product owner, 2026-12-27, at Oceanside's harbor).
 */

/** Cells of 0.01° (about 1 km) that hold sea shore, by row: the row's first
 * cell, then the step to each next one (backend data_import/sea_shore.py). */
export interface SeaShore {
  rows: Record<string, number[]>;
}

const CELLS_PER_DEGREE = 100;
const KM_PER_DEGREE = 111.2;
/** This near the shore counts as by the sea. */
export const BY_SEA_KM = 3;

// ~70 KB gzipped, fetched only when a view turns out to have no lakes.
let shoreFile: Promise<SeaShore> | null = null;
export function loadSeaShore(): Promise<SeaShore> {
  shoreFile ??= fetch("/geo/sea-shore.json")
    .then((r) => {
      if (!r.ok) throw new Error(`sea-shore.json: ${r.status}`);
      return r.json() as Promise<SeaShore>;
    })
    .catch((e: unknown) => {
      shoreFile = null; // let a later call retry
      throw e;
    });
  return shoreFile;
}

/** Longitudes run west of -180 inside Alaska's view (usStates.displayLongitude). */
const real = (lng: number) => (lng < -180 ? lng + 360 : lng);

/**
 * The sea's shore is within BY_SEA_KM of the view's middle or, given the
 * view's box ("west,south,east,north"), anywhere in it.
 */
export function shoreNear(shore: SeaShore, [lat, lng]: [number, number], bbox: string | null = null): boolean {
  const [west, south, east, north] = bbox ? bbox.split(",").map(Number) : [lng, lat, lng, lat];
  const kmPerLng = KM_PER_DEGREE * Math.max(0.01, Math.cos((lat * Math.PI) / 180));
  const dLat = BY_SEA_KM / KM_PER_DEGREE;
  const x = real(lng);
  const shift = x - lng;
  const first = Math.floor(Math.min(south, lat - dLat) * CELLS_PER_DEGREE);
  const last = Math.floor(Math.max(north, lat + dLat) * CELLS_PER_DEGREE);
  for (let row = first; row <= last; row += 1) {
    let col = 0;
    for (const step of shore.rows[row] ?? []) {
      col += step;
      const cellLat = (row + 0.5) / CELLS_PER_DEGREE;
      const cellLng = (col + 0.5) / CELLS_PER_DEGREE;
      if (cellLat >= south && cellLat <= north && cellLng >= west + shift && cellLng <= east + shift) return true;
      if (Math.hypot((cellLat - lat) * KM_PER_DEGREE, (cellLng - x) * kmPerLng) <= BY_SEA_KM) return true;
    }
  }
  return false;
}
