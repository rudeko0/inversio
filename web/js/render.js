// web/js/render.js
/* Отрисовка ответов сервера. Алгоритмы считаются на сервере. */

export const ALGOS = [
  { id: 'dnf', name: 'ДНФ', note: 'удаление литералов', color: '#8ab4f8' },
  { id: 'qm', name: 'Куайн–Маккласки', note: 'двухуровневый минимум', color: '#c58af9' },
  { id: 'exact', name: 'Точный синтез', note: 'поиск по сигналам', color: '#81c995' },
];

export const STEPS = ['Таблица F', 'Обмен X↔Y', 'Сортировка', 'Карта Карно', 'Граф G'];

export const MODEL_LABEL = { gates: 'все элементы', binary: 'бинарные', transistors: 'транзисторы' };
export const MODEL_UNIT = { gates: 'элементов', binary: 'бинарных', transistors: 'транзисторов' };

// В JSON с сервера приходят "NOT"/"AND"/"OR", пользователю показываем русские символы.
export const OP_LABEL = { NOT: 'НЕ', AND: 'И', OR: 'ИЛИ' };

const COLORS = {
  bg: '#202124', surface: '#303134', line: '#3c4043',
  text: '#e8eaed', dim: '#9aa0a6', dim2: '#80868b',
  blue: '#8ab4f8', green: '#81c995', greenSolid: '#1f3a2b',
  purple: '#c58af9', amber: '#fdd663', red: '#f28b82',
  teal: '#78d9ec', olive: '#bdc1c6',
};

const byId = id => document.getElementById(id);

export const esc = s => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
export const bin = (v, w) => v.toString(2).padStart(w, '0');
const bitsOf = (v, w) => Array.from({ length: w }, (_, i) => (v >> (w - 1 - i)) & 1);
const setHTML = (id, html) => { const el = byId(id); if (el) el.innerHTML = html; };

export const PRESETS = [
  { key: 'parity', name: 'Бит чётности', n: 2, m: 3, map: [0, 3, 6, 5] },
  { key: 'report', name: 'Пример отчёта', n: 2, m: 2, map: [1, 3, 2, 0] },
  { key: 'collision', name: 'Коллизия И/ИЛИ', n: 2, m: 2, map: [0, 1, 1, 3] },
  { key: 'toffoli', name: 'Тоффоли', n: 3, m: 3, map: [0, 1, 2, 3, 4, 5, 7, 6] },
  { key: 'affine', name: 'Общий XOR', n: 3, m: 3, map: [0, 6, 3, 5, 1, 7, 2, 4] },
  { key: 'swap', name: 'Обмен входов', n: 2, m: 2, map: [0, 2, 1, 3] },
];

export function mobiusLocal(values, n) {
  const c = values.slice();
  for (let i = n - 1; i >= 0; i--) {
    const bit = 1 << i;
    for (let mask = 0; mask < (1 << n); mask++) if (mask & bit) c[mask] ^= c[mask ^ bit];
  }
  return c;
}

export function anfFromMap(map, n, m) {
  const out = [];
  for (let j = 0; j < m; j++) {
    const column = [];
    for (let x = 0; x < (1 << n); x++) column.push((map[x] >> (m - 1 - j)) & 1);
    out.push(mobiusLocal(column, n));
  }
  return out;
}

export function mapFromAnf(anf, n) {
  const columns = anf.map(f => mobiusLocal(f, n));
  const map = [];
  for (let x = 0; x < (1 << n); x++) {
    let y = 0;
    for (let j = 0; j < columns.length; j++) y = (y << 1) | columns[j][x];
    map.push(y);
  }
  return map;
}

export function identityAnf(n, m) {
  const out = [];
  for (let j = 0; j < m; j++) {
    const row = new Array(1 << n).fill(0);
    const pos = m - 1 - j;
    if (pos < n) row[1 << pos] = 1;
    out.push(row);
  }
  return out;
}

function polyString(coeff, n, prefix) {
  const terms = [];
  for (let mask = 0; mask < coeff.length; mask++) {
    if (!coeff[mask]) continue;
    const b = bitsOf(mask, n), names = [];
    for (let j = 0; j < n; j++) if (b[j]) names.push(prefix + (j + 1));
    terms.push(names.join('·') || '1');
  }
  return terms.join(' ⊕ ') || '0';
}

/* ------------------------------- шапка ------------------------------- */
export function renderHeader(S) {
  const stat = byId('hstat'), dirty = byId('dirtychip');
  if (stat) {
    if (!S.analysis) { stat.className = 'status'; stat.textContent = 'анализ…'; }
    else if (S.analysis.injective) { stat.className = 'status status--ok'; stat.textContent = 'инъективна'; }
    else {
      stat.className = 'status status--bad';
      stat.textContent = S.analysis.reason === 'n>m' ? 'мало выходов' : 'коллизия';
    }
  }
  if (dirty) {
    dirty.textContent = S.busy ? 'сохранение…' : S.dirty ? 'не сохранено' : 'сохранено';
    dirty.className = 'status status--dirty ' + (S.busy ? 'status--warn' : S.dirty ? '' : 'status--ok');
  }
  const set = (id, v) => { const el = byId(id); if (el) el.textContent = v; };
  set('lv', S.limit); set('sv', S.speed.toFixed(1) + '×');
  const ndEl = byId('nd'), mdEl = byId('md');
  if (ndEl && document.activeElement !== ndEl) ndEl.value = String(S.draft.n);
  if (mdEl && document.activeElement !== mdEl) mdEl.value = String(S.draft.m);
  const nameInput = byId('nameinput');
  if (nameInput && document.activeElement !== nameInput) nameInput.value = S.draft.name;
  const ss = byId('schemesub');
  if (ss) ss.textContent = S.mode === 'anf' ? 'коэффициенты' : 'таблица';
  const cs = byId('cmpsub');
  if (cs) cs.textContent = MODEL_LABEL[S.model];
  const clear = byId('searchclear');
  if (clear) clear.hidden = !S.lib.q;
}

