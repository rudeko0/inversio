// web/js/app.js
import { Api } from './api.js';
import {
  ALGOS, PRESETS, OP_LABEL, esc, anfFromMap, mapFromAnf, identityAnf,
  renderHeader, renderLibrary, renderEditor, renderAnalysis,
  renderPipeline, renderInvert, renderBench, renderDrawer, visibleCircuits,
  applySelection, positionInk,
} from './render.js';

const byId = id => document.getElementById(id);
const VIEWS_KEY = 'inversio.views';
const ORDER_KEY = 'inversio.order';
const escAttr = s => String(s).replace(/&/g, '&amp;').replace(/"/g, '&quot;').replace(/</g, '&lt;');
const missingIds = new Set();

function on(id, type, handler, options) {
  const el = byId(id);
  if (!el) { missingIds.add(id); return null; }
  el.addEventListener(type, handler, options);
  return el;
}

function reportMissing() {
  if (!missingIds.size) return;
  const list = Array.from(missingIds).join(', ');
  console.error('[INVERSIO] нет элементов:', list);
  showError(`В разметке не найдены элементы: ${list}. Часть управления отключена.`);
}

const S = {
  circuits: [], analysisCache: {},
  current: null,
  draft: { name: 'Бит чётности', n: 2, m: 3, anf: anfFromMap([0, 3, 6, 5], 2, 3) },
  analysis: null, invert: null,
  mode: 'anf', model: 'gates', useDC: true, perOutput: true, limit: 6, speed: 1,
  algos: { dnf: true, qm: true, exact: true },
  guides: true, dense: false,
  step: 0, kout: 0, active: 'exact', gfilter: 'all', gsort: 'idx', playing: false,
  selectedNode: null,
  lib: { q: '', filter: 'all', sort: 'updated', sel: new Set(), order: [], dragId: null },
  drawer: { open: false, mode: 'create', data: null },
  bench: { loading: false, data: null, caseKey: '2-3' },
  dirty: false, busy: false, undo: null,
};

/* --------------------------- кастомные select --------------------------- */
function initCustomSelects() {
  document.querySelectorAll('select').forEach(sel => {
    if (sel.dataset.custom) return;
    sel.dataset.custom = '1';
    const wrap = document.createElement('div');
    wrap.className = 'selwrap ' + (sel.className || '');
    sel.className = '';
    sel.parentNode.insertBefore(wrap, sel);
    wrap.appendChild(sel);
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'selbtn';
    btn.setAttribute('aria-haspopup', 'listbox');
    btn.setAttribute('aria-expanded', 'false');
    btn.innerHTML = '<span class="lbl"></span>' +
      '<svg class="arrow" viewBox="0 0 12 8" fill="none" aria-hidden="true">' +
      '<path d="M1 1.5L6 6.5L11 1.5" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/></svg>';
    const menu = document.createElement('div');
    menu.className = 'selmenu';
    menu.setAttribute('role', 'listbox');
    wrap.appendChild(btn);
    wrap.appendChild(menu);
    wrap._sel = sel; wrap._btn = btn; wrap._menu = menu;
    btn.addEventListener('click', () => (menu.classList.contains('open') ? closeSelect(wrap) : openSelect(wrap)));
    menu.addEventListener('click', e => {
      const opt = e.target.closest('button[data-v]');
      if (!opt) return;
      sel.value = opt.dataset.v;
      sel.dispatchEvent(new Event('change', { bubbles: true }));
      syncSelect(wrap);
      closeSelect(wrap);
      btn.focus();
    });
    menu.addEventListener('keydown', e => {
      if (e.key === 'Escape') { e.stopPropagation(); closeSelect(wrap); btn.focus(); }
    });
    btn.addEventListener('keydown', e => {
      if (e.key === 'ArrowDown' || e.key === 'Enter' || e.key === ' ') { e.preventDefault(); openSelect(wrap); }
      else if (e.key === 'Escape') closeSelect(wrap);
    });
    syncSelect(wrap);
  });
  document.addEventListener('click', e => {
    if (e.target.closest('.selwrap')) return;
    document.querySelectorAll('.selwrap').forEach(w => closeSelect(w));
  });
}

function openSelect(wrap) {
  const { _sel: sel, _btn: btn, _menu: menu } = wrap;
  if (sel.disabled) return;
  menu.innerHTML = Array.from(sel.options).map(o =>
    `<button type="button" role="option" data-v="${escAttr(o.value)}" aria-selected="${o.selected ? 'true' : 'false'}">${esc(o.text)}</button>`).join('');
  menu.classList.add('open');
  btn.setAttribute('aria-expanded', 'true');
  const cur = menu.querySelector('[aria-selected="true"]') || menu.querySelector('button');
  if (cur) cur.focus();
}

function closeSelect(wrap) {
  if (!wrap._menu) return;
  wrap._menu.classList.remove('open');
  wrap._btn.setAttribute('aria-expanded', 'false');
}

function syncSelect(wrap) {
  const { _sel: sel, _btn: btn } = wrap;
  if (!sel || !btn) return;
  const opt = sel.options[sel.selectedIndex];
  btn.querySelector('.lbl').textContent = opt ? opt.text : '';
  btn.disabled = sel.disabled;
}

function syncSelects() {
  document.querySelectorAll('.selwrap').forEach(syncSelect);
}

/* --------------- гарантия редактируемости степперов --------------- */
// Если в разметке остался span (старая версия index.html), заменяем его
// на настоящий input до навешивания обработчиков.
function normalizeSteppers() {
  [['nd', 'n', 'Число входов'], ['md', 'm', 'Число выходов']].forEach(([id, key, label]) => {
    const el = byId(id);
    if (!el) { missingIds.add(id); return; }
    if (el.tagName === 'INPUT') return;
    const input = document.createElement('input');
    input.type = 'text';
    input.inputMode = 'numeric';
    input.autocomplete = 'off';
    input.maxLength = 1;
    input.id = id;
    input.className = el.className || 'stepper-val';
    input.setAttribute('aria-label', label);
    input.value = String(S.draft[key]);
    el.replaceWith(input);
  });
}

/* ------------------------------- утилиты ------------------------------- */
let toastTimer = null;
function toast(message, withUndo = false) {
  const box = byId('toast'), text = byId('toastmsg'), undo = byId('undo');
  if (!box || !text) { console.info('[INVERSIO]', message); return; }
  text.textContent = message;
  if (undo) undo.style.display = withUndo ? '' : 'none';
  box.classList.add('show');
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => box.classList.remove('show'), withUndo ? 8000 : 3000);
}

