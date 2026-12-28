// Node-only smoke test: runs the entire inline script of the actual artifacts.
// A tiny DOM stub checks initialization and selection logic, not visual layout.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');
const root = path.resolve(__dirname, '..');

class Element {
  constructor() {
    this.style = {};
    this.dataset = {};
    this.children = [];
    this.innerHTML = '';
    const classes = new Set();
    this.classList = {
      add: c => classes.add(c),
      remove: c => classes.delete(c),
      contains: c => classes.has(c),
      toggle: (c, on) => on ? classes.add(c) : classes.delete(c),
    };
  }
  setAttribute(k, v) {
    if (k === 'class') String(v).split(/\s+/).forEach(c => this.classList.add(c));
  }
  appendChild(el) { this.children.push(el); }
  addEventListener() {}
  querySelectorAll() { return []; }
  getComputedTextLength() { return 60; }
}

function runMap(html, hash) {
  const ids = new Map();
  // Map's authored static element IDs plus the dynamic selection panel.
  for (const [, id] of html.matchAll(/\bid="([^"]+)"/g)) ids.set(id, new Element());
  const document = {
    getElementById: id => {
      assert(ids.has(id), 'unexpected ID: ' + id);
      return ids.get(id);
    },
    createElementNS: () => new Element(),
    querySelectorAll: () => [],
  };
  const ctx = vm.createContext({document, location: {hash}, addEventListener() {}});
  const script = html.match(/<script>\s*([\s\S]*?)<\/script>/)[1];
  vm.runInContext(script, ctx, {timeout: 5000});
  return {ctx, ids};
}

const entries = [
  ['artifacts/cluster_map.html', false],
  ['docs/scisci/cluster_map.html', false],
  ['docs/kriss/cluster_map.html', true],
];
for (const [file, kriss] of entries) {
  const html = fs.readFileSync(path.join(root, file), 'utf8');
  for (const hash of ['', '#sel=0']) {
    const {ctx, ids} = runMap(html, hash);
    assert(ids.get('mat').innerHTML.includes('<table'));
    const caption = ids.get('matnote').innerHTML;
    const {matrix, domOrder, matMeta} = vm.runInContext('D', ctx);
    const total = domOrder.reduce((n,a)=>n+domOrder.reduce((m,b)=>m+matrix[a][b],0),0);
    const intra = domOrder.reduce((n,a)=>n+matrix[a][a],0);
    assert.equal(total, matMeta.total);
    const expected = kriss
      ? (100*(matrix['화학·분석']['측정표준·물리']+matrix['측정표준·물리']['화학·분석'])/total).toFixed(1)+'%'
      : (100*(total-intra)/total).toFixed(2)+'%';
    assert(caption.includes(expected), file + ': ' + caption);
    if (!kriss) assert(!caption.includes('측정표준·물리'), caption);
    if (hash) {
      assert.equal(vm.runInContext('SEL', ctx), 0);
      assert.equal(vm.runInContext("nodeEls[0].classList.contains('sel')", ctx), true);
      assert(ids.get('panel').innerHTML.includes('class="plabel"'));
    } else {
      assert.equal(vm.runInContext('SEL', ctx), null);
    }
    console.log('PASS', file, hash || '(default)');
  }
}