/* ----------------------------- библиотека ----------------------------- */
export function visibleCircuits(S) {
  const q = S.lib.q.trim().toLowerCase();
  let rows = S.circuits.slice();
  if (q) rows = rows.filter(c => c.name.toLowerCase().includes(q));
  if (S.lib.filter !== 'all') {
    rows = rows.filter(c => {
      const a = S.analysisCache[c.id];
      if (!a) return false;
      if (S.lib.filter === 'ok') return a.injective;
      if (S.lib.filter === 'bad') return !a.injective;
      if (S.lib.filter === 'aff') return a.affine;
      return true;
    });
  }
  const sort = S.lib.sort;
  if (sort === 'manual') {
    const rank = new Map(S.lib.order.map((id, i) => [id, i]));
    rows.sort((a, b) => (rank.has(a.id) ? rank.get(a.id) : 1e9) - (rank.has(b.id) ? rank.get(b.id) : 1e9));
  } else {
    rows.sort((a, b) => {
      if (sort === 'name') return a.name.localeCompare(b.name, 'ru');
      if (sort === 'size') return (a.n * 10 + a.m) - (b.n * 10 + b.m) || a.name.localeCompare(b.name, 'ru');
      return String(b.updated_at).localeCompare(String(a.updated_at));
    });
  }
  return rows;
}

export function renderLibrary(S) {
  const rows = visibleCircuits(S);
  const count = byId('libcount');
  if (count) count.textContent = `${rows.length} / ${S.circuits.length}`;
  const manual = S.lib.sort === 'manual';
  const allChecked = rows.length > 0 && rows.every(c => S.lib.sel.has(c.id));
  let html = `<thead><tr>
    <th class="w-sel"><input type="checkbox" id="selall" ${allChecked ? 'checked' : ''} aria-label="Выбрать все"></th>
    <th>Название</th><th class="w-size c">Размер</th><th class="w-state">Обратимость</th>
    <th class="w-class">Класс</th><th class="w-date">Обновлено</th><th class="w-acts"></th></tr></thead><tbody>`;
  if (!rows.length) {
    html += '<tr><td colspan="7" class="empty-cell">Ничего не найдено</td></tr>';
  }
  for (const c of rows) {
    const a = S.analysisCache[c.id];
    const active = S.current && S.current.id === c.id;
    const state = !a ? '<span class="tag">…</span>'
      : a.injective ? '<span class="tag tag-ok">обратима</span>'
        : `<span class="tag tag-bad">${a.reason === 'n>m' ? 'мало выходов' : 'коллизия'}</span>`;
    const klass = !a ? '<span class="muted">—</span>'
      : a.affine ? `<span class="tag tag-purple">аффинная · ранг ${a.rank_gf2}</span>`
        : '<span class="tag">нелинейная</span>';
    const date = String(c.updated_at || '').replace('T', ' ').slice(5, 16);
    html += `<tr class="${active ? 'on' : ''}" data-row="${c.id}" ${manual ? 'draggable="true"' : ''}>
      <td><input type="checkbox" data-sel="${c.id}" ${S.lib.sel.has(c.id) ? 'checked' : ''} aria-label="Выбрать"></td>
      <td class="name">${manual ? '<span class="muted">⠿ </span>' : ''}${esc(c.name)}</td>
      <td class="c mono">${c.n}→${c.m}</td>
      <td>${state}</td><td>${klass}</td>
      <td class="mono muted">${esc(date)}</td>
      <td class="acts">
        <button class="btn-mini" data-open="${c.id}">Открыть</button>
        <button class="btn-mini" data-dup="${c.id}">Копия</button>
        <button class="btn-mini danger" data-del="${c.id}">Удалить</button>
      </td></tr>`;
  }
  setHTML('libtable', html + '</tbody>');
  const bulk = byId('bulkbar');
  if (bulk) bulk.classList.toggle('show', S.lib.sel.size > 0);
  const bc = byId('bulkcount');
  if (bc) bc.textContent = S.lib.sel.size;
}