function showError(message) {
  const bar = byId('errbar');
  if (!bar) { console.error('[INVERSIO]', message); return; }
  bar.textContent = message;
  bar.classList.add('show');
  setTimeout(() => bar.classList.remove('show'), 9000);
}

window.addEventListener('error', e => showError('Ошибка интерфейса: ' + e.message));
window.addEventListener('unhandledrejection', e => showError('Ошибка запроса: ' + ((e.reason && e.reason.message) || e.reason)));

function applyDim(key, value) {
  S.draft[key] = value;
  S.draft.anf = identityAnf(S.draft.n, S.draft.m);
  if (S.kout >= S.draft.n) S.kout = 0;
  S.selectedNode = null;
  const ndEl = byId('nd'), mdEl = byId('md');
  if (ndEl) ndEl.value = String(S.draft.n);
  if (mdEl) mdEl.value = String(S.draft.m);
  renderAll(); schedulePersist(120);
}

function stepDim(key, delta) {
  const bounds = key === 'n' ? [1, 3] : [1, 4];
  const next = Math.min(bounds[1], Math.max(bounds[0], S.draft[key] + delta));
  if (next === S.draft[key]) return;
  applyDim(key, next);
}

function pipeline() { renderPipeline(S); syncSelects(); }

function renderAll() {
  renderHeader(S); renderLibrary(S); renderEditor(S); renderAnalysis(S);
  pipeline(); renderInvert(S); renderBench(S); renderDrawer(S);
  syncSelects();
}

function upsert(circuit) {
  const i = S.circuits.findIndex(c => c.id === circuit.id);
  if (i >= 0) S.circuits[i] = circuit;
  else { S.circuits.unshift(circuit); S.lib.order.unshift(circuit.id); saveOrder(); }
}

function saveOrder() {
  try { localStorage.setItem(ORDER_KEY, JSON.stringify(S.lib.order)); } catch (_) { }
}

function syncOrder() {
  const ids = S.circuits.map(c => c.id);
  S.lib.order = S.lib.order.filter(id => ids.includes(id));
  ids.forEach(id => { if (!S.lib.order.includes(id)) S.lib.order.push(id); });
  saveOrder();
}

function syncSwitch(id, value) {
  const el = byId(id);
  if (!el) return;
  el.classList.toggle('on', value);
  el.setAttribute('aria-checked', value ? 'true' : 'false');
}

function setText(id, value) { const el = byId(id); if (el) el.textContent = value; }

const markActive = (selector, predicate) =>
  document.querySelectorAll(selector).forEach(el => el.classList.toggle('on', predicate(el)));

/* ------------------------------ загрузка ------------------------------ */
async function loadAnalysisFor(circuit) {
  try { S.analysisCache[circuit.id] = await Api.analysis(circuit.id); } catch (_) { }
}

let analysisRequestRevision = 0;
let invertRequestRevision = 0;
let openRequestRevision = 0;
let draftRevision = 0;
let draftContextRevision = 0;

async function refreshAnalysis() {
  if (!S.current) {
    analysisRequestRevision += 1;
    invertRequestRevision += 1;
    S.analysis = null;
    S.invert = null;
    renderAll();
    return;
  }

  const circuitId = S.current.id;
  const requestRevision = ++analysisRequestRevision;

  try {
    const analysis = await Api.analysis(circuitId);
    if (requestRevision !== analysisRequestRevision || S.current?.id !== circuitId) return;

    S.analysis = analysis;
    S.analysisCache[circuitId] = analysis;
    renderHeader(S); renderAnalysis(S); pipeline(); renderLibrary(S);

    if (analysis.injective) {
      await runInvert(circuitId);
    } else {
      invertRequestRevision += 1;
      S.invert = null;
      S.selectedNode = null;
      renderInvert(S);
    }
  } catch (e) {
    if (requestRevision === analysisRequestRevision && S.current?.id === circuitId) {
      showError('Анализ: ' + e.message);
    }
  }
}

