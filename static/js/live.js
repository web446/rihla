/* Live data, fetched by the BROWSER from free public services (no key, no account):
 *
 *   1. Weather         Open-Meteo          https://open-meteo.com
 *   2. Exchange rates  ExchangeRate-API    https://open.er-api.com
 *   3. Descriptions    Wikipedia           https://en.wikipedia.org
 *
 * How a page asks for live data: it adds an empty box with data-* attributes,
 *   <div data-weather data-lat="40.18" data-lng="44.50" data-city="Yerevan">
 * and this file fills it. If a service does not answer, the box says so and
 * the rest of the page keeps working.
 *
 * Safety: text from these services is always inserted with textContent (never
 * innerHTML), so it can't inject HTML or scripts into the page.
 */
(function () {
  "use strict";

  // ---------- small helpers ----------
  async function getJSON(url) {
    const response = await fetch(url);
    if (!response.ok) throw new Error("HTTP " + response.status);
    return response.json();
  }

  /** Create an element with a class and text: el("p", "small", "Hello") */
  function el(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined) node.textContent = text;
    return node;
  }

  /** A Date -> "2027-04-16" (the format the APIs use) */
  function isoDate(d) {
    return d.toISOString().slice(0, 10);
  }

  function addDays(d, days) {
    const copy = new Date(d);
    copy.setUTCDate(copy.getUTCDate() + days);
    return copy;
  }

  function dayLabel(text) {   // "2027-04-16" -> "Fri 16 Apr"
    const d = new Date(text + "T12:00:00Z");
    return d.toLocaleDateString("en-GB", { weekday: "short", day: "numeric", month: "short", timeZone: "UTC" });
  }

  // =====================================================================
  // 1. WEATHER (Open-Meteo)
  // =====================================================================
  // Open-Meteo gives a "weather code"; we turn it into an emoji and words.
  const WEATHER = {
    0: ["☀️", "Clear sky"], 1: ["🌤️", "Mainly clear"], 2: ["⛅", "Partly cloudy"], 3: ["☁️", "Cloudy"],
    45: ["🌫️", "Fog"], 48: ["🌫️", "Fog"],
    51: ["🌦️", "Light drizzle"], 53: ["🌦️", "Drizzle"], 55: ["🌦️", "Heavy drizzle"],
    56: ["🌧️", "Freezing drizzle"], 57: ["🌧️", "Freezing drizzle"],
    61: ["🌧️", "Light rain"], 63: ["🌧️", "Rain"], 65: ["🌧️", "Heavy rain"],
    66: ["🌧️", "Freezing rain"], 67: ["🌧️", "Freezing rain"],
    71: ["🌨️", "Light snow"], 73: ["🌨️", "Snow"], 75: ["❄️", "Heavy snow"], 77: ["🌨️", "Snow grains"],
    80: ["🌦️", "Showers"], 81: ["🌦️", "Showers"], 82: ["⛈️", "Violent showers"],
    85: ["🌨️", "Snow showers"], 86: ["🌨️", "Snow showers"],
    95: ["⛈️", "Thunderstorm"], 96: ["⛈️", "Thunderstorm, hail"], 99: ["⛈️", "Thunderstorm, hail"],
  };
  function describe(code) {
    return WEATHER[code] || ["🌡️", "—"];
  }

  /** One small card per day: "Fri 16 Apr ☀️ 24° / 15°" */
  function dayCards(daily) {
    const row = el("div", "weather-days");
    daily.time.forEach(function (day, i) {
      const [icon, words] = describe(daily.weather_code ? daily.weather_code[i] : null);
      const card = el("div", "weather-day");
      card.title = words;
      card.append(el("span", "wd-date", dayLabel(day)),
                  el("span", "wd-icon", daily.weather_code ? icon : "🌡️"),
                  el("span", "wd-temp", Math.round(daily.temperature_2m_max[i]) + "° / " +
                                        Math.round(daily.temperature_2m_min[i]) + "°"));
      row.append(card);
    });
    return row;
  }

  async function loadWeather(box) {
    const body = box.querySelector(".live-body");
    const lat = box.dataset.lat, lng = box.dataset.lng;
    const base = "latitude=" + lat + "&longitude=" + lng + "&timezone=auto";
    const daily = "&daily=weather_code,temperature_2m_max,temperature_2m_min";
    const title = box.querySelector(".live-title");
    try {
      body.replaceChildren();
      const today = new Date();
      const start = box.dataset.start ? new Date(box.dataset.start + "T00:00:00Z") : null;
      const end = box.dataset.end ? new Date(box.dataset.end + "T00:00:00Z") : null;
      const daysAway = start ? (start - today) / 86400000 : null;

      if (!start) {
        // Country page: weather right now + the next 7 days
        const data = await getJSON("https://api.open-meteo.com/v1/forecast?" + base + daily +
                                   "&current=temperature_2m,weather_code,wind_speed_10m&forecast_days=7");
        const [icon, words] = describe(data.current.weather_code);
        const now = el("div", "weather-now");
        now.append(el("span", "wn-icon", icon), el("span", "wn-temp", Math.round(data.current.temperature_2m) + "°C"),
                   el("span", "wn-words", words + " · wind " + Math.round(data.current.wind_speed_10m) + " km/h"));
        body.append(now, dayCards(data.daily));
      } else if (daysAway <= 14 && end >= addDays(today, -1)) {
        // The trip starts within 2 weeks (or is happening): a real forecast for the trip days
        const from = start > today ? start : today;
        const to = end < addDays(today, 15) ? end : addDays(today, 15);
        const data = await getJSON("https://api.open-meteo.com/v1/forecast?" + base + daily +
                                   "&start_date=" + isoDate(from) + "&end_date=" + isoDate(to));
        title.textContent = "Forecast for your trip · " + box.dataset.city;
        body.append(dayCards(data.daily));
      } else {
        // Too far away for a forecast (or already over): the same dates LAST YEAR, from the archive
        const lastYear = function (d) { const c = new Date(d); c.setUTCFullYear(c.getUTCFullYear() - 1); return c; };
        const from = daysAway > 0 ? lastYear(start) : start;
        const to = daysAway > 0 ? lastYear(end) : end;
        const data = await getJSON("https://archive-api.open-meteo.com/v1/archive?" + base + daily +
                                   "&start_date=" + isoDate(from) + "&end_date=" + isoDate(to));
        title.textContent = (daysAway > 0 ? "Typical weather · same dates last year · " : "Weather during your trip · ")
                            + box.dataset.city;
        body.append(dayCards(data.daily));
        if (daysAway > 0) body.append(el("p", "small text-muted mb-0 mt-2",
          "A real forecast appears here 2 weeks before you leave."));
      }
    } catch (error) {
      body.replaceChildren(el("p", "small text-muted mb-0", "The weather is not available right now."));
    }
  }

  // =====================================================================
  // 2. EXCHANGE RATES (open.er-api.com, updated once a day)
  // =====================================================================
  let ratesPromise = null;
  function loadRates() {
    // Ask only once per page, even if several boxes need the rates
    if (!ratesPromise) ratesPromise = getJSON("https://open.er-api.com/v6/latest/USD");
    return ratesPromise;
  }

  /** 1234.5, "TRY" -> "TRY 1,235"   (no decimals for big currencies like LBP) */
  function formatMoney(amount, code) {
    const decimals = code === "USD" || Math.abs(amount) < 100 ? 2 : 0;
    return new Intl.NumberFormat("en-US", { style: "currency", currency: code, currencyDisplay: "code",
                                            maximumFractionDigits: decimals, minimumFractionDigits: 0 })
      .format(amount).replace(/ /g, " ");
  }

  async function loadMoney(box) {
    const code = box.dataset.code;           // e.g. "TRY"
    const body = box.querySelector(".live-body");
    try {
      const data = await loadRates();
      const local = data.rates[code], lbp = data.rates.LBP;
      if (!local) throw new Error("unknown currency");
      body.replaceChildren(
        el("p", "rate-line", "1 USD = " + formatMoney(local, code)),
        el("p", "rate-line", "1 USD = " + formatMoney(lbp, "LBP")),
      );

      // Converter: type dollars, see local money and Lebanese pounds
      const converter = box.querySelector(".converter");
      if (converter) {
        converter.hidden = false;
        const input = converter.querySelector("input");
        const output = converter.querySelector("output");
        const update = function () {
          const usd = parseFloat(input.value);
          output.textContent = isNaN(usd) ? "—"
            : formatMoney(usd * local, code) + "  ·  " + formatMoney(usd * lbp, "LBP");
        };
        input.addEventListener("input", update);
        update();
      }

      // "Show prices in": rewrites every element that has data-cents on the page
      const select = box.querySelector("[data-price-currency]");
      if (select) {
        select.hidden = false;
        select.closest("label").hidden = false;
        const rates = { USD: 1, LOCAL: local, LBP: lbp };
        select.addEventListener("change", function () {
          const chosen = select.value;                 // USD, LOCAL or LBP
          const shownCode = chosen === "LOCAL" ? code : chosen;
          document.querySelectorAll("[data-cents]").forEach(function (price) {
            if (!price.dataset.usdText) price.dataset.usdText = price.textContent;   // remember "$27.00"
            if (chosen === "USD") {
              price.textContent = price.dataset.usdText;
              price.removeAttribute("title");
            } else {
              const dollars = Number(price.dataset.cents) / 100;
              price.textContent = Number(price.dataset.cents) === 0 ? price.dataset.usdText
                : "≈ " + formatMoney(dollars * rates[chosen], shownCode);
              price.title = price.dataset.usdText + " at today's rate";
            }
          });
        });
      }
      // The free service asks to be credited with a link: "Rates By Exchange Rate API"
      const updated = new Date(data.time_last_update_unix * 1000);
      const source = box.querySelector(".live-source");
      const credit = el("a", null, "Rates By Exchange Rate API");
      credit.href = "https://www.exchangerate-api.com";
      credit.target = "_blank";
      credit.rel = "noopener";
      source.replaceChildren(
        document.createTextNode("Rates of " + updated.toLocaleDateString("en-GB",
          { day: "numeric", month: "short", year: "numeric" }) + " · "),
        credit, document.createTextNode(" · You always pay in US dollars."));
    } catch (error) {
      body.replaceChildren(el("p", "small text-muted mb-0", "Exchange rates are not available right now."));
    }
  }

  // =====================================================================
  // 3. WIKIPEDIA DESCRIPTIONS
  // =====================================================================
  /** First sentences of the article, cut near `maxLength` characters at the end of a sentence. */
  function shorten(text, maxLength) {
    if (text.length <= maxLength) return text;
    const cut = text.slice(0, maxLength);
    const lastStop = cut.lastIndexOf(". ");
    return (lastStop > 100 ? cut.slice(0, lastStop + 1) : cut + "…");
  }

  async function fillWiki(box, title, maxLength) {
    box.replaceChildren(el("p", "small text-muted mb-0", "Loading from Wikipedia…"));
    try {
      const data = await getJSON("https://en.wikipedia.org/api/rest_v1/page/summary/" +
                                 encodeURIComponent(title.replace(/ /g, "_")));
      const link = el("a", null, "Read the full article on Wikipedia ↗");
      const url = data.content_urls && data.content_urls.desktop.page;
      link.href = url && url.startsWith("https://en.wikipedia.org/") ? url : "https://en.wikipedia.org/";
      link.target = "_blank";
      link.rel = "noopener";
      const source = el("p", "wiki-source");
      source.append(link, document.createTextNode(" · text CC BY-SA 4.0"));
      box.replaceChildren(el("p", "wiki-text", shorten(data.extract || "", maxLength)), source);
    } catch (error) {
      box.replaceChildren(el("p", "small text-muted mb-0", "Wikipedia is not available right now."));
    }
  }

  // =====================================================================
  // Start: find the boxes on this page and fill them
  // =====================================================================
  document.querySelectorAll("[data-weather]").forEach(loadWeather);
  document.querySelectorAll("[data-money]").forEach(loadMoney);

  // Country overview: loaded straight away
  document.querySelectorAll("[data-wiki-auto]").forEach(function (box) {
    fillWiki(box, box.dataset.wikiAuto, 650);
  });

  // Monument "Read more" buttons: loaded only when clicked (saves requests)
  document.querySelectorAll("[data-wiki-more]").forEach(function (button) {
    const target = document.getElementById(button.getAttribute("aria-controls"));
    button.addEventListener("click", function () {
      const open = button.getAttribute("aria-expanded") === "true";
      button.setAttribute("aria-expanded", String(!open));
      button.textContent = open ? "📖 Read more" : "📖 Show less";
      target.hidden = open;
      if (!open && !target.dataset.loaded) {
        target.dataset.loaded = "yes";
        fillWiki(target, button.dataset.wikiMore, 450);
      }
    });
  });
})();
