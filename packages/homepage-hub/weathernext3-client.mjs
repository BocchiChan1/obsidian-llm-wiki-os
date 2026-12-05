/**
 * WeatherNext 3 Free Weather Client (Standalone Zero-Dependency ESM)
 *
 * Provider Fallback Chain (Zero API keys required):
 *   1. Google DeepMind WeatherNext 3 Ensemble Mean (WN3) via Open-Meteo Ensemble API
 *   2. Google DeepMind WeatherNext 2 Ensemble Mean (WN2) via Open-Meteo Ensemble API
 *   3. Standard Open-Meteo Forecast API (OM)
 *
 * Companion Free Endpoints:
 *   - Air Quality: air-quality-api.open-meteo.com (PM2.5 / PM10 + 4-tier AQI grade)
 *   - Geocoding:   geocoding-api.open-meteo.com (multilingual city search)
 *
 * Compatible with Node.js 18+ global `fetch` and Obsidian `requestUrl` via `requestJson`.
 */

export const DEFAULT_WORLD_CITIES = Object.freeze([
  { id: "seoul", name: "Seoul", country: "KR", lat: 37.5665, lon: 126.9780 },
  { id: "tokyo", name: "Tokyo", country: "JP", lat: 35.6762, lon: 139.6503 },
  { id: "new-york", name: "New York", country: "US", lat: 40.7128, lon: -74.0060 },
  { id: "london", name: "London", country: "GB", lat: 51.5072, lon: -0.1276 },
  { id: "paris", name: "Paris", country: "FR", lat: 48.8566, lon: 2.3522 },
  { id: "sydney", name: "Sydney", country: "AU", lat: -33.8688, lon: 151.2093 },
  { id: "singapore", name: "Singapore", country: "SG", lat: 1.3521, lon: 103.8198 },
  { id: "berlin", name: "Berlin", country: "DE", lat: 52.5200, lon: 13.4050 },
  { id: "zurich", name: "Zurich", country: "CH", lat: 47.3769, lon: 8.5417 },
  { id: "san-francisco", name: "San Francisco", country: "US", lat: 37.7749, lon: -122.4194 },
]);

export const WEATHER_FALLBACK_CHAIN = Object.freeze([
  {
    tag: "WN3",
    label: "Google DeepMind WeatherNext 3 Ensemble Mean",
    model: "google_weathernext3_ensemble_mean",
    endpoint: "https://ensemble-api.open-meteo.com/v1/ensemble",
  },
  {
    tag: "WN2",
    label: "Google DeepMind WeatherNext 2 Ensemble Mean",
    model: "google_weathernext2_ensemble_mean",
    endpoint: "https://ensemble-api.open-meteo.com/v1/ensemble",
  },
  {
    tag: "OM",
    label: "Open-Meteo Forecast Fallback",
    model: null,
    endpoint: "https://api.open-meteo.com/v1/forecast",
  },
]);

/**
 * Build ordered WN3 -> WN2 -> OM forecast URLs for a given coordinate.
 * @param {number} lat
 * @param {number} lon
 */
export function buildWeatherNextUrls(lat, lon) {
  const hourly = "temperature_2m,precipitation_probability,precipitation,weather_code,wind_speed_10m";
  const daily = "weather_code,temperature_2m_max,temperature_2m_min,precipitation_sum";
  return WEATHER_FALLBACK_CHAIN.map((spec) => {
    const params = new URLSearchParams({
      latitude: String(lat),
      longitude: String(lon),
      hourly,
      daily,
      timezone: "auto",
      forecast_days: "5",
    });
    if (spec.model) {
      params.set("models", spec.model);
    }
    return { ...spec, url: `${spec.endpoint}?${params.toString()}` };
  });
}

/**
 * Build Open-Meteo Air Quality URL (PM2.5 & PM10).
 */
export function buildAirQualityUrl(lat, lon) {
  const params = new URLSearchParams({
    latitude: String(lat),
    longitude: String(lon),
    current: "pm2_5,pm10",
    timezone: "auto",
  });
  return `https://air-quality-api.open-meteo.com/v1/air-quality?${params.toString()}`;
}

/**
 * Build Open-Meteo Geocoding URL for city search.
 */
export function buildGeocodingUrl(query, language = "en", count = 6) {
  const params = new URLSearchParams({
    name: String(query || "").trim(),
    count: String(count),
    language,
    format: "json",
  });
  return `https://geocoding-api.open-meteo.com/v1/search?${params.toString()}`;
}

/**
 * Classify PM2.5 / PM10 into 4 standard grades (Good / Moderate / Unhealthy / Very Unhealthy).
 */
export function classifyAirQuality(pm25, pm10) {
  const score25 = pm25 == null ? 0 : pm25 <= 15 ? 1 : pm25 <= 35 ? 2 : pm25 <= 75 ? 3 : 4;
  const score10 = pm10 == null ? 0 : pm10 <= 30 ? 1 : pm10 <= 80 ? 2 : pm10 <= 150 ? 3 : 4;
  const level = Math.max(score25, score10);
  const labels = ["Unknown", "Good", "Moderate", "Unhealthy", "Very Unhealthy"];
  const classes = ["is-unknown", "is-good", "is-moderate", "is-unhealthy", "is-unhealthy"];
  return {
    level,
    label: labels[level] || "Unknown",
    cssClass: classes[level] || "is-unknown",
    pm25: pm25 ?? null,
    pm10: pm10 ?? null,
  };
}