async function runInvert(expectedCircuitId = null) {
  const circuitId = expectedCircuitId || (S.current && S.current.id);
  const requestRevision = ++invertRequestRevision;
  if (!circuitId || !S.current || S.current.id !== circuitId || !S.analysis || !S.analysis.injective) return;

  const algorithms = ALGOS.filter(a => S.algos[a.id]).map(a => a.id);
  if (!algorithms.length) {
    S.invert = null;
    renderInvert(S);
    return;
  }

  try {
    const result = await Api.invert(circuitId, {
      algorithms, cost_model: S.model, use_dc: S.useDC,
      per_output_order: S.perOutput, limit: S.limit,
    });
    if (requestRevision !== invertRequestRevision || S.current?.id !== circuitId) return;

    S.invert = result;
    const activeResult = result.results.find(
      item => item.algorithm === S.active && item.status === 'ok'
    );
    if (!activeResult) {
      const firstValid = result.results.find(item => item.status === 'ok');
      S.active = firstValid ? firstValid.algorithm : 'dnf';
      S.selectedNode = null;
    }
    renderInvert(S); renderAnalysis(S);
  } catch (e) {
    if (requestRevision === invertRequestRevision && S.current?.id === circuitId) {
      showError('Синтез: ' + e.message);
    }
  }
}

let persistTimer = null;
let persistPromise = null;

function schedulePersist(delay = 260) {
  S.dirty = true;
  draftRevision += 1;
  renderHeader(S);
  clearTimeout(persistTimer);
  persistTimer = setTimeout(() => { void persist(); }, delay);
}

async function persist() {
  clearTimeout(persistTimer);
  persistTimer = null;

  if (persistPromise) {
    const completed = await persistPromise;
    if (!completed) return false;
    return S.dirty ? persist() : true;
  }

  if (!S.dirty) return true;

  let retryAfterSuccess = false;
  persistPromise = (async () => {
    let lastSaved = null;

    try {
      do {
        const revisionAtStart = draftRevision;
        const contextAtStart = draftContextRevision;
        const targetId = S.current ? S.current.id : null;
        const payload = {
          name: S.draft.name || 'Без имени',
          n: S.draft.n,
          m: S.draft.m,
          anf: S.draft.anf.map(row => row.slice()),
        };

        S.busy = true;
        renderHeader(S);

        const saved = targetId
          ? await Api.update(targetId, payload)
          : await Api.create(payload);
        lastSaved = saved;

        const sameDraftContext = contextAtStart === draftContextRevision;
        const sameTarget = targetId
          ? S.current?.id === targetId
          : S.current === null;

        // Запись уже создана/обновлена на сервере — сохраняем её в библиотеке
        // даже тогда, когда пользователь успел перейти к другому черновику.
        upsert(saved);
        if (sameDraftContext && sameTarget) {
          S.current = saved;
        }

        if (!sameDraftContext) {
          // Пользователь уже переключился на другой черновик.
          retryAfterSuccess = S.dirty;
          break;
        }

        if (revisionAtStart === draftRevision) {
          S.dirty = false;
          break;
        }

        // Пока запрос выполнялся, черновик изменился. Повторяем сохранение
        // уже на тот же идентификатор, используя самое новое состояние.
        S.dirty = true;
      } while (S.dirty);

      if (lastSaved && S.current?.id === lastSaved.id) {
        renderHeader(S);
        renderLibrary(S);
        await refreshAnalysis();
      }
      return true;
    } catch (e) {
      showError('Сохранение: ' + e.message);
      return false;
    } finally {
      S.busy = false;
      renderHeader(S);
    }
  })();

  try {
    return await persistPromise;
  } finally {
    persistPromise = null;
    if (retryAfterSuccess && S.dirty && !persistTimer) {
      persistTimer = setTimeout(() => { void persist(); }, 0);
    }
  }
}

async function openCircuit(id) {
  const requestRevision = ++openRequestRevision;

  try {
    while (requestRevision === openRequestRevision) {
      if (S.dirty || persistTimer || persistPromise) {
        const saved = await persist();
        if (!saved) throw new Error('Не удалось сохранить текущие изменения.');
      }

      const contextAtStart = draftContextRevision;
      const revisionAtStart = draftRevision;
      const circuit = await Api.get(id);

      if (requestRevision !== openRequestRevision) return;

      // Пока загружалась схема, пользователь мог продолжить редактирование.
      // В таком случае сначала сохраняем его изменения и повторяем загрузку.
      if (
        S.dirty || persistTimer || persistPromise ||
        contextAtStart !== draftContextRevision || revisionAtStart !== draftRevision
      ) {
        continue;
      }

      draftContextRevision += 1;
      S.current = circuit;
      S.analysis = null;
      S.invert = null;
      S.draft = {
        name: circuit.name,
        n: circuit.n,
        m: circuit.m,
        anf: circuit.anf.map(row => row.slice()),
      };
      S.dirty = false;
      S.step = 0;
      S.kout = 0;
      S.selectedNode = null;

      await refreshAnalysis();
      if (requestRevision !== openRequestRevision) return;
      renderAll();
      const section = byId('scheme');
      if (section) section.scrollIntoView({ behavior: 'smooth', block: 'start' });
      return;
    }
  } catch (e) {
    if (requestRevision === openRequestRevision) showError('Открытие: ' + e.message);
  }
}

async function seedLibrary() {
  const existing = await Api.list();
  if (existing.length) {
    S.circuits = existing;
    syncOrder();
    await Promise.all(existing.map(loadAnalysisFor));
    return existing[0];
  }
  const created = [];
  for (const preset of PRESETS) {
    const circuit = await Api.create({
      name: preset.name, n: preset.n, m: preset.m,
      anf: anfFromMap(preset.map, preset.n, preset.m),
    });
    created.push(circuit);
  }
  S.circuits = created;
  syncOrder();
  await Promise.all(created.map(loadAnalysisFor));
  return created[0];
}

