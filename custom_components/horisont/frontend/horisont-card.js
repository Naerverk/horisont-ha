// horisont. card: the horizon with today's sun, and the numbers under it.
// Everything is calculated by the integration. This file only draws.

const NO = {
  until: 'Sol til', comes: 'Sola kommer', back: 'Sola er tilbake', tomorrow: 'i morgen', always: 'Sol hele døgnet', never: 'Ingen sol her',
  left: 'igjen', behind: 'Bak horisonten nå', night: 'Sola er nede', gone: 'Sola er borte i', days: 'dager',
  today: 'Sol i dag', change: 'Fra i går', over: 'Over horisonten', under: 'Under horisonten', none: 'Ingen', same: 'Likt',
  h: 't', min: 'min', dirs: ['Nord', 'Nordøst', 'Øst', 'Sørøst', 'Sør', 'Sørvest', 'Vest', 'Nordvest'],
  missing: 'Finner ikke stedet. Velg «Direkte sol» fra horisont. i kortet.', loading: 'Henter horisonten',
  entity: 'Sted', name: 'Navn (valgfritt)', peaks: 'Toppnavn', above: 'moh.', about: 'Horisonten med dagens solbane, og når sola kommer og går.',
};
const EN = {
  until: 'Sun until', comes: 'Sun at', back: 'Sun returns', tomorrow: 'tomorrow', always: 'Sun all day', never: 'No sun here',
  left: 'left', behind: 'Behind the horizon now', night: 'The sun is down', gone: 'No sun for', days: 'days',
  today: 'Sun today', change: 'Since yesterday', over: 'Above the horizon', under: 'Below the horizon', none: 'None', same: 'Same',
  h: 'h', min: 'min', dirs: ['North', 'Northeast', 'East', 'Southeast', 'South', 'Southwest', 'West', 'Northwest'],
  missing: 'Place not found. Choose “Direct sun” from horisont. in the card.', loading: 'Loading the horizon',
  entity: 'Place', name: 'Name (optional)', peaks: 'Names of peaks', above: 'm', about: 'The horizon with today’s sun, and when the sun comes and goes.',
};
const norwegian = lang => /^(nb|nn|no)/.test(lang || '');
const words = lang => (norwegian(lang) ? NO : EN);

// Same sky as horisont.naerverk.no: sun altitude, sky top, sky low, far ground, near ground.
const SKY = [
  [-18, '0a1330', '34467a', '25345f', '15171b'],
  [-7, '152453', '565a92', '2b3565', '161920'],
  [-2, '2a4585', 'd98a78', '4b4a75', '191c22'],
  [2, '3566a6', 'ffc487', '6d6a8c', '1c2126'],
  [10, '2e76bb', 'c5def0', '6c8fb0', '1d262b'],
  [50, '2168b0', 'b4dbf2', '6f9cbd', '1e292d'],
].map(([a, ...c]) => [a, ...c.map(h => [0, 2, 4].map(i => parseInt(h.slice(i, i + 2), 16)))]);
const mix = (a, b, t) => a.map((v, i) => v + (b[i] - v) * t);
const css = c => `rgb(${c.map(Math.round).join(' ')})`;
function palette(alt) {
  let i = 0;
  while (i < SKY.length - 2 && alt > SKY[i + 1][0]) i++;
  const [a, b] = [SKY[i], SKY[i + 1]], t = Math.min(1, Math.max(0, (alt - a[0]) / (b[0] - a[0])));
  const [top, low, far, near] = [1, 2, 3, 4].map(k => mix(a[k], b[k], t));
  return { top: css(top), low: css(low), ridge: css(mix(near, far, 0.45)), near: css(near) };
}

