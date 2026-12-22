const el = id => document.getElementById(id);
const fmt = n => n.toLocaleString('en-US', {maximumFractionDigits: 1});
const cash = n => (n < 0 ? '−' : '') + '₹' + Math.abs(n).toLocaleString('en-US', {maximumFractionDigits: 2});
const pct = (a, b) => b ? (100 * a / b).toFixed(2) + '%' : 'N/A';
const text = (id, value) => { el(id).textContent = value; };

function selectLimit(k) {
  el('limit').value = k;
  render();
}

// Use whole paise for ranking so ties stay exact.
function simulate(policy, success, margin, cost) {
  const rows = capacity.filter(r => r.policy === policy).map(r => ({
    ...r, paise: r.hits * success * margin - r.checks * cost * 100
  }));
  const training = rows.filter(r => r.period === 'development');
  const best = training.reduce((a, b) => b.paise > a.paise ? b : a);
  return { best: best.cap, week: rows.filter(r => r.period === 'holdout') };
}

function draw(week, k) {
  const plot = el('plot');
  const values = week.map(r => r.paise / 100);
  const high = Math.max(...values), low = Math.min(...values);
  const y = x => 6 + 120 * (high - x) / (high - low || 1);
  const zero = y(0);
  plot.querySelectorAll('.gridline').forEach(node => node.remove());
  for (const tick of new Set([0, high, low])) {
    if (tick && Math.abs(y(tick) - zero) < 19) continue;
    const line = document.createElement('div');
    line.className = tick ? 'gridline' : 'gridline zero';
    line.style.top = y(tick) + 'px';
    const amount = Math.abs(tick) >= 1e6 ? cash(Math.round(tick / 1e5) / 10) + 'm'
      : Math.abs(tick) >= 1000 ? cash(Math.round(tick / 100) / 10) + 'k' : cash(tick);
    line.innerHTML = '<small>' + amount + '</small>';
    plot.prepend(line);
  }
  values.forEach((v, i) => {
    let bar = el('bar' + i);
    if (!bar) {
      bar = document.createElement('button');
      bar.id = 'bar' + i;
      bar.innerHTML = '<b></b><span>' + i + '</span>';
      bar.onclick = () => selectLimit(i);
      plot.append(bar);
    }
    bar.title = i + ' checks per store, net ' + cash(v);
    bar.setAttribute('aria-label', bar.title);
    bar.setAttribute('aria-pressed', i === k);
    const fill = bar.firstChild;
    fill.style.top = Math.min(y(v), zero) + 'px';
    fill.style.height = Math.abs(y(v) - zero) + 'px';
    fill.className = v < 0 ? 'loss' : '';
  });
}

function render() {
  const policy = el('controls').elements.method.value;
  const [k, success, margin, cost] = ['limit', 'success', 'margin', 'cost'].map(id => Number(el(id).value));
  const {best, week} = simulate(policy, success, margin, cost);
  const r = week[k], base = week[5];
  text('n', k); text('s', success + '%'); text('m', cash(margin)); text('c', cash(cost));
  text('net', cash(r.paise / 100));
  el('net').style.color = r.paise < 0 ? 'var(--red)' : 'var(--ink)';
  const delta = r.paise - base.paise;
  text('delta', k === 5 ? 'Five-check baseline for this ranking method' :
    delta === 0 ? 'Equal to five checks per store' :
    cash(Math.abs(delta) / 100) + (delta > 0 ? ' above' : ' below') + ' the five-check baseline');
  text('checks', fmt(r.checks)); text('hits', fmt(r.hits)); text('hours', fmt(r.checks / 30));
  draw(week, k);
  text('pick', 'Earlier weeks favored ' + best + (best === 1 ? ' check' : ' checks') + ' per store.');
  el('apply').onclick = () => selectLimit(best);
  el('apply').disabled = best === k;
  text('apply', best === k ? 'Applied' : 'Use ' + best);
  const step = k || 1;
  const checks = week[step].checks - week[step - 1].checks;
  const hits = week[step].hits - week[step - 1].hits;
  const threshold = checks * cost / (hits * margin);
  text('marginal', 'Check ' + step + ' adds ' + fmt(hits) + ' hits in ' + fmt(checks) +
    ' inspections. ' + (threshold > 1 ? 'It cannot cover labor at this contribution.' :
    'It breaks even at ' + pct(checks * cost, hits * margin) + ' intervention success.'));
  text('quality', 'This limit covers ' + pct(r.hits, r.events) + ' of ' + fmt(r.events) +
    ' events. ' + (k ? pct(r.hits, r.checks) + ' of checks identify a stockout.' :
    'Precision is undefined with no checks.'));
  text('math', fmt(r.hits) + ' hits × ' + success + '% success × ' + cash(margin) + ' contribution, less ' +
    fmt(r.checks) + ' checks × ' + cash(cost) + ' labor, gives ' + cash(r.paise / 100) + '.');
  el('rows').innerHTML = week.map(x => '<tr class="' + (x.cap === k ? 'selected' : '') + '">' +
    [x.cap, fmt(x.checks), fmt(x.hits), pct(x.hits, x.checks), pct(x.hits, x.events), cash(x.paise / 100)]
    .map(v => '<td>' + v + '</td>').join('') + '</tr>').join('');
  el('download').onclick = () => {
    const lines = ['policy,cap,success_pct,margin_inr,cost_inr,checks,hits,events,net_inr,development_choice'];
    for (const x of week) lines.push([policy,x.cap,success,margin,cost,x.checks,x.hits,x.events,x.paise/100,x.cap===best].join(','));
    const link = document.createElement('a');
    link.href = URL.createObjectURL(new Blob([lines.join('\n')], {type:'text/csv'}));
    link.download = 'stocksight-' + policy + '.csv';
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 1000);
  };
}
el('controls').addEventListener('input', render);
el('controls').addEventListener('reset', () => requestAnimationFrame(render));
render();