/* ------------------------------ удаление ------------------------------ */
async function deleteCircuits(ids) {
  if (S.current && ids.includes(S.current.id) && (S.dirty || persistTimer || persistPromise)) {
    const saved = await persist();
    if (!saved) return;
  }

  const backup = S.circuits.filter(c => ids.includes(c.id)).map(c => ({ ...c }));
  const orderBackup = S.lib.order.slice();
  S.circuits = S.circuits.filter(c => !ids.includes(c.id));
  ids.forEach(id => { S.lib.sel.delete(id); delete S.analysisCache[id]; });
  syncOrder();
  if (S.current && ids.includes(S.current.id)) {
    draftContextRevision += 1;
    analysisRequestRevision += 1;
    invertRequestRevision += 1;
    openRequestRevision += 1;
    S.current = null; S.analysis = null; S.invert = null; S.selectedNode = null;
  }
  renderAll();
  try {
    await Promise.all(ids.map(id => Api.remove(id)));
    S.undo = { records: backup, order: orderBackup };
    toast(`Удалено: ${ids.length}`, true);
  } catch (e) {
    S.circuits = backup.concat(S.circuits);
    S.lib.order = orderBackup;
    renderAll();
    showError('Удаление: ' + e.message);
  }
}

async function restoreUndo() {
  if (!S.undo) return;
  const { records, order } = S.undo;
  S.undo = null;
  const box = byId('toast');
  if (box) box.classList.remove('show');
  for (const record of records) {
    try {
      const restored = await Api.create({ name: record.name, n: record.n, m: record.m, anf: record.anf });
      S.circuits.unshift(restored);
      await loadAnalysisFor(restored);
    } catch (e) { showError('Восстановление: ' + e.message); }
  }
  syncOrder();
  if (order) {
    const known = S.circuits.map(c => c.id);
    S.lib.order = order.filter(id => known.includes(id));
    syncOrder();
  }
  renderAll();
  toast('Схемы восстановлены');
}

/* ------------------------------- панель ------------------------------- */
function openDrawer(mode, circuit) {
  if (!byId('drawer')) { showError('Панель #drawer отсутствует в разметке.'); return; }
  S.drawer = {
    open: true, mode,
    data: circuit
      ? { id: circuit.id, name: circuit.name, n: circuit.n, m: circuit.m, anf: circuit.anf.map(r => r.slice()) }
      : { id: null, name: 'Новая схема', n: 2, m: 2, anf: identityAnf(2, 2) },
  };
  renderDrawer(S);
  syncSelects();
  setTimeout(() => { const el = byId('dname'); if (el) el.focus(); }, 140);
}

function closeDrawer() { S.drawer.open = false; renderDrawer(S); }

function readDrawerForm() {
  const nameEl = byId('dname'), nEl = byId('dn'), mEl = byId('dm'), anfEl = byId('danf');
  if (!nameEl || !nEl || !mEl || !anfEl) throw new Error('Форма недоступна');
  const name = nameEl.value.trim() || 'Без имени';
  const n = parseInt(nEl.value, 10), m = parseInt(mEl.value, 10);
  const lines = anfEl.value.trim().split('\n').map(l => l.trim()).filter(Boolean);
  if (lines.length !== m) throw new Error(`Нужно строк: ${m}, получено ${lines.length}`);
  const anf = lines.map((line, i) => {
    const values = line.split(/[\s,]+/).map(Number);
    if (values.length !== 2 ** n) throw new Error(`Строка ${i + 1}: нужна длина ${2 ** n}`);
    if (values.some(v => v !== 0 && v !== 1)) throw new Error(`Строка ${i + 1}: только 0 и 1`);
    return values;
  });
  return { name, n, m, anf };
}

async function saveDrawer() {
  const mode = S.drawer.mode, id = S.drawer.data.id;
  try {
    const payload = readDrawerForm();
    if (mode === 'edit' && S.current?.id === id && (S.dirty || persistTimer || persistPromise)) {
      const currentSaved = await persist();
      if (!currentSaved) throw new Error('Не удалось сохранить текущие изменения.');
    }
    const saved = mode === 'edit' ? await Api.update(id, payload) : await Api.create(payload);
    upsert(saved);
    await loadAnalysisFor(saved);
    closeDrawer();
    renderLibrary(S);
    toast(mode === 'edit' ? 'Схема обновлена' : 'Схема создана');
    if (mode === 'edit' && S.current && S.current.id === saved.id) await openCircuit(saved.id);
  } catch (e) { setText('derr', e.message); }
}

/* ------------------------------- перебор ------------------------------- */
async function runBenchmark() {
  if (S.bench.loading) return;
  S.bench.loading = true;
  const prog = byId('bprog');
  if (prog) prog.style.width = '35%';
  renderBench(S);
  const started = performance.now();
  const timer = setInterval(() => setText('btime', ((performance.now() - started) / 1000).toFixed(1) + ' с'), 100);
  try {
    S.bench.data = await Api.benchmark(S.bench.caseKey);
    S.bench.loading = false;
    clearInterval(timer);
    renderBench(S);
    toast(`Перебор завершён: ${S.bench.data.total} преобразований`);
  } catch (e) {
    S.bench.loading = false;
    clearInterval(timer);
    renderBench(S);
    showError('Перебор: ' + e.message);
  }
}