/* ------------------------------- редактор ------------------------------- */
export function renderEditor(S) {
  const { n, m, anf } = S.draft;
  const N = 1 << n;
  let html = '';
  const labels = Array.from({ length: N }, (_, i) => {
    const b = bitsOf(i, n), names = [];
    for (let j = 0; j < n; j++) if (b[j]) names.push('x' + (j + 1));
    return names.join('·') || '1';
  });
  if (S.mode === 'anf') {
    html += '<div class="bitgrid"><table class="table"><thead><tr><th>Выход</th>';
    for (const l of labels) html += `<th class="c">${l}</th>`;
    html += '</tr></thead><tbody>';
    for (let j = 0; j < m; j++) {
      html += `<tr><td class="mono">y${j + 1}</td>`;
      for (let i = 0; i < N; i++) html += `<td class="c"><span class="bit v${anf[j][i]}" data-anf="${j},${i}">${anf[j][i]}</span></td>`;
      html += '</tr>';
    }
    html += '</tbody></table></div>';
  } else {
    const columns = anf.map(f => mobiusLocal(f, n));
    html += '<div class="bitgrid"><table class="table"><thead><tr><th>X</th>';
    for (let j = 0; j < m; j++) html += `<th class="c">y${j + 1}</th>`;
    html += '</tr></thead><tbody>';
    for (let x = 0; x < N; x++) {
      html += `<tr><td class="mono">${bin(x, n)}</td>`;
      for (let j = 0; j < m; j++) html += `<td class="c"><span class="bit v${columns[j][x]}" data-tt="${j},${x}">${columns[j][x]}</span></td>`;
      html += '</tr>';
    }
    html += '</tbody></table></div>';
  }
  html += '<div class="poly">';
  html += anf.map((f, j) => `<b>y${j + 1}</b> = ${esc(polyString(f, n, 'x'))}`).join('<br>');
  html += '</div>';
  setHTML('editor', html);
}

function fact(label, value, mono) {
  return `<div class="fact"><span class="fact-k">${esc(label)}</span><span class="fact-v${mono ? ' mono' : ''}">${value}</span></div>`;
}

export function renderAnalysis(S) {
  const a = S.analysis;
  const { n, m } = S.draft;
  if (!a) {
    setHTML('facts', fact('Состояние', 'анализ…'));
    setHTML('anbody', ''); setHTML('direct', '');
    return;
  }
  const active = S.invert && S.invert.results.find(r => r.algorithm === S.active && r.status === 'ok');
  let rows = '';
  rows += fact('Обратимость', a.injective ? '<span class="tag tag-ok">инъективна</span>' : '<span class="tag tag-bad">необратима</span>');
  rows += fact('Класс', a.affine ? '<span class="tag tag-purple">аффинная</span>' : '<span class="tag">нелинейная</span>');
  if (a.affine) rows += fact('Ранг над GF(2)', a.rank_gf2, true);
  rows += fact('Наборов X', 1 << n, true);
  rows += fact('Слов Y', 1 << m, true);
  rows += fact('Безразличных наборов', a.injective ? a.unreachable_count : '—', true);
  rows += fact('Проверка G(F(X))', active ? `${active.verify_pass} / ${active.verify_total}` : '—', true);
  setHTML('facts', rows);

  let body = '';
  if (!a.injective) {
    if (a.reason === 'n>m') {
      body = '<div class="note note-bad">Входов больше, чем выходов: по принципу Дирихле два входа дают один выход. Восстановление невозможно.</div>';
    } else {
      body = '<div class="note note-bad">Коллизии:<br>' +
        a.collisions.slice(0, 6).map(c => `${c.x[0]} и ${c.x[1]} → ${c.y}`).join('<br>') +
        (a.collisions.length > 6 ? `<br>… всего ${a.collisions.length}` : '') + '</div>';
    }
  }
  setHTML('anbody', body);

  const bad = new Set();
  for (const c of a.collisions) { bad.add(c.x[0]); bad.add(c.x[1]); }
  const showState = !a.injective;
  let table = '<thead><tr><th>X</th><th>Y</th>';
  for (let j = 0; j < m; j++) table += `<th class="c">y${j + 1}</th>`;
  if (showState) table += '<th class="r">Состояние</th>';
  table += '</tr></thead><tbody>';
  for (const row of a.forward_table) {
    const isBad = bad.has(row.x);
    table += `<tr class="${isBad ? 'bad' : ''}"><td class="mono">${row.x}</td><td class="mono">${row.y}</td>`;
    for (const b of row.bits) table += `<td class="c mono ${b ? '' : 'muted'}">${b}</td>`;
    if (showState) table += `<td class="r">${isBad ? '<span class="tag tag-bad">коллизия</span>' : '<span class="muted">—</span>'}</td>`;
    table += '</tr>';
  }
  setHTML('direct', table + '</tbody>');
}

/* ------------------------------ построение ------------------------------ */
export function renderPipeline(S) {
  setHTML('steps', STEPS.map((label, i) =>
    `<button class="tab ${i === S.step ? 'on' : ''}" data-step="${i}">${label}</button>`).join('') +
    '<span class="tabs-ink" id="tabsink"></span>');
  const sel = byId('kout');
  if (sel) {
    sel.innerHTML = Array.from({ length: S.draft.n }, (_, i) =>
      `<option value="${i}" ${i === S.kout ? 'selected' : ''}>x${i + 1}</option>`).join('');
    sel.disabled = S.step !== 3;
  }
  setHTML('stage', stageHTML(S));
  positionInk();
}

export function positionInk() {
  const wrap = byId('steps'), ink = byId('tabsink');
  if (!wrap || !ink) return;
  const active = wrap.querySelector('.tab.on');
  if (!active) { ink.style.width = '0px'; return; }
  requestAnimationFrame(() => {
    ink.style.width = active.offsetWidth + 'px';
    ink.style.transform = `translateX(${active.offsetLeft}px)`;
  });
}

