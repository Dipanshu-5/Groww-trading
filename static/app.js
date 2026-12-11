const state = { run: null, index: 0, chart: null };
const $ = (selector) => document.querySelector(selector);
const money = (value) => `${value < 0 ? '-' : ''}₹${Math.abs(Number(value || 0)).toLocaleString('en-IN', { maximumFractionDigits: 2 })}`;
const signed = (value) => `<span class="${value >= 0 ? 'positive' : 'negative'}">${money(value)}</span>`;

function renderKpis(metrics) {
  const items = [
    ['TOTAL TRADES', metrics.trades], ['WIN RATE', `${Number(metrics.win_rate).toFixed(1)}%`],
    ['NET PNL', signed(metrics.net_pnl)], ['GROSS PNL', signed(metrics.gross_pnl)],
    ['PROFIT FACTOR', Number(metrics.profit_factor || 0).toFixed(2)], ['EXPECTANCY', signed(metrics.expectancy)],
  ];
  $('#kpis').innerHTML = items.map(([label, value]) => `<div class="kpi"><small>${label}</small><strong>${value}</strong></div>`).join('');
}
function renderTradeList() {
  const trades = state.run.trades;
  $('#trade-count').textContent = `${trades.length} trades`;
  $('#trade-list').innerHTML = trades.length ? trades.map((trade, index) => `<div class="trade-row ${index === state.index ? 'selected' : ''}" data-index="${index}" tabindex="0"><span class="direction ${trade.direction.toLowerCase()}">${trade.direction}</span><span><b class="trade-date">${trade.trade_date}</b><small class="trade-time">${trade.entry_time.slice(11, 16)} · ${trade.execution_mode === 'NEXT_OPEN' ? 'N/O' : 'CLOSE'}</small></span><span class="trade-pnl">${signed(trade.net_pnl)}</span></div>`).join('') : '<div class="chart-empty">No trades match these filters.</div>';
  document.querySelectorAll('.trade-row').forEach((row) => row.addEventListener('click', () => { state.index = Number(row.dataset.index); renderTrade(); }));
}
function renderTrade() {
  const trade = state.run.trades[state.index];
  if (!trade) { $('#trade-title').textContent = 'No trade selected'; return; }
  $('#trade-index').textContent = String(state.index + 1).padStart(2, '0');
  $('#trade-title').textContent = `${trade.direction} · ${trade.option_symbol}`;
  $('#meta-strip').innerHTML = [['DIRECTION', trade.direction], ['SPOT', `${trade.spot_entry} → ${trade.spot_exit}`], ['OPTION', `₹${trade.option_entry} → ₹${trade.option_exit}`], ['EXPIRY / DTE', `${trade.expiry_date} / ${trade.dte}d`], ['EXIT', trade.exit_reason], ['NET PNL', signed(trade.net_pnl)], ['STATUS', trade.is_whipsaw ? '<span class="badge">WHIPSAW</span>' : '<span class="badge">CLEAN</span>']].map(([label, value]) => `<div><small>${label}</small><b>${value}</b></div>`).join('');
  const costs = [['GROSS PNL', trade.gross_pnl], ['SLIPPAGE', trade.slippage_cost], ...Object.entries(trade.charges).filter(([key]) => key !== 'total').map(([key, value]) => [key.replace('_', ' ').toUpperCase(), value]), ['TOTAL FRICTION', trade.slippage_cost + trade.charges.total], ['NET PNL', trade.net_pnl]];
  $('#cost-grid').innerHTML = costs.map(([label, value]) => `<div class="${label === 'NET PNL' ? 'total' : ''}"><span>${label}</span><b>${signed(label === 'GROSS PNL' || label === 'NET PNL' ? value : -value)}</b></div>`).join('');
  document.querySelectorAll('.trade-row').forEach((row) => row.classList.toggle('selected', Number(row.dataset.index) === state.index));
  drawChart(trade);
}
function drawChart(trade) {
  const target = $('#chart'); target.innerHTML = '';
  if (state.chart) state.chart.remove();
  if (!window.LightweightCharts) { $('#chart-empty').textContent = 'Chart library unavailable'; return; }
  $('#chart-empty').style.display = 'none';
  state.chart = LightweightCharts.createChart(target, { layout: { background: { color: 'transparent' }, textColor: getComputedStyle(document.documentElement).getPropertyValue('--muted') }, grid: { vertLines: { color: '#ffffff08' }, horzLines: { color: '#ffffff08' } }, timeScale: { timeVisible: true, secondsVisible: false }, rightPriceScale: { borderColor: '#ffffff16' } });
  const candles = state.chart.addCandlestickSeries({ upColor: '#9bea67', downColor: '#ff7f72', borderVisible: false, wickUpColor: '#9bea67', wickDownColor: '#ff7f72' });
  const ema9 = state.chart.addLineSeries({ color: '#65d8c1', lineWidth: 1 }); const ema21 = state.chart.addLineSeries({ color: '#f4c96b', lineWidth: 1 });
  candles.setData(trade.candles.map(({ time, open, high, low, close }) => ({ time, open, high, low, close })));
  ema9.setData(trade.candles.map(({ time, ema9 }) => ({ time, value: ema9 }))); ema21.setData(trade.candles.map(({ time, ema21 }) => ({ time, value: ema21 })));
  candles.setMarkers([{ time: trade.candles[8].time, position: 'belowBar', color: '#9bea67', shape: 'arrowUp', text: 'ENTRY' }, { time: trade.candles[trade.candles.length - 1].time, position: 'aboveBar', color: '#ff7f72', shape: 'arrowDown', text: 'EXIT' }]);
  state.chart.timeScale().fitContent();
}
async function load() { const query = new URLSearchParams({ mode: $('#mode').value, outcome: $('#outcome').value }); const response = await fetch(`/api/backtest?${query}`); state.run = await response.json(); state.index = 0; renderKpis(state.run.metrics); renderTradeList(); renderTrade(); }
$('#run-btn').addEventListener('click', load); $('#mode').addEventListener('change', load); $('#outcome').addEventListener('change', load);
$('#prev').addEventListener('click', () => { state.index = Math.max(0, state.index - 1); renderTrade(); }); $('#next').addEventListener('click', () => { state.index = Math.min(state.run.trades.length - 1, state.index + 1); renderTrade(); });
document.addEventListener('keydown', (event) => { if (event.key === 'ArrowUp') $('#prev').click(); if (event.key === 'ArrowDown') $('#next').click(); });
$('#theme-toggle').addEventListener('click', () => { const root = document.documentElement; root.dataset.theme = root.dataset.theme === 'dark' ? 'light' : 'dark'; if (state.run) renderTrade(); });
$('#arm-btn').addEventListener('click', async () => { const response = await fetch('/api/live/arm', { method: 'POST' }); const data = await response.json(); alert(data.error); });
$('#sync-btn').addEventListener('click', async () => { const response = await fetch('/api/sync-data', { method: 'POST' }); const data = await response.json(); alert(data.message); });
load();