/* ------------------------------- экспорт ------------------------------- */
function download(name, text, type) {
  const blob = new Blob([text], { type });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url; a.download = name;
  document.body.appendChild(a); a.click();
  setTimeout(() => { URL.revokeObjectURL(url); a.remove(); }, 400);
}

function exportJSON() {
  const payload = {
    circuit: S.current, draft: S.draft, analysis: S.analysis,
    options: { cost_model: S.model, use_dc: S.useDC, per_output_order: S.perOutput, limit: S.limit },
    inversion: S.invert, selected_node: S.selectedNode,
  };
  download(`inversio-${S.draft.n}x${S.draft.m}.json`, JSON.stringify(payload, null, 2), 'application/json');
  toast('JSON выгружен');
}

function exportSVG() {
  const wrap = byId('dag');
  const svg = wrap && wrap.querySelector('svg');
  if (!svg) { toast('Граф не построен'); return; }
  const clone = svg.cloneNode(true);
  clone.setAttribute('xmlns', 'http://www.w3.org/2000/svg');
  download('inversio-graph.svg', '<?xml version="1.0" encoding="UTF-8"?>\n' + clone.outerHTML, 'image/svg+xml');
  toast('SVG выгружен');
}

/* ------------------------------ построение ------------------------------ */
let playTimer = null;
function startPlay() {
  stopPlay();
  S.playing = true;
  setText('play', 'Пауза');
  const tick = () => {
    if (!S.playing) return;
    S.step = (S.step + 1) % 5;
    pipeline();
    playTimer = setTimeout(tick, 1700 / S.speed);
  };
  playTimer = setTimeout(tick, 900 / S.speed);
}

function stopPlay() {
  S.playing = false;
  clearTimeout(playTimer);
  setText('play', 'Проиграть');
}

/* ------------------------------- события ------------------------------- */
function bindEditorAndSynthesisEvents() {

  document.querySelectorAll('[data-step-arg]').forEach(btn => {
    btn.addEventListener('click', () => stepDim(btn.dataset.stepArg, parseInt(btn.dataset.d, 10)));
  });

  [['nd', 'n', 1, 3], ['md', 'm', 1, 4]].forEach(([id, key, lo, hi]) => {
    on(id, 'input', e => {
      const digits = e.target.value.replace(/\D/g, '').slice(-1);
      e.target.value = digits;
      if (!digits) return;
      const value = Math.min(hi, Math.max(lo, parseInt(digits, 10)));
      if (value === S.draft[key]) return;
      applyDim(key, value);
    });
    on(id, 'blur', e => { e.target.value = String(S.draft[key]); });
    on(id, 'focus', e => { e.target.select(); });
    on(id, 'keydown', e => {
      if (e.key === 'Enter') { e.preventDefault(); e.target.blur(); }
      else if (e.key === 'ArrowUp') { e.preventDefault(); stepDim(key, 1); }
      else if (e.key === 'ArrowDown') { e.preventDefault(); stepDim(key, -1); }
    });
  });

  on('nameinput', 'input', e => { S.draft.name = e.target.value; schedulePersist(420); });
  on('mode', 'change', e => { S.mode = e.target.value; renderHeader(S); renderEditor(S); });
  on('model', 'change', e => { S.model = e.target.value; renderHeader(S); runInvert(); });
  on('orderseg', 'click', e => {
    const btn = e.target.closest('button'); if (!btn) return;
    S.perOutput = btn.dataset.per === '1';
    markActive('#orderseg button', b => b === btn);
    runInvert();
  });
  on('dctog', 'click', () => { S.useDC = !S.useDC; syncSwitch('dctog', S.useDC); runInvert(); });
  on('limit', 'input', e => { S.limit = parseInt(e.target.value, 10); setText('lv', S.limit); runInvert(); });
  on('speed', 'input', e => { S.speed = parseFloat(e.target.value); setText('sv', S.speed.toFixed(1) + '×'); });
  on('algos', 'click', e => {
    const el = e.target.closest('.check'); if (!el) return;
    const id = el.dataset.a;
    if (S.algos[id] && Object.values(S.algos).filter(Boolean).length === 1) {
      toast('Нужен хотя бы один алгоритм'); return;
    }
    S.algos[id] = !S.algos[id];
    el.classList.toggle('off', !S.algos[id]);
    runInvert();
  });
  on('gridtog', 'click', () => { S.guides = !S.guides; syncSwitch('gridtog', S.guides); renderInvert(S); });
  on('densetog', 'click', () => {
    S.dense = !S.dense;
    document.body.classList.toggle('dense', S.dense);
    syncSwitch('densetog', S.dense);
    renderInvert(S); positionInk();
  });
  ['dctog', 'gridtog', 'densetog'].forEach(id => {
    on(id, 'keydown', e => {
      if (e.key === ' ' || e.key === 'Enter') { e.preventDefault(); e.currentTarget.click(); }
    });
  });

  on('presets', 'click', e => {
    const btn = e.target.closest('[data-p]'); if (!btn) return;
    const preset = PRESETS.find(p => p.key === btn.dataset.p); if (!preset) return;
    draftContextRevision += 1;
    S.draft = { name: preset.name, n: preset.n, m: preset.m, anf: anfFromMap(preset.map, preset.n, preset.m) };
    S.current = null; S.analysis = null; S.invert = null; S.step = 0; S.kout = 0; S.selectedNode = null;
    markActive('#presets [data-p]', x => x === btn);
    renderAll(); schedulePersist(60);
  });

  on('editor', 'click', e => {
    const anfCell = e.target.closest('[data-anf]');
    const ttCell = e.target.closest('[data-tt]');
    if (anfCell) {
      const [j, i] = anfCell.dataset.anf.split(',').map(Number);
      S.draft.anf[j][i] ^= 1;
      renderEditor(S); schedulePersist();
    } else if (ttCell) {
      const [j, x] = ttCell.dataset.tt.split(',').map(Number);
      const map = mapFromAnf(S.draft.anf, S.draft.n);
      map[x] ^= 1 << (S.draft.m - 1 - j);
      S.draft.anf = anfFromMap(map, S.draft.n, S.draft.m);
      renderEditor(S); schedulePersist();
    }
  });

  on('savebtn', 'click', async () => {
    const saved = await persist();
    if (saved && !S.dirty) toast('Схема сохранена');
  });
  on('rand', 'click', () => {
    const N = 1 << S.draft.n, M = 1 << S.draft.m;
    const pool = Array.from({ length: M }, (_, i) => i);
    for (let i = pool.length - 1; i > 0; i--) {
      const j = Math.floor(Math.random() * (i + 1));
      [pool[i], pool[j]] = [pool[j], pool[i]];
    }
    draftContextRevision += 1;
    S.draft.anf = anfFromMap(pool.slice(0, N), S.draft.n, S.draft.m);
    S.draft.name = 'Случайная ' + S.draft.n + '→' + S.draft.m;
    S.current = null; S.analysis = null; S.invert = null; S.selectedNode = null;
    markActive('#presets [data-p]', () => false);
    renderAll(); schedulePersist(60);
    toast('Случайная схема построена');
  });
  on('reset', 'click', () => {
    const preset = PRESETS[0];
    draftContextRevision += 1;
    S.draft = { name: preset.name, n: preset.n, m: preset.m, anf: anfFromMap(preset.map, preset.n, preset.m) };
    S.current = null; S.analysis = null; S.invert = null; S.step = 0; S.kout = 0; S.selectedNode = null;
    S.model = 'gates'; S.useDC = true; S.perOutput = true; S.limit = 6;
    const model = byId('model'), limit = byId('limit');
    if (model) model.value = 'gates';
    if (limit) limit.value = 6;
    syncSwitch('dctog', true);
    markActive('#orderseg button', b => b.dataset.per === '1');
    markActive('#presets [data-p]', x => x.dataset.p === preset.key);
    renderAll(); schedulePersist(60);
    toast('Параметры сброшены');
  });
  on('expjson', 'click', exportJSON);
  on('expsvg', 'click', exportSVG);
}