function inverseMapOf(S) {
  const map = new Map();
  if (S.analysis && S.analysis.injective) {
    for (const row of S.analysis.inverse_table) map.set(parseInt(row.y, 2), parseInt(row.x, 2));
  }
  return map;
}

function stageHTML(S) {
  const a = S.analysis;
  if (!a) return '<div class="stage-empty">Загрузка анализа…</div>';
  const { n, m } = S.draft;
  if (!a.injective && S.step > 1) {
    return '<div class="stage-empty">Схема необратима — шаги построения недоступны.<br>Устраните коллизию или добавьте выходы.</div>';
  }
  if (S.step === 0) {
    let h = '<div class="stage-title">Прямое преобразование</div><table class="table"><thead><tr><th>X</th>';
    for (let j = 0; j < m; j++) h += `<th class="c">y${j + 1}</th>`;
    h += '<th class="r">Y</th></tr></thead><tbody>';
    for (const row of a.forward_table) {
      h += `<tr><td class="mono">${row.x}</td>`;
      for (const b of row.bits) h += `<td class="c mono ${b ? '' : 'muted'}">${b}</td>`;
      h += `<td class="r mono">${row.y}</td></tr>`;
    }
    return h + '</tbody></table>';
  }
  if (S.step === 1) {
    let h = '<div class="stage-title">Y становится входом</div><table class="table"><thead><tr><th>Y</th>';
    for (let i = 0; i < n; i++) h += `<th class="c">x${i + 1}</th>`;
    h += '<th class="r">X</th></tr></thead><tbody>';
    for (const row of a.forward_table) {
      h += `<tr><td class="mono">${row.y}</td>`;
      for (const b of bitsOf(parseInt(row.x, 2), n)) h += `<td class="c mono ${b ? '' : 'muted'}">${b}</td>`;
      h += `<td class="r mono muted">${row.x}</td></tr>`;
    }
    return h + '</tbody></table>';
  }
  if (S.step === 2) {
    const map = inverseMapOf(S);
    let h = '<div class="stage-title">Обязательные и безразличные строки</div><table class="table"><thead><tr><th>Y</th>';
    for (let i = 0; i < n; i++) h += `<th class="c">x${i + 1}</th>`;
    h += '<th class="r">Строка</th></tr></thead><tbody>';
    for (let y = 0; y < (1 << m); y++) {
      const has = map.has(y);
      h += `<tr><td class="mono">${bin(y, m)}</td>`;
      const b = has ? bitsOf(map.get(y), n) : null;
      for (let i = 0; i < n; i++) h += has ? `<td class="c mono ${b[i] ? '' : 'muted'}">${b[i]}</td>` : '<td class="c mono" style="color:#c58af9">–</td>';
      h += `<td class="r">${has ? '<span class="muted">обязательная</span>' : '<span class="tag tag-purple">безразличная</span>'}</td></tr>`;
    }
    return h + '</tbody></table>';
  }
  if (S.step === 3) return kmapHTML(S);
  return graphStageHTML(S);
}

function kmapHTML(S) {
  const { n, m } = S.draft, i = S.kout;
  const map = inverseMapOf(S);
  const rv = Math.floor(m / 2), cv = m - rv;
  const gray = k => Array.from({ length: 1 << k }, (_, v) => v ^ (v >> 1));
  const rows = gray(rv), cols = gray(cv);
  const active = S.invert && S.invert.results.find(r => r.algorithm === S.active);
  const cubes = active && active.terms && active.terms[i] ? active.terms[i] : [];
  let h = `<div class="stage-title">Карта Карно · x${i + 1}</div>`;
  h += `<div class="kmap-wrap"><div class="kmap" style="grid-template-columns:repeat(${cols.length + 1},auto)">`;
  h += `<div class="khead">${rv ? 'y1' + (rv > 1 ? '…y' + rv : '') : ''}</div>`;
  for (const c of cols) h += `<div class="khead">${bitsOf(c, cv).join('') || '·'}</div>`;
  for (const r of rows) {
    h += `<div class="khead">${rv ? bitsOf(r, rv).join('') : '·'}</div>`;
    for (const c of cols) {
      const y = (r << cv) | c, has = map.has(y);
      const value = has ? (map.get(y) >> (n - 1 - i)) & 1 : null;
      let cls = has ? (value ? 'one' : '') : 'dc';
      let ci = -1;
      cubes.forEach((cb, k) => { if ((y & cb.mask) === cb.pat && ci < 0) ci = k; });
      if (ci >= 0) cls += ' cube' + (ci % 4);
      h += `<div class="kcell ${cls}"><small>${bin(y, m)}</small>${has ? value : '–'}</div>`;
    }
  }
  h += '</div></div><div class="legend"><span class="tag tag-ok">1 — обязательная</span><span class="tag">0 — обязательный ноль</span><span class="tag tag-purple">– безразличный</span><span class="tag tag-warn">обводка — куб покрытия</span></div>';
  if (cubes.length) {
    const labels = cubes.map(cb => {
      let s = '';
      for (let j = 0; j < m; j++) { const fl = 1 << (m - 1 - j); s += !(cb.mask & fl) ? '–' : ((cb.pat & fl) ? '1' : '0'); }
      return s;
    });
    h += `<p class="hint">Покрытие: <span class="num">${labels.join(' · ')}</span></p>`;
  } else {
    h += '<p class="hint">Точный синтез не использует кубы — он ищет схему в пространстве сигналов.</p>';
  }
  return h;
}