/**
 * Slice hourly forecast accurately using `utc_offset_seconds` so remote cities align to local wall-clock time.
 */
export function sliceLocalHourlyForecast(hourly, utcOffsetSeconds = 0, nowMs = Date.now(), hours = 8) {
  const times = Array.isArray(hourly?.time) ? hourly.time : [];
  if (times.length === 0) {
    return { localIsoHour: "", currentIndex: -1, slices: [] };
  }
  const shifted = new Date(nowMs + utcOffsetSeconds * 1000);
  const yyyy = shifted.getUTCFullYear();
  const mm = String(shifted.getUTCMonth() + 1).padStart(2, "0");
  const dd = String(shifted.getUTCDate()).padStart(2, "0");
  const hh = String(shifted.getUTCHours()).padStart(2, "0");
  const localIsoHour = `${yyyy}-${mm}-${dd}T${hh}:00`;

  let idx = times.findIndex((t) => t >= localIsoHour);
  if (idx < 0) idx = 0;

  const slices = [];
  for (let i = idx; i < Math.min(idx + hours, times.length); i++) {
    slices.push({
      time: times[i],
      tempC: hourly.temperature_2m?.[i] ?? null,
      precipProb: hourly.precipitation_probability?.[i] ?? null,
      precipMm: hourly.precipitation?.[i] ?? null,
      weatherCode: hourly.weather_code?.[i] ?? null,
      windKmh: hourly.wind_speed_10m?.[i] ?? null,
    });
  }
  return { localIsoHour, currentIndex: idx, slices };
}

async function defaultRequestJson(url) {
  const res = await fetch(url, { headers: { Accept: "application/json" } });
  if (!res.ok) {
    throw new Error(`HTTP ${res.status} for ${url}`);
  }
  return res.json();
}

/**
 * Create a WeatherNext 3 client with 20-minute SWR LRU caching (max 14 cities).
 */
export function createWeatherNextClient(options = {}) {
  const requestJson = options.requestJson || defaultRequestJson;
  const ttlMs = (options.ttlMinutes ?? 20) * 60 * 1000;
  const maxEntries = options.maxEntries ?? 14;
  const cities = options.cities || DEFAULT_WORLD_CITIES;
  const cache = new Map();

  function putCache(key, value) {
    if (cache.has(key)) cache.delete(key);
    cache.set(key, { value, updatedAt: Date.now() });
    while (cache.size > maxEntries) {
      const oldestKey = cache.keys().next().value;
      cache.delete(oldestKey);
    }
  }

  async function fetchCityWeatherLive(city) {
    const candidates = buildWeatherNextUrls(city.lat, city.lon);
    let forecast = null;
    let chosen = null;
    let lastError = null;

    for (const candidate of candidates) {
      try {
        const data = await requestJson(candidate.url);
        if (data && data.hourly && Array.isArray(data.hourly.time) && data.hourly.time.length > 0) {
          forecast = data;
          chosen = candidate;
          break;
        }
      } catch (err) {
        lastError = err;
      }
    }

    if (!forecast || !chosen) {
      throw lastError || new Error(`All weather providers failed for ${city.name}`);
    }

    let airQuality = classifyAirQuality(null, null);
    try {
      const aq = await requestJson(buildAirQualityUrl(city.lat, city.lon));
      airQuality = classifyAirQuality(aq?.current?.pm2_5 ?? null, aq?.current?.pm10 ?? null);
    } catch {
      // Keep graceful unknown AQI if air-quality endpoint is temporarily unreachable.
    }

    const utcOffsetSeconds = Number(forecast.utc_offset_seconds || 0);
    const sliced = sliceLocalHourlyForecast(forecast.hourly, utcOffsetSeconds);
    const current = sliced.slices[0] || null;

    return {
      city,
      modelTag: chosen.tag,
      modelLabel: chosen.label,
      utcOffsetSeconds,
      localIsoHour: sliced.localIsoHour,
      current,
      hourly: sliced.slices,
      daily: forecast.daily || null,
      airQuality,
      fetchedAt: new Date().toISOString(),
    };
  }

  async function getCityWeather(cityOrId, { forceRefresh = false } = {}) {
    const city =
      typeof cityOrId === "string"
        ? cities.find((c) => c.id === cityOrId || c.name.toLowerCase() === cityOrId.toLowerCase())
        : cityOrId;
    if (!city) {
      throw new Error(`Unknown city: ${String(cityOrId)}`);
    }
    const key = city.id || `${city.lat},${city.lon}`;
    const entry = cache.get(key);
    const isFresh = entry && Date.now() - entry.updatedAt < ttlMs;

    if (!forceRefresh && isFresh) {
      return { ...entry.value, cacheHit: true };
    }

    const fresh = await fetchCityWeatherLive(city);
    putCache(key, fresh);
    return { ...fresh, cacheHit: false };
  }

  async function searchCities(query, language = "en") {
    if (!query || !String(query).trim()) return [];
    const res = await requestJson(buildGeocodingUrl(query, language));
    const results = Array.isArray(res?.results) ? res.results : [];
    return results.map((r) => ({
      id: `${String(r.name).toLowerCase().replace(/[^a-z0-9]+/g, "-")}-${r.country_code || "xx"}`.toLowerCase(),
      name: r.name,
      country: r.country_code || "",
      admin1: r.admin1 || "",
      lat: r.latitude,
      lon: r.longitude,
    }));
  }

  return { getCityWeather, searchCities, cache };
}