function bindLibraryEvents() {
  on('libsearch', 'input', e => { S.lib.q = e.target.value; renderHeader(S); renderLibrary(S); });
  on('libsearch', 'keydown', e => {
    if (e.key === 'Enter') { const s = byId('library'); if (s) s.scrollIntoView({ behavior: 'smooth', block: 'start' }); }
  });
  on('searchclear', 'click', () => {
    S.lib.q = '';
    const input = byId('libsearch');
    if (input) { input.value = ''; input.focus(); }
    renderHeader(S); renderLibrary(S);
  });
  on('libfilter', 'click', e => {
    const btn = e.target.closest('[data-f]'); if (!btn) return;
    S.lib.filter = btn.dataset.f;
    markActive('#libfilter [data-f]', x => x === btn);
    renderLibrary(S);
  });
  on('libsort', 'change', e => { S.lib.sort = e.target.value; renderLibrary(S); });
  on('libview', 'change', e => {
    const views = JSON.parse(localStorage.getItem(VIEWS_KEY) || '{}');
    const view = views[e.target.value];
    if (!view) return;
    S.lib.filter = view.filter; S.lib.sort = view.sort; S.lib.q = view.q || '';
    const search = byId('libsearch'), sort = byId('libsort');
    if (search) search.value = S.lib.q;
    if (sort) sort.value = S.lib.sort;
    markActive('#libfilter [data-f]', x => x.dataset.f === S.lib.filter);
    renderHeader(S); renderLibrary(S); syncSelects();
  });
  on('saveview', 'click', () => {
    const views = JSON.parse(localStorage.getItem(VIEWS_KEY) || '{}');
    const name = `Вид ${Object.keys(views).length + 1}`;
    views[name] = { filter: S.lib.filter, sort: S.lib.sort, q: S.lib.q };
    localStorage.setItem(VIEWS_KEY, JSON.stringify(views));
    fillViews(name);
    toast(`Вид «${name}» сохранён`);
  });
  on('newbtn', 'click', () => openDrawer('create'));

  on('libtable', 'click', e => {
    const open = e.target.closest('[data-open]');
    const dup = e.target.closest('[data-dup]');
    const del = e.target.closest('[data-del]');
    const sel = e.target.closest('[data-sel]');
    if (open) { openCircuit(open.dataset.open); return; }
    if (dup) {
      const source = S.circuits.find(c => c.id === dup.dataset.dup);
      if (!source) return;
      Api.create({ name: source.name + ' (копия)', n: source.n, m: source.m, anf: source.anf })
        .then(async created => {
          upsert(created); await loadAnalysisFor(created); renderLibrary(S); toast('Копия создана');
        })
        .catch(err => showError('Копия: ' + err.message));
      return;
    }
    if (del) { deleteCircuits([del.dataset.del]); return; }
    if (sel) {
      const id = sel.dataset.sel;
      if (sel.checked) S.lib.sel.add(id); else S.lib.sel.delete(id);
      renderLibrary(S); return;
    }
    if (e.target.id === 'selall') {
      const rows = visibleCircuits(S);
      if (e.target.checked) rows.forEach(c => S.lib.sel.add(c.id));
      else rows.forEach(c => S.lib.sel.delete(c.id));
      renderLibrary(S);
    }
  });
  on('libtable', 'dblclick', e => {
    const row = e.target.closest('[data-row]');
    if (!row) return;
    const circuit = S.circuits.find(c => c.id === row.dataset.row);
    if (circuit) openDrawer('edit', circuit);
  });

  on('libtable', 'dragstart', e => {
    const row = e.target.closest('[data-row]');
    if (!row || S.lib.sort !== 'manual') { e.preventDefault(); return; }
    S.lib.dragId = row.dataset.row;
    row.classList.add('dragging');
    if (e.dataTransfer) {
      e.dataTransfer.effectAllowed = 'move';
      try { e.dataTransfer.setData('text/plain', row.dataset.row); } catch (_) { }
    }
  });
  on('libtable', 'dragover', e => {
    if (!S.lib.dragId) return;
    e.preventDefault();
    const row = e.target.closest('[data-row]');
    document.querySelectorAll('#libtable tr.drag-over').forEach(r => r.classList.remove('drag-over'));
    if (row && row.dataset.row !== S.lib.dragId) row.classList.add('drag-over');
  });
  on('libtable', 'drop', e => {
    if (!S.lib.dragId) return;
    e.preventDefault();
    const row = e.target.closest('[data-row]');
    const from = S.lib.dragId, to = row && row.dataset.row;
    if (to && to !== from) {
      const order = S.lib.order.slice();
      const fi = order.indexOf(from), ti = order.indexOf(to);
      if (fi >= 0 && ti >= 0) {
        order.splice(fi, 1);
        order.splice(ti, 0, from);
        S.lib.order = order;
        saveOrder();
      }
    }
    S.lib.dragId = null;
    renderLibrary(S);
  });
  on('libtable', 'dragend', () => {
    S.lib.dragId = null;
    document.querySelectorAll('#libtable tr.drag-over').forEach(r => r.classList.remove('drag-over'));
    document.querySelectorAll('#libtable tr.dragging').forEach(r => r.classList.remove('dragging'));
  });

  on('bulkdel', 'click', () => { if (S.lib.sel.size) deleteCircuits(Array.from(S.lib.sel)); });
  on('bulkclear', 'click', () => { S.lib.sel.clear(); renderLibrary(S); });
  on('undo', 'click', restoreUndo);
}