function graphStageHTML(S) {
  const active = S.invert && S.invert.results.find(r => r.algorithm === S.active && r.status === 'ok');
  if (!active) return '<div class="stage-empty">Схема не построена для выбранного алгоритма.</div>';
  let h = `<div class="stage-title">Схема G · ${active.gates} элементов · глубина ${active.depth}</div><div class="netlist">`;
  for (const g of active.netlist) {
    const op = OP_LABEL[g.op] || g.op;
    const expr = g.op === 'NOT' ? `${op} ${g.in[0]}` : `${g.in[0]} ${op} ${g.in[1]}`;
    h += `<b>${g.name}</b> = ${expr}<br>`;
  }
  h += '<br>' + active.outputs.map((o, i) => `<i>x${i + 1}</i> = ${o}`).join(' &nbsp;·&nbsp; ');
  return h + '</div>';
}

/* ------------------------------ сравнение ------------------------------ */
const STATUS_SHORT = {
  unsupported: 'нужен SAT-синтез',
  limit: 'предел элементов',
  capped: 'предел состояний',
  error: 'ошибка расчёта',
};

export function renderInvert(S) {
  renderCompare(S); renderDAG(S); renderGates(S);
  if (S.step >= 3) setHTML('stage', stageHTML(S));
}

function renderCompare(S) {
  const results = S.invert ? S.invert.results : [];
  const shown = ALGOS.filter(a => S.algos[a.id]);
  const ok = results.filter(r => r.status === 'ok');
  const max = Math.max(1, ...ok.map(r => r.cost));
  let html = `<thead><tr><th>Алгоритм</th><th class="w-cost">Стоимость</th><th class="w-n c">Всего</th>
    <th class="w-n c">И/ИЛИ</th><th class="w-n c">НЕ</th><th class="w-depth c">Глубина</th>
    <th class="w-time r">Время, мс</th><th class="w-check c">Проверка</th><th class="w-status">Статус</th></tr></thead><tbody>`;
  if (!shown.length) {
    html += '<tr><td colspan="9" class="empty-cell">Включите хотя бы один алгоритм в параметрах</td></tr>';
  }
  for (const a of shown) {
    const r = results.find(x => x.algorithm === a.id);
    const active = S.active === a.id;
    if (!S.analysis) {
      html += `<tr data-algo="${a.id}"><td class="name">${a.name}</td><td colspan="8" class="muted">ожидание анализа</td></tr>`;
      continue;
    }
    if (!S.analysis.injective) {
      html += `<tr data-algo="${a.id}"><td class="name">${a.name}</td><td colspan="8" class="muted">схема необратима</td></tr>`;
      continue;
    }
    if (!r || r.status !== 'ok') {
      const text = r ? (STATUS_SHORT[r.status] || r.status) : 'расчёт…';
      html += `<tr class="${active ? 'on' : ''}" data-algo="${a.id}">
        <td class="name"><i class="hue" style="display:inline-block;background:${a.color};margin-right:8px"></i>${a.name}</td>
        <td class="mono muted">—</td><td class="c mono muted">—</td><td class="c mono muted">—</td>
        <td class="c mono muted">—</td><td class="c mono muted">—</td><td class="r mono muted">—</td>
        <td class="c muted">—</td><td><span class="tag tag-warn">${esc(text)}</span></td></tr>`;
      continue;
    }
    const width = Math.round(100 * r.cost / max);
    const label = a.id === 'exact' ? 'минимум' : r.optimal ? 'совпал' : 'эвристика';
    const best = S.invert && S.invert.recommended === a.id ? ' · лучший' : '';
    const cls = (a.id === 'exact' || r.optimal) ? 'tag-ok' : 'tag-warn';
    html += `<tr class="${active ? 'on' : ''}" data-algo="${a.id}">
      <td class="name"><i class="hue" style="display:inline-block;background:${a.color};margin-right:8px"></i>${a.name}
        <div class="hint inline">${a.note}</div></td>
      <td><span class="mono">${r.cost}</span><span class="minibar"><i style="width:${width}%;background:${a.color}"></i></span></td>
      <td class="c mono">${r.gates}</td><td class="c mono">${r.binary}</td><td class="c mono">${r.nots}</td>
      <td class="c mono">${r.depth}</td><td class="r mono">${r.time_ms.toFixed(1)}</td>
      <td class="c mono">${r.verify_pass}/${r.verify_total}</td>
      <td><span class="tag ${cls}">${label}${best}</span></td></tr>`;
  }
  setHTML('cmp', html + '</tbody>');
}

function signalColumns(result, m, ys) {
  const perY = ys.map(y => {
    const values = {}, b = bitsOf(y, m);
    for (let i = 0; i < m; i++) values['y' + (i + 1)] = b[i];
    for (const g of result.netlist) {
      const [a, bb] = g.in;
      values[g.name] = g.op === 'NOT' ? 1 - values[a] : g.op === 'AND' ? (values[a] & values[bb]) : (values[a] | values[bb]);
    }
    return values;
  });
  const names = [...Array.from({ length: m }, (_, i) => 'y' + (i + 1)), ...result.netlist.map(g => g.name)];
  const out = {};
  for (const name of names) out[name] = perY.map(v => v[name]).join('');
  return out;
}