const HEAD = 104; // room for the text above the highest the sun gets
const FOOT = 34; // room for the directions
const SKY_HEIGHT = 142;
const STRETCH = 1.5; // height per degree against width per degree, as on the website
const wrap = d => ((d + 540) % 360) - 180;
const esc = s => String(s).replace(/[&<>"]/g, c => `&#${c.charCodeAt(0)};`);

const FONT = '500 11.5px Roboto,system-ui,sans-serif';
let pen;
const wide = text => { pen ??= document.createElement('canvas').getContext('2d'); pen.font = FONT; return pen.measureText(text).width + 12; };
/** Tell if a label or its stem comes within r of a point. */
const covers = (o, a, b, r) => {
  const u = (a - b) * Math.SQRT1_2, v = (a + b) * Math.SQRT1_2;
  return Math.hypot(u - Math.min(o.u + o.len, Math.max(o.u, u)), Math.max(0, Math.abs(v - o.v) - 9)) < r || (Math.abs(a - o.x) < r && b > o.base && b < o.y);
};
/** Names of peaks at 45 degrees with the elevation behind, as on the website. The most important get room first. */
function labels(peaks, width, place, sun, unit) {
  const q = Math.SQRT1_2, half = 9, shown = [];
  let out = '';
  for (const p of peaks) {
    const [x, y] = place(p);
    if (x < 12) continue;
    // Near the edge the elevation is written shorter.
    const text = [`${p.name} (${p.elevation} ${unit})`, `${p.name} ${p.elevation} m`, p.name].find(t => x + (wide(t) + half) * q <= width);
    if (!text) continue;
    const len = wide(text);
    for (let row = 0; row < 3; row++) {
      const base = y - 14 - row * 22;
      if (base - (len + half) * q < HEAD - 14) break;
      // Turned 45 degrees the labels become ordinary rectangles.
      const u = (x - base) * q, v = (x + base) * q;
      const cuts = (a, b) => { const t = (a.x - b.x) / q; return t > -half && t < b.len + half && b.base - (a.x - b.x) > a.base - half * 1.5 && b.base - (a.x - b.x) < a.y; };
      const me = { x, y, base, len, u, v };
      if (shown.some(o => (Math.abs(o.v - v) < half * 2 + 2 && u < o.u + o.len + 5 && o.u < u + len + 5) || cuts(me, o) || cuts(o, me))) continue;
      if (sun && covers(me, sun[0], sun[1], 12)) continue;
      shown.push(me);
      const s = n => n.toFixed(1);
      out += `<path d="M${s(x)} ${s(base)}V${s(y)}"/><g transform="translate(${s(x)} ${s(base)}) rotate(-45)"><rect y="${-half}" width="${s(len)}" height="${half * 2}" rx="3"/><text x="6" y="4">${esc(text)}</text></g>`;
      break;
    }
  }
  return { out, shown };
}

/** The picture as SVG. The scale is fixed for a place, so a wider card shows more of the horizon. */
export function picture(d, width, clock, dirs, unit) {
  const ky = Math.max(SKY_HEIGHT / Math.min(90, d.top), STRETCH * width / 360), kx = ky / STRETCH;
  const base = Math.round(HEAD + Math.min(90, d.top) * ky), H = base + FOOT, half = width / 2 / kx;
  // The middle of the day stays centred. Turn only when the sun is up and would fall outside.
  let mid = d.south ? 180 : 0;
  const off = wrap(d.azimuth - mid), room = Math.max(0, half - 14);
  if (d.altitude > -1 && Math.abs(off) > room) mid += off - Math.sign(off) * room;
  const x = az => width / 2 + wrap(az - mid) * kx, y = alt => base - alt * ky;
  const line = az => { const n = d.horizon.length, p = (((az % 360) + 360) % 360) * n / 360, i = Math.floor(p), t = p - i; return (d.horizon[i % n] * (1 - t) + d.horizon[(i + 1) % n] * t) / 100; };
  const f = v => v.toFixed(1), pal = palette(d.altitude);

  let ground = `M-2 ${H + 2}`;
  const from = mid - Math.min(180, half + 1), to = mid + Math.min(180, half + 1);
  for (let a = from; a < to; a += 0.5) ground += `L${f(width / 2 + (a - mid) * kx)} ${f(Math.min(H, y(line(a))))}`;
  ground += `L${width + 2} ${f(Math.min(H, y(line(to))))}V${H + 2}Z`;

  let track = '', last = null;
  for (const [, az, alt] of d.path) {
    const px = x(az);
    track += `${last === null || Math.abs(px - last) > width / 2 ? 'M' : 'L'}${f(px)} ${f(y(alt))}`;
    last = px;
  }
  const sx = x(d.azimuth), sy = y(d.altitude);
  const seen = d.path.filter(([, az, alt]) => alt > line(az));
  const every = seen.length > 42 ? 2 : 1;
  const names = labels(unit ? d.peaks ?? [] : [], width, p => [x(p.azimuth), Math.min(y(p.altitude), y(line(p.azimuth)))], d.sunny && [sx, sy], unit);
  // The hours give way to the names.
  let hours = '';
  for (const [t, az, alt] of seen) {
    const hour = clock(t);
    if (hour === null || hour % every) continue;
    const px = x(az), py = y(alt);
    if (px < 8 || px > width - 8) continue;
    hours += `<circle cx="${f(px)}" cy="${f(py)}" r="2.6"/>`;
    if ((Math.hypot(px - sx, py - sy) > 24 || !d.sunny) && !names.shown.some(o => covers(o, px, py - 12, 7))) hours += `<text x="${f(px)}" y="${f(py - 8)}">${hour}</text>`;
  }

  let sun = '';
  if (d.sunny) sun = `<circle cx="${f(sx)}" cy="${f(sy)}" r="9" fill="#fff6da"/>`;
  else if (sy < H - FOOT) sun = `<circle cx="${f(sx)}" cy="${f(sy)}" r="9" fill="none" stroke="#ffe08a" stroke-width="2" stroke-dasharray="4 4"/>`;
  const glow = d.altitude > -8 ? `<circle cx="${f(sx)}" cy="${f(sy)}" r="${f(Math.min(240, width * 0.45))}" fill="url(#glow)" opacity="${f(Math.min(1, (d.altitude + 8) / 8))}"/>` : '';

  let compass = '';
  for (let a = 0; a < 360; a += 45) {
    const px = x(a), main = a % 90 === 0, w = dirs[a / 45].length * 3.8;
    if (px < w + 6 || px > width - w - 6) continue;
    compass += `<path d="M${f(px)} ${H - 28}v${main ? 7 : 5}"/><text x="${f(px)}" y="${H - 8}"${main ? ' class="main"' : ''}>${dirs[a / 45]}</text>`;
  }
  const svg = `<svg viewBox="0 0 ${width} ${H}" width="${width}" height="${H}" aria-hidden="true">
<defs><linearGradient id="sky" x2="0" y2="1"><stop offset=".3" stop-color="${pal.top}"/><stop offset="1" stop-color="${pal.low}"/></linearGradient>
<radialGradient id="glow"><stop stop-color="#ffe296" stop-opacity=".7"/><stop offset="1" stop-color="#ffd68c" stop-opacity="0"/></radialGradient>
<linearGradient id="ground" gradientUnits="userSpaceOnUse" y1="${f(base - 40)}" x2="0" y2="${H - 24}"><stop stop-color="${pal.ridge}"/><stop offset="1" stop-color="${pal.near}"/></linearGradient></defs>
<rect width="${width}" height="${base + 1}" fill="url(#sky)"/>${glow}
<path class="track" d="${track}"/><g class="hours">${hours}</g>${d.sunny ? sun : ''}
<path class="ground" d="${ground}" fill="url(#ground)"/>${d.sunny ? '' : sun}<g class="peaks">${names.out}</g><g class="compass">${compass}</g></svg>`;
  return { svg, height: H };
}

const STYLE = `
:host{display:block}
ha-card{overflow:hidden;height:100%}
.body{cursor:pointer}
.head:focus-visible{outline:2px solid #fff;outline-offset:4px;border-radius:2px}
button{display:flex;align-items:center;justify-content:space-between;width:100%;min-height:48px;padding:0 16px;border:0;border-top:1px solid var(--divider-color,rgb(127 127 127/.25));background:none;color:var(--primary-text-color);font:inherit;font-size:14px;cursor:pointer}
button[hidden]{display:none}
button:focus-visible{outline:2px solid var(--primary-color,#03a9f4);outline-offset:-2px}
button i{position:relative;width:40px;height:24px;border-radius:12px;background:var(--secondary-text-color,#777);transition:background .15s}
button i::after{content:"";position:absolute;top:3px;left:3px;width:18px;height:18px;border-radius:50%;background:#fff;transition:transform .15s}
button[aria-checked=true] i{background:var(--primary-color,#03a9f4)}
button[aria-checked=true] i::after{transform:translateX(16px)}
@media (prefers-reduced-motion:reduce){button i,button i::after{transition:none}}
.view{position:relative}
svg{display:block;width:100%;height:auto;font:500 12px var(--ha-font-family-body,Roboto,system-ui,sans-serif)}
.track{fill:none;stroke:#f2c55c;stroke-width:2.5}
.hours{fill:#fff3cf;text-anchor:middle}
.peaks path{stroke:#fff;stroke-opacity:.8}.peaks rect{fill:rgb(19 20 22/.66)}.peaks text{fill:#fff;font:${FONT}}
.compass{fill:#fff;stroke:none;text-anchor:middle}
.compass path{stroke:#fff;stroke-opacity:.7}
.compass text{fill-opacity:.85}.compass .main{font-weight:700;font-size:14px;fill-opacity:1}
.head{position:absolute;inset:12px 16px auto;color:#fff;text-shadow:0 1px 3px rgb(8 20 50/.55);line-height:1.2}
.head div{margin:-4px;padding:4px;font-size:14px;font-weight:500;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.head strong{display:block;font-size:26px;font-weight:600;letter-spacing:-.01em;margin:2px 0;white-space:nowrap}
dl{display:grid;grid-template-columns:repeat(3,auto);justify-content:space-between;gap:12px;margin:0;padding:12px 16px 14px;color:var(--primary-text-color)}
dt{font-size:13px;color:var(--secondary-text-color);white-space:nowrap}
dd{margin:2px 0 0;font-size:18px;font-weight:500;white-space:nowrap;font-variant-numeric:tabular-nums}
.note{padding:16px;color:var(--secondary-text-color)}
.narrow strong{font-size:21px}.narrow dl{gap:8px;padding:10px 12px 12px}.narrow dt{font-size:12px;white-space:normal}.narrow dd{font-size:15px}`;

class HorisontCard extends HTMLElement {
  // The frame comes first, so the card has a width before there is anything to draw.
  constructor() {
    super();
    this.attachShadow({ mode: 'open' }).innerHTML = `<style>${STYLE}</style><ha-card><div class="body"></div><button type="button" role="switch" hidden><span></span><i></i></button></ha-card>`;
    this.body = this.shadowRoot.querySelector('.body');
    // The switch is kept between drawings, so it does not lose focus every minute.
    this.toggle = this.shadowRoot.querySelector('button');
    this.toggle.addEventListener('click', () => { this.names = !this.names; this.draw(); });
    const open = () => this.dispatchEvent(new CustomEvent('hass-more-info', { bubbles: true, composed: true, detail: { entityId: this.config.entity } }));
    this.body.addEventListener('click', open);
    this.body.addEventListener('keydown', e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); open(); } });
  }
  static getConfigForm() {
    const w = words(document.querySelector('home-assistant')?.hass?.language);
    return {
      schema: [
        { name: 'entity', required: true, selector: { entity: { filter: [{ integration: 'horisont', domain: 'binary_sensor' }] } } },
        { name: 'name', selector: { text: {} } },
      ],
      computeLabel: field => w[field.name],
    };
  }
  static getStubConfig(hass) {
    return { entity: Object.values(hass.entities ?? {}).find(e => e.platform === 'horisont' && e.entity_id.startsWith('binary_sensor.'))?.entity_id ?? '' };
  }
  /** Names of peaks on or off. Remembered for this place in this browser. */
  get names() { try { return localStorage.getItem(`horisont-card:${this.config.entity}`) !== 'off'; } catch { return this.off !== true; } }
  set names(on) { this.off = !on; try { localStorage.setItem(`horisont-card:${this.config.entity}`, on ? 'on' : 'off'); } catch { /* not remembered */ } }
  getCardSize() { return 7; }
  getGridOptions() { return { columns: 12, min_columns: 6, rows: 'auto' }; }

  setConfig(config) {
    if (config.entity && typeof config.entity !== 'string') throw new Error('entity');
    if (config.entity !== this.config?.entity) { this.data = null; this.seen = null; this.failed = false; }
    this.config = config;
    if (this._hass) this.hass = this._hass;
  }
  set hass(hass) {
    this._hass = hass;
    // The integration updates the entity every minute. Fetch when it has, and when the language changes, draw again.
    const state = hass.states[this.config?.entity], mark = state && `${state.last_updated}|${hass.connected}`;
    if (!state) { this.failed = true; this.data = null; this.seen = null; this.draw(); return; }
    if (mark !== this.seen) { this.seen = mark; this.load(); } else if (hass.language !== this.lang) this.draw();
  }
  async load() {
    const entity = this.config.entity;
    try {
      const data = await this._hass.callWS({ type: 'horisont/card', entity_id: entity });
      if (entity !== this.config.entity) return;
      this.data = data; this.failed = false;
    } catch {
      if (entity !== this.config.entity) return;
      this.data = null; this.failed = true;
    }
    this.draw();
  }
  connectedCallback() {
    this.watch ??= new ResizeObserver(([e]) => { const w = Math.round(e.contentRect.width); if (w && w !== this.width) { this.width = w; this.draw(); } });
    this.watch.observe(this);
    // The sun moves even when the entity's rounded values stand still.
    this.timer = setInterval(() => { if (this.data) this.load(); }, 60000);
  }
  disconnectedCallback() { this.watch.disconnect(); clearInterval(this.timer); }

  /** Clock time the way the user reads it, in Home Assistant's own time zone. */
  time(t) {
    const { locale, config } = this._hass, no = norwegian(this.lang), tz = config.time_zone;
    const hour12 = { 12: true, 24: false }[locale?.time_format] ?? (no ? false : undefined);
    const s = new Intl.DateTimeFormat(no ? 'nb' : this.lang, { hour: no ? '2-digit' : 'numeric', minute: '2-digit', timeZone: tz, ...(hour12 === undefined ? {} : hour12 ? { hour12 } : { hourCycle: 'h23' }) }).format(t * 1000);
    return no && !hour12 ? s.replace(':', '.') : s;
  }
  /** Whole hour in Home Assistant's time zone, or null between hours. */
  hour(t) {
    const p = new Intl.DateTimeFormat('en', { hour: 'numeric', minute: 'numeric', hourCycle: 'h23', timeZone: this._hass.config.time_zone }).format(t * 1000).split(':').map(Number);
    return p[1] ? null : p[0];
  }
  day(t) { return new Intl.DateTimeFormat('en-CA', { timeZone: this._hass.config.time_zone }).format(t * 1000); }
  span(seconds) {
    const w = words(this.lang), m = Math.round(Math.abs(seconds) / 60), h = Math.floor(m / 60);
    return [h && `${h}\u00a0${w.h}`, (m % 60 || !h) && `${m % 60}\u00a0${w.min}`].filter(Boolean).join('\u00a0');
  }
  headline(d, now) {
    const w = words(this.lang), far = t => t - now > 86400;
    if (d.sunny) return d.disappears === null || far(d.disappears) ? [w.always, ''] : [`${w.until} ${this.time(d.disappears)}`, `${this.span(d.disappears - now)} ${w.left}`];
    const why = d.altitude > -0.3 ? w.behind : w.night;
    if (d.appears === null) return [w.never, why];
    const days = Math.round((Date.parse(this.day(d.appears)) - Date.parse(this.day(now))) / 86400000);
    if (days === 0) return [`${w.comes} ${this.time(d.appears)}`, why];
    if (days === 1) return [`${w.comes} ${w.tomorrow} ${this.time(d.appears)}`, why];
    const date = new Intl.DateTimeFormat(norwegian(this.lang) ? 'nb' : this.lang, { day: 'numeric', month: 'long', timeZone: this._hass.config.time_zone }).format(d.appears * 1000);
    return [`${w.back} ${date}`, `${w.gone} ${days}\u00a0${w.days}`];
  }
  draw() {
    if (!this._hass || !this.width) return;
    this.lang = this._hass.language;
    const w = words(this.lang), d = this.data;
    this.toggle.hidden = !d?.peaks?.length;
    this.toggle.firstChild.textContent = w.peaks;
    this.toggle.setAttribute('aria-checked', this.names);
    if (!d) { this.body.innerHTML = `<div class="note">${this.failed ? w.missing : w.loading}</div>`; return; }
    const [big, small] = this.headline(d, Date.now() / 1000), num = v => new Intl.NumberFormat(norwegian(this.lang) ? 'nb' : this.lang, { maximumFractionDigits: 1, minimumFractionDigits: 1 }).format(v);
    const change = Math.round(d.change / 60) ? `${d.change > 0 ? '+' : '\u2212'}${this.span(d.change)}` : w.same;
    this.body.className = this.width < 330 ? 'body narrow' : 'body';
    this.body.innerHTML = `<div class="view">${picture(d, this.width, t => this.hour(t), w.dirs, this.names ? w.above : '').svg}
<div class="head" tabindex="0" role="button"><div>${esc(this.config.name || d.name)}</div><strong>${esc(big)}</strong><div>${esc(small)}</div></div></div>
<dl><div><dt>${w.today}</dt><dd>${d.today ? this.span(d.today) : w.none}</dd></div><div><dt>${w.change}</dt><dd>${change}</dd></div>
<div><dt>${d.clearance > 0 ? w.over : w.under}</dt><dd>${num(Math.abs(d.clearance))}\u00b0</dd></div></dl>`;
  }
}

if (!customElements.get('horisont-card')) customElements.define('horisont-card', HorisontCard);
window.customCards ??= [];
if (!window.customCards.some(c => c.type === 'horisont-card')) {
  window.customCards.push({
    type: 'horisont-card', name: 'horisont.', preview: true, documentationURL: 'https://github.com/Naerverk/horisont-ha',
    get description() { return words(document.querySelector('home-assistant')?.hass?.language).about; },
  });
}