function bindPipelineEvents() {
  on('steps', 'click', e => {
    const btn = e.target.closest('[data-step]'); if (!btn) return;
    S.step = parseInt(btn.dataset.step, 10); stopPlay(); pipeline();
  });
  on('prev', 'click', () => { S.step = Math.max(0, S.step - 1); stopPlay(); pipeline(); });
  on('next', 'click', () => { S.step = Math.min(4, S.step + 1); stopPlay(); pipeline(); });
  on('play', 'click', () => { S.playing ? stopPlay() : startPlay(); });
  on('kout', 'change', e => { S.kout = parseInt(e.target.value, 10); pipeline(); });
}

function bindVisualizationEvents() {
  on('cmp', 'click', e => {
    const row = e.target.closest('[data-algo]'); if (!row) return;
    if (S.active !== row.dataset.algo) S.selectedNode = null;
    S.active = row.dataset.algo;
    renderInvert(S); renderAnalysis(S);
  });
  on('gfilter', 'click', e => {
    const btn = e.target.closest('[data-f]'); if (!btn) return;
    S.gfilter = btn.dataset.f;
    markActive('#gfilter [data-f]', x => x === btn);
    renderInvert(S);
  });
  on('gsort', 'change', e => { S.gsort = e.target.value; renderInvert(S); });
  const dag = byId('dag'), tip = byId('tip');
  if (dag && tip) {
    dag.addEventListener('mousemove', e => {
      const node = e.target.closest('[data-node]');
      if (!node || !dag._result) { tip.classList.remove('show'); return; }
      const signal = node.dataset.signal;
      const gate = dag._result.netlist.find(g => g.name === signal);
      let expr;
      if (gate) {
        const op = OP_LABEL[gate.op] || gate.op;
        expr = gate.op === 'NOT' ? `${op} ${gate.in[0]}` : gate.in.join(` ${op} `);
      } else {
        expr = node.dataset.node.startsWith('out:') ? 'выход ' + node.textContent.trim() : 'вход ' + signal;
      }
      const column = (dag._cols && dag._cols[signal]) || '';
      tip.innerHTML = `<b>${esc(signal)}</b> · ${esc(expr)}<br><span class="col">${column}</span><br><span class="muted">столбец на достижимых Y</span>`;
      const rect = dag.getBoundingClientRect();
      const host = dag.parentElement.getBoundingClientRect();
      tip.style.left = Math.max(6, Math.min(e.clientX - host.left + 16, host.width - 260)) + 'px';
      tip.style.top = (e.clientY - host.top + dag.scrollTop + 16) + 'px';
      tip.classList.add('show');
    });
    dag.addEventListener('mouseleave', () => tip.classList.remove('show'));
    dag.addEventListener('click', e => {
      const node = e.target.closest('[data-node]');
      if (!node) {
        if (S.selectedNode) { S.selectedNode = null; renderInvert(S); }
        return;
      }
      const key = node.dataset.node;
      S.selectedNode = S.selectedNode === key ? null : key;
      renderInvert(S);
      applySelection(S);
    });
  } else {
    if (!dag) missingIds.add('dag');
    if (!tip) missingIds.add('tip');
  }
}