const opColor = op => (op === 'NOT' ? COLORS.purple : op === 'AND' ? COLORS.blue : COLORS.amber);

export function applySelection(S) {
  const wrap = byId('dag');
  if (!wrap) return;
  const svg = wrap.querySelector('svg');
  if (!svg) return;
  const edges = svg.querySelectorAll('[data-edge]');
  const nodes = svg.querySelectorAll('[data-node]');
  const sel = S.selectedNode;
  const target = sel ? svg.querySelector(`[data-node="${sel}"]`) : null;
  if (!target) {
    if (sel) S.selectedNode = null;
    edges.forEach(p => { p.setAttribute('opacity', '0.85'); p.setAttribute('stroke-width', p.dataset.w || '1.6'); });
    nodes.forEach(g => g.setAttribute('opacity', '1'));
    setDagLabel(S);
    return;
  }
  const related = new Set([sel]);
  edges.forEach(p => {
    const hit = p.dataset.from === sel || p.dataset.to === sel;
    if (hit) { related.add(p.dataset.from); related.add(p.dataset.to); }
    p.setAttribute('opacity', hit ? '1' : '0.08');
    p.setAttribute('stroke-width', hit ? '2.8' : (p.dataset.w || '1.6'));
  });
  nodes.forEach(g => g.setAttribute('opacity', related.has(g.dataset.node) ? '1' : '0.2'));
  setDagLabel(S);
}

function setDagLabel(S) {
  const label = byId('dagr'), wrap = byId('dag');
  if (!label || !wrap || !wrap._result) return;
  const algo = (ALGOS.find(a => a.id === S.active) || {}).name;
  const base = `${algo} · ${wrap._result.gates} элем.`;
  if (!S.selectedNode) { label.textContent = base; return; }
  const node = wrap.querySelector(`[data-node="${S.selectedNode}"]`);
  const text = node ? (node.dataset.signal || node.textContent.trim()) : S.selectedNode;
  label.textContent = `${base} · связи ${text}`;
}

export function renderDAG(S) {
  const wrap = byId('dag');
  const result = S.invert && S.invert.results.find(r => r.algorithm === S.active && r.status === 'ok');
  if (!wrap) return;
  if (!result) {
    wrap.innerHTML = '<div class="stage-empty">Граф недоступен</div>';
    wrap._cols = null; wrap._result = null; S.selectedNode = null;
    const label = byId('dagr'); if (label) label.textContent = '';
    return;
  }
  const m = S.draft.m;
  const ys = S.analysis ? S.analysis.inverse_table.map(r => parseInt(r.y, 2)).sort((a, b) => a - b) : [];
  const cols = signalColumns(result, m, ys);
  const depth = {}; for (let i = 1; i <= m; i++) depth['y' + i] = 0;
  const fan = {};
  for (const g of result.netlist) {
    const [a, b] = g.in;
    depth[g.name] = b === undefined ? (depth[a] || 0) + 1 : Math.max(depth[a] || 0, depth[b] || 0) + 1;
    fan[a] = (fan[a] || 0) + 1;
    if (b !== undefined) fan[b] = (fan[b] || 0) + 1;
  }
  for (const o of result.outputs) fan[o] = (fan[o] || 0) + 1;

  const nodes = [];
  const signalNode = new Map();
  for (let j = 1; j <= m; j++) {
    const key = 'in:y' + j;
    nodes.push({ key, layer: 0, type: 'in', label: 'y' + j, signal: 'y' + j });
    signalNode.set('y' + j, key);
  }
  let maxLayer = 0;
  for (const g of result.netlist) {
    const layer = depth[g.name] || 1;
    maxLayer = Math.max(maxLayer, layer);
    nodes.push({ key: 'gate:' + g.name, layer, type: 'gate', g, label: g.op, signal: g.name });
    signalNode.set(g.name, 'gate:' + g.name);
  }
  const outLayer = maxLayer + 1;
  result.outputs.forEach((o, i) => nodes.push({ key: 'out:' + i, layer: outLayer, type: 'out', label: 'x' + (i + 1), signal: o }));

  const edges = [];
  for (const g of result.netlist) {
    const [a, b] = g.in;
    const color = opColor(g.op), to = 'gate:' + g.name;
    if (signalNode.has(a)) edges.push({ from: signalNode.get(a), to, color });
    if (b !== undefined && signalNode.has(b)) edges.push({ from: signalNode.get(b), to, color });
  }
  result.outputs.forEach((o, i) => {
    if (signalNode.has(o)) edges.push({ from: signalNode.get(o), to: 'out:' + i, color: COLORS.green });
  });

  const layers = new Map();
  for (const nd of nodes) {
    if (!layers.has(nd.layer)) layers.set(nd.layer, []);
    layers.get(nd.layer).push(nd);
  }
  const total = outLayer + 1, CW = 146, RH = 56, PAD = 26;
  let maxCount = 0;
  for (const list of layers.values()) maxCount = Math.max(maxCount, list.length);
  const H = Math.max(260, maxCount * RH + PAD * 2), W = total * CW + PAD * 2;
  const pos = {};
  for (const [L, list] of layers) {
    const top = (H - list.length * RH) / 2 + RH / 2;
    list.forEach((nd, i) => { pos[nd.key] = { x: PAD + L * CW + 52, y: top + i * RH, nd }; });
  }

  let svg = `<svg xmlns="http://www.w3.org/2000/svg" width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" font-family="Roboto Mono, monospace">`;
  svg += `<rect width="${W}" height="${H}" fill="${COLORS.bg}"/>`;
  if (S.guides) {
    for (let L = 0; L < total; L++) {
      svg += `<line x1="${PAD + L * CW + 52}" y1="14" x2="${PAD + L * CW + 52}" y2="${H - 18}" stroke="${COLORS.line}" stroke-width="1"/>`;
      svg += `<text x="${PAD + L * CW + 52}" y="${H - 6}" fill="${COLORS.dim2}" font-size="9" text-anchor="middle">${L === 0 ? 'входы' : L === outLayer ? 'выходы' : 'ур. ' + L}</text>`;
    }
  }
  edges.forEach((e, i) => {
    const a = pos[e.from], b = pos[e.to];
    if (!a || !b) return;
    const x1 = a.x + 33, y1 = a.y, x2 = b.x - 33, y2 = b.y, mx = (x1 + x2) / 2;
    const w = e.color === COLORS.green ? 2 : 1.6;
    svg += `<path class="edge${S.flow ? ' flow' : ''}" data-edge="e${i}" data-from="${e.from}" data-to="${e.to}" data-w="${w}" d="M${x1} ${y1} C${mx} ${y1} ${mx} ${y2} ${x2} ${y2}" fill="none" stroke="${e.color}" stroke-width="${w}" opacity="0.85"/>`;
  });
  for (const key in pos) {
    const { x, y, nd } = pos[key];
    const open = `<g class="gnode" data-node="${nd.key}" data-signal="${nd.signal}" opacity="1">`;
    if (nd.type === 'in') {
      svg += `${open}<rect x="${x - 32}" y="${y - 15}" width="64" height="30" rx="15" fill="${COLORS.surface}" stroke="${COLORS.line}"/><text x="${x}" y="${y + 5}" fill="${COLORS.text}" font-size="13" text-anchor="middle">${nd.label}</text></g>`;
    } else if (nd.type === 'out') {
      svg += `${open}<rect x="${x - 32}" y="${y - 15}" width="64" height="30" rx="15" fill="${COLORS.greenSolid}" stroke="${COLORS.green}"/><text x="${x}" y="${y + 5}" fill="${COLORS.green}" font-size="13" text-anchor="middle">${nd.label}</text></g>`;
    } else {
      const shared = (fan[nd.signal] || 0) > 1;
      const color = opColor(nd.g.op);
      svg += `${open}<rect x="${x - 33}" y="${y - 19}" width="66" height="38" rx="8" fill="${COLORS.surface}" stroke="${shared ? COLORS.amber : color}" stroke-width="${shared ? 2 : 1.4}"/><text x="${x}" y="${y - 2}" fill="${COLORS.text}" font-size="12" text-anchor="middle">${nd.label}</text><text x="${x}" y="${y + 12}" fill="${COLORS.dim2}" font-size="9.5" text-anchor="middle">${nd.signal}</text></g>`;
    }
  }
  wrap.innerHTML = svg + '</svg>';
  wrap._cols = cols;
  wrap._result = result;
  applySelection(S);
}

function renderGates(S) {
  const result = S.invert && S.invert.results.find(r => r.algorithm === S.active && r.status === 'ok');
  if (!result) { setHTML('gates', '<tbody><tr><td class="empty-cell">Нет схемы</td></tr></tbody>'); return; }
  const wrap = byId('dag');
  const cols = (wrap && wrap._cols) || {};
  const depth = {}; for (let i = 1; i <= S.draft.m; i++) depth['y' + i] = 0;
  let rows = result.netlist.map((g, i) => {
    const [a, b] = g.in;
    depth[g.name] = b === undefined ? (depth[a] || 0) + 1 : Math.max(depth[a] || 0, depth[b] || 0) + 1;
    return { g, i, depth: depth[g.name] };
  });
  if (S.gfilter !== 'all') rows = rows.filter(r => r.g.op === S.gfilter);
  if (S.gsort === 'depth') rows.sort((a, b) => a.depth - b.depth || a.i - b.i);
  if (S.gsort === 'name') rows.sort((a, b) => parseInt(a.g.name.slice(1)) - parseInt(b.g.name.slice(1)));
  const selSignal = S.selectedNode && S.selectedNode.startsWith('gate:') ? S.selectedNode.slice(5) : null;
  let html = '<thead><tr><th>Узел</th><th class="c">Элемент</th><th>Входы</th><th class="c">Глубина</th><th class="r">Столбец</th></tr></thead><tbody>';
  for (const r of rows) {
    const color = r.g.op === 'NOT' ? COLORS.purple : r.g.op === 'AND' ? COLORS.blue : COLORS.amber;
    const label = OP_LABEL[r.g.op] || r.g.op;
    html += `<tr class="${selSignal === r.g.name ? 'on' : ''}"><td class="mono">${r.g.name}</td>
      <td class="c" style="color:${color}">${label}</td>
      <td class="mono muted">${r.g.in.join(' · ')}</td><td class="c mono">${r.depth}</td>
      <td class="r mono" style="color:${COLORS.green};letter-spacing:.1em">${cols[r.g.name] || ''}</td></tr>`;
  }
  if (!rows.length) html += '<tr><td colspan="5" class="empty-cell">Нет элементов этого типа</td></tr>';
  setHTML('gates', html + '</tbody>');
}