function bindBenchmarkEvents() {
  on('bcase', 'change', e => { S.bench.caseKey = e.target.value; });
  on('brun', 'click', runBenchmark);
}

function bindDrawerEvents() {
  on('dclose', 'click', closeDrawer);
  on('dcancel', 'click', closeDrawer);
  on('scrim', 'click', closeDrawer);
  on('dsave', 'click', saveDrawer);
  on('ddelete', 'click', () => {
    const id = S.drawer.data && S.drawer.data.id;
    closeDrawer();
    if (id) deleteCircuits([id]);
  });
  const syncDrawerSize = () => {
    const nEl = byId('dn'), mEl = byId('dm'), anfEl = byId('danf');
    if (!nEl || !mEl || !anfEl) return;
    anfEl.value = identityAnf(parseInt(nEl.value, 10), parseInt(mEl.value, 10)).map(r => r.join(' ')).join('\n');
  };
  on('dn', 'change', syncDrawerSize);
  on('dm', 'change', syncDrawerSize);
}

function bindGlobalEvents() {
  document.addEventListener('keydown', e => {
    if (e.key === 'Escape') {
      const openMenu = document.querySelector('.selmenu.open');
      if (openMenu) { closeSelect(openMenu.parentElement); return; }
      if (S.drawer.open) { closeDrawer(); return; }
      if (S.selectedNode) { S.selectedNode = null; renderInvert(S); return; }
    }
    const tag = e.target.tagName;
    if (tag === 'INPUT' || tag === 'TEXTAREA') return;
    if (tag === 'BUTTON' && (e.key === 'Enter' || e.key === ' ')) return;
    if (e.key === 'ArrowRight') { S.step = Math.min(4, S.step + 1); stopPlay(); pipeline(); }
    if (e.key === 'ArrowLeft') { S.step = Math.max(0, S.step - 1); stopPlay(); pipeline(); }
  });

  let resizeRaf = null;
  window.addEventListener('resize', () => {
    if (resizeRaf) cancelAnimationFrame(resizeRaf);
    resizeRaf = requestAnimationFrame(positionInk);
  });

  const navObserver = new IntersectionObserver(entries => {
    entries.forEach(entry => {
      if (!entry.isIntersecting) return;
      document.querySelectorAll('#nav a').forEach(a =>
        a.classList.toggle('on', a.getAttribute('href') === '#' + entry.target.id));
    });
  }, { rootMargin: '-80px 0px -65% 0px', threshold: 0 });

  const revealObserver = new IntersectionObserver(entries => {
    entries.forEach(entry => {
      if (entry.isIntersecting) { entry.target.classList.add('in'); revealObserver.unobserve(entry.target); }
    });
  }, { rootMargin: '0px 0px -10% 0px', threshold: 0.02 });

  ['library', 'scheme', 'pipeline', 'compare', 'bench'].forEach(id => {
    const el = byId(id);
    if (!el) { missingIds.add(id); return; }
    navObserver.observe(el);
    revealObserver.observe(el);
  });
}

function bind() {
  bindEditorAndSynthesisEvents();
  bindLibraryEvents();
  bindPipelineEvents();
  bindVisualizationEvents();
  bindBenchmarkEvents();
  bindDrawerEvents();
  bindGlobalEvents();
}
function fillViews(selected) {
  const select = byId('libview');
  if (!select) { missingIds.add('libview'); return; }
  const views = JSON.parse(localStorage.getItem(VIEWS_KEY) || '{}');
  select.innerHTML = '<option value="">Сохранённые виды</option>' +
    Object.keys(views).map(name =>
      `<option value="${escAttr(name)}" ${name === selected ? 'selected' : ''}>${esc(name)}</option>`).join('');
  syncSelects();
}

/* -------------------------------- старт -------------------------------- */
async function init() {
  try { S.lib.order = JSON.parse(localStorage.getItem(ORDER_KEY) || '[]'); } catch (_) { S.lib.order = []; }
  const presets = byId('presets');
  if (presets) {
    presets.innerHTML = PRESETS.map(p =>
      `<button class="chip ${p.key === 'parity' ? 'on' : ''}" data-p="${p.key}">${esc(p.name)}</button>`).join('');
  } else {
    missingIds.add('presets');
  }
  fillViews();
  normalizeSteppers();
  initCustomSelects();
  bind();
  renderAll();
  reportMissing();
  document.querySelectorAll('.sec').forEach((el, i) => { if (i === 0) el.classList.add('in'); });
  try {
    const first = await seedLibrary();
    renderLibrary(S);
    if (first) await openCircuit(first.id);
  } catch (e) {
    showError('Нет связи с сервером: ' + e.message + '. Запустите uvicorn server.main:app --reload.');
  }
}

if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
else init();