/* ------------------------------- перебор ------------------------------- */
export function renderBench(S) {
  const state = S.bench;
  const loading = byId('bloading');
  if (loading) loading.classList.toggle('show', state.loading);
  const run = byId('brun'); if (run) run.disabled = state.loading;
  if (state.loading) {
    setHTML('finding', 'Идёт перебор: для 2 → 3 это 1 680 инъекций и семь реализаций на каждую.');
    return;
  }
  const data = state.data;
  if (!data) return;
  let html = '<thead><tr><th>Реализация</th><th class="w-n c">Схем</th><th class="w-cost r">Всего элементов</th>' +
    '<th class="w-n r">Среднее</th><th class="w-check c">Эталон</th><th class="w-status c">В минимуме</th><th class="w-check c">Провода</th></tr></thead><tbody>';
  for (const row of data.rows) {
    if (!row.count) {
      html += `<tr><td>${esc(row.label)}</td><td colspan="6" class="muted">не вычислялось</td></tr>`;
      continue;
    }
    const ref = row.ref === null || row.ref === undefined ? '<span class="muted">—</span>'
      : `<span class="tag ${row.ref_match ? 'tag-ok' : 'tag-warn'}">${row.ref.toFixed(2)}</span>`;
    html += `<tr><td>${esc(row.label)}</td><td class="c mono">${row.count}</td><td class="r mono">${row.total}</td>
      <td class="r mono">${row.avg.toFixed(3)}</td><td class="c">${ref}</td>
      <td class="c mono">${row.optimal_pct === null || row.optimal_pct === undefined ? '—' : row.optimal_pct.toFixed(1) + '%'}</td>
      <td class="c mono">${row.wires}</td></tr>`;
  }
  setHTML('btable', html + '</tbody>');
  setHTML('hdist', histSVG(data.exact_distribution, 'элементов'));
  setHTML('hexc', histSVG(data.excess_distribution, 'лишних'));
  setHTML('finding', esc(data.finding));
  const time = byId('btime');
  if (time) time.textContent = `${data.duration_s.toFixed(2)} с`;
  const prog = byId('bprog'); if (prog) prog.style.width = '100%';
}

function histSVG(obj, label) {
  const keys = Object.keys(obj || {}).map(Number).sort((a, b) => a - b);
  if (!keys.length) return '<div class="stage-empty">Нет данных</div>';
  const max = Math.max(...keys.map(k => obj[k]));
  const W = 420, H = 180, PAD = 28;
  const bw = Math.min(52, (W - PAD * 2) / keys.length - 8);
  const hues = [COLORS.blue, COLORS.green, COLORS.purple, COLORS.amber, COLORS.teal, COLORS.red, COLORS.olive, '#f6aea9'];
  let svg = `<svg class="chart" viewBox="0 0 ${W} ${H}" preserveAspectRatio="xMidYMid meet" xmlns="http://www.w3.org/2000/svg" font-family="Roboto Mono, monospace">`;
  svg += `<line x1="${PAD}" y1="${H - 30}" x2="${W - 6}" y2="${H - 30}" stroke="${COLORS.line}"/>`;
  keys.forEach((k, i) => {
    const value = obj[k];
    const x = PAD + i * ((W - PAD * 2) / keys.length);
    const h = (H - 62) * value / max, y = H - 30 - h;
    svg += `<rect class="bar" x="${x}" y="${y}" width="${bw}" height="${Math.max(h, 2)}" rx="3" fill="${hues[i % hues.length]}"/>
      <text x="${x + bw / 2}" y="${y - 7}" fill="${COLORS.text}" font-size="11" text-anchor="middle">${value}</text>
      <text x="${x + bw / 2}" y="${H - 12}" fill="${COLORS.dim}" font-size="10.5" text-anchor="middle">${k}</text>`;
  });
  svg += `<text x="${W - 6}" y="14" fill="${COLORS.dim2}" font-size="9.5" text-anchor="end">${esc(label)}</text>`;
  return svg + '</svg>';
}

/* -------------------------------- панель -------------------------------- */
export function renderDrawer(S) {
  const drawer = byId('drawer'), scrim = byId('scrim');
  if (!drawer) return;
  drawer.classList.toggle('open', S.drawer.open);
  if (scrim) scrim.classList.toggle('show', S.drawer.open);
  drawer.setAttribute('aria-hidden', S.drawer.open ? 'false' : 'true');
  if (!S.drawer.open) return;
  const d = S.drawer.data;
  byId('dtitle').textContent = S.drawer.mode === 'create' ? 'Новая схема' : 'Правка схемы';
  byId('dname').value = d.name;
  byId('dn').value = d.n;
  byId('dm').value = d.m;
  byId('danf').value = d.anf.map(row => row.join(' ')).join('\n');
  byId('ddelete').style.display = S.drawer.mode === 'edit' ? '' : 'none';
  byId('derr').textContent = '';
}
