(() => {
    const state = {
        products: window.__INITIAL_STATE__.products || [],
        metrics: window.__INITIAL_STATE__.metrics || {},
        logs: window.__INITIAL_STATE__.logs || [],
        portfolio: window.__INITIAL_STATE__.portfolio || { recommendations: [] },
        benchmarks: window.__INITIAL_STATE__.benchmarks || null,
        selectedTag: null,
        charts: { stock: null, flow: null, qValues: null }
    };

    const $ = (sel) => document.querySelector(sel);
    const $$ = (sel) => Array.from(document.querySelectorAll(sel));

    function showToast(message) {
        const el = $('#toast');
        if (!el) return;
        el.textContent = message;
        el.classList.add('show');
        setTimeout(() => el.classList.remove('show'), 3200);
    }

    function escapeHtml(str) {
        return String(str ?? '')
            .replace(/&/g, '&amp;')
            .replace(/</g, '&lt;')
            .replace(/>/g, '&gt;')
            .replace(/"/g, '&quot;');
    }

    function switchTab(tabId) {
        $$('.nav-btn').forEach((b) => b.classList.toggle('active', b.dataset.tab === tabId));
        $$('.view-panel').forEach((p) => p.classList.toggle('active', p.id === `tab-${tabId}`));
        if (tabId === 'ai') {
            renderQChart();
        }
    }

    function renderKPIs() {
        const m = state.metrics;
        $('#kpi-skus').textContent = m.total_skus ?? 0;
        $('#kpi-units').textContent = m.total_units ?? 0;
        $('#kpi-value').textContent = `$${Number(m.inventory_value_usd ?? 0).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
        $('#kpi-health').textContent = `${m.service_health_pct ?? 100}%`;
        $('#kpi-critical-sub').textContent = `${m.critical_skus ?? 0} critical · ${m.low_skus ?? 0} low`;
        $('#nav-alert-count').textContent = (m.critical_skus ?? 0) + (m.low_skus ?? 0);
        $('#nav-ai-count').textContent = state.portfolio.restocks_recommended ?? 0;
    }

    function renderInventoryTable() {
        const tbody = $('#inventory-tbody');
        const q = ($('#search-input')?.value || '').trim().toLowerCase();
        const statusFilter = ($('#status-filter')?.value || 'all').toLowerCase();

        const filtered = state.products.filter((p) => {
            const matchQ = !q || p.rfid_tag.toLowerCase().includes(q) || p.item_name.toLowerCase().includes(q) || p.category.toLowerCase().includes(q);
            const matchS = statusFilter === 'all' || p.status.toLowerCase() === statusFilter;
            return matchQ && matchS;
        });

        if (!filtered.length) {
            tbody.innerHTML = '<tr><td colspan="7" style="text-align:center;color:var(--text-muted);padding:24px;">No matching SKUs found.</td></tr>';
            return;
        }

        tbody.innerHTML = filtered.map((p) => {
            const badgeClass = p.status === 'CRITICAL' ? 'badge-critical' : (p.status === 'LOW' ? 'badge-low' : 'badge-optimal');
            const barColor = p.status === 'CRITICAL' ? '#ef4444' : (p.status === 'LOW' ? '#f59e0b' : '#10b981');
            const pct = Math.min(100, Math.round((p.stock_count / Math.max(p.threshold * 2, 1)) * 100));
            return `
                <tr>
                    <td class="mono" style="color:#a5b4fc;font-weight:700;">${escapeHtml(p.rfid_tag)}</td>
                    <td>
                        <div style="font-weight:700;">${escapeHtml(p.item_name)}</div>
                        <div style="font-size:0.74rem;color:var(--text-muted);">${escapeHtml(p.category)} · $${Number(p.unit_cost).toFixed(2)}</div>
                    </td>
                    <td>
                        <div style="font-weight:800;">${p.stock_count} <span style="color:var(--text-muted);font-weight:500;">/ thr ${p.threshold}</span></div>
                        <div class="stock-bar-bg"><div class="stock-bar-fill" style="width:${pct}%;background:${barColor};"></div></div>
                    </td>
                    <td>${Number(p.demand_ema).toFixed(1)}/cyc</td>
                    <td><span class="badge ${badgeClass}">${escapeHtml(p.status)}</span></td>
                    <td style="text-align:right;">
                        <div class="op-group">
                            <button class="op-btn op-in" data-scan-tag="${escapeHtml(p.rfid_tag)}" data-scan-action="IN">+1 IN</button>
                            <button class="op-btn op-out" data-scan-tag="${escapeHtml(p.rfid_tag)}" data-scan-action="OUT">-1 OUT</button>
                            <button class="op-btn op-ai" data-ai-tag="${escapeHtml(p.rfid_tag)}">AI</button>
                        </div>
                    </td>
                </tr>
            `;
        }).join('');
    }

    function renderLogsTable() {
        const rows = state.logs;
        const makeRows = (items) => {
            if (!items.length) {
                return '<tr><td colspan="6" style="text-align:center;color:var(--text-muted);padding:20px;">No telemetry events recorded yet.</td></tr>';
            }
            return items.map((l) => {
                const badgeClass = l.action === 'IN' ? 'badge-optimal' : (l.action === 'RESTOCK_AI' ? 'badge-ai' : 'badge-critical');
                return `
                    <tr>
                        <td class="mono" style="font-size:0.76rem;color:var(--text-muted);">${escapeHtml(l.timestamp)}</td>
                        <td class="mono" style="color:#a5b4fc;font-weight:700;">${escapeHtml(l.rfid_tag)}</td>
                        <td><span class="badge ${badgeClass}">${escapeHtml(l.action)} (${l.action === 'OUT' ? '-' : '+'}${l.delta})</span></td>
                        <td style="font-weight:700;">${l.stock_after}</td>
                        <td class="mono" style="font-size:0.76rem;">${escapeHtml(l.gate_id)} · ${l.rssi} dBm</td>
                        <td style="font-size:0.78rem;color:var(--text-muted);">${escapeHtml(l.source)}${l.notes ? ' — ' + escapeHtml(l.notes) : ''}</td>
                    </tr>
                `;
            }).join('');
        };

        const overviewLogs = $('#overview-logs-tbody');
        if (overviewLogs) overviewLogs.innerHTML = makeRows(rows.slice(0, 6));
        const fullLogs = $('#full-logs-tbody');
        if (fullLogs) fullLogs.innerHTML = makeRows(rows);
    }

    function renderAIPanel() {
        const recs = state.portfolio.recommendations || [];
        const tbody = $('#ai-rec-tbody');
        if (!tbody) return;

        $('#ai-mode-badge').textContent = state.portfolio.model_loaded ? 'DQN POLICY ACTIVE' : 'HEURISTIC FALLBACK';
        $('#ai-summary-text').textContent = `${state.portfolio.restocks_recommended ?? 0} of ${state.portfolio.total_skus ?? 0} SKUs require replenishment (${state.portfolio.total_units_recommended ?? 0} total units).`;

        if (!state.selectedTag && recs.length) {
            const firstActionable = recs.find((r) => r.recommended_qty > 0) || recs[0];
            state.selectedTag = firstActionable.rfid_tag;
        }

        tbody.innerHTML = recs.map((r) => {
            const isSelected = r.rfid_tag === state.selectedTag;
            const actionBadge = r.recommended_qty > 0 ? 'badge-ai' : 'badge-optimal';
            return `
                <tr style="cursor:pointer;${isSelected ? 'background:rgba(99,102,241,0.12);' : ''}" data-select-rec="${escapeHtml(r.rfid_tag)}">
                    <td class="mono" style="color:#a5b4fc;font-weight:700;">${escapeHtml(r.rfid_tag)}</td>
                    <td>${escapeHtml(r.item_name)}</td>
                    <td>${r.stock_count} / ${r.threshold}</td>
                    <td><span class="badge ${actionBadge}">${escapeHtml(r.action_label)}</span></td>
                    <td style="font-weight:700;">${r.confidence}%</td>
                    <td style="font-size:0.77rem;color:var(--text-muted);">${escapeHtml(r.rationale)}</td>
                </tr>
            `;
        }).join('');

        renderQChart();
    }

    function renderOverviewCharts() {
        if (typeof Chart === 'undefined') return;

        const stockCanvas = $('#stockChart');
        if (stockCanvas) {
            const labels = state.products.map((p) => p.rfid_tag);
            const stockData = state.products.map((p) => p.stock_count);
            const thrData = state.products.map((p) => p.threshold);

            if (state.charts.stock) state.charts.stock.destroy();
            state.charts.stock = new Chart(stockCanvas.getContext('2d'), {
                type: 'bar',
                data: {
                    labels,
                    datasets: [
                        { label: 'On-Hand Stock', data: stockData, backgroundColor: '#6366f1', borderRadius: 6 },
                        { label: 'Reorder Threshold', data: thrData, backgroundColor: 'rgba(245, 158, 11, 0.55)', borderRadius: 6 }
                    ]
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    plugins: { legend: { labels: { color: '#94a3b8' } } },
                    scales: {
                        x: { ticks: { color: '#94a3b8' }, grid: { display: false } },
                        y: { ticks: { color: '#94a3b8' }, grid: { color: 'rgba(148,163,184,0.12)' }, beginAtZero: true }
                    }
                }
            });
        }

        const flowCanvas = $('#flowChart');
        if (flowCanvas) {
            const m = state.metrics;
            const vals = [m.in_count || 0, m.out_count || 0, m.ai_restock_count || 0];
            if (state.charts.flow) state.charts.flow.destroy();
            state.charts.flow = new Chart(flowCanvas.getContext('2d'), {
                type: 'doughnut',
                data: {
                    labels: ['Manual Inbound', 'RFID Outbound', 'DQN Autopilot'],
                    datasets: [{
                        data: vals.some((v) => v > 0) ? vals : [1, 0, 0],
                        backgroundColor: ['#10b981', '#ef4444', '#06b6d4'],
                        borderWidth: 0
                    }]
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    cutout: '68%',
                    plugins: { legend: { position: 'bottom', labels: { color: '#94a3b8', boxWidth: 12 } } }
                }
            });
        }
    }

    function renderQChart() {
        if (typeof Chart === 'undefined') return;
        const canvas = $('#qChart');
        if (!canvas) return;
        const recs = state.portfolio.recommendations || [];
        const rec = recs.find((r) => r.rfid_tag === state.selectedTag) || recs[0];
        if (!rec) return;

        $('#qchart-title').textContent = `DQN Q-Values — ${rec.rfid_tag} (${rec.item_name})`;
        const labels = Object.keys(rec.q_values);
        const values = Object.values(rec.q_values);
        const maxVal = Math.max(...values);

        if (state.charts.qValues) state.charts.qValues.destroy();
        state.charts.qValues = new Chart(canvas.getContext('2d'), {
            type: 'bar',
            data: {
                labels,
                datasets: [{
                    label: 'Predicted Q(s, a)',
                    data: values,
                    backgroundColor: values.map((v) => (v === maxVal ? '#06b6d4' : '#334155')),
                    borderRadius: 6
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: { legend: { display: false } },
                scales: {
                    x: { ticks: { color: '#94a3b8', font: { size: 11 } }, grid: { display: false } },
                    y: { ticks: { color: '#94a3b8' }, grid: { color: 'rgba(148,163,184,0.12)' } }
                }
            }
        });
    }

    async function refreshAll() {
        try {
            const [invRes, logRes, aiRes] = await Promise.all([
                fetch('/api/inventory'),
                fetch('/api/logs?limit=30'),
                fetch('/api/ai/recommend')
            ]);
            if (invRes.ok) {
                const inv = await invRes.json();
                state.products = inv.products;
                state.metrics = inv.metrics;
            }
            if (logRes.ok) {
                const lg = await logRes.json();
                state.logs = lg.logs;
            }
            if (aiRes.ok) {
                state.portfolio = await aiRes.json();
            }
            renderKPIs();
            renderInventoryTable();
            renderLogsTable();
            renderOverviewCharts();
            renderAIPanel();
        } catch (err) {
            console.error('Refresh error:', err);
        }
    }

    async function triggerScan(tag, action) {
        const res = await fetch('/api/scan', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ rfid_tag: tag, action, quantity: 1, source: 'WEB_UI', gate_id: 'CONSOLE-01', rssi: -45 })
        });
        const data = await res.json();
        if (!res.ok) {
            showToast(data.error || 'Scan failed');
            return;
        }
        showToast(`${tag}: ${action} recorded (Stock: ${data.product.stock_count})`);
        await refreshAll();
    }

    async function runAutopilot(singleTag = null) {
        const res = await fetch('/api/ai/autopilot', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(singleTag ? { rfid_tag: singleTag } : {})
        });
        const data = await res.json();
        if (!res.ok) {
            showToast(data.error || 'Autopilot failed');
            return;
        }
        if (data.executed_count === 0) {
            showToast('AI Copilot: all targeted SKUs are already at healthy stock levels.');
        } else {
            showToast(`AI Autopilot replenished ${data.executed_count} SKU(s)`);
        }
        await refreshAll();
    }

    async function simulateBurst() {
        const res = await fetch('/api/simulate/burst', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ events: 5 })
        });
        const data = await res.json();
        if (res.ok) {
            showToast(`Simulated ${data.simulated_events} live RFID gate scan events`);
            await refreshAll();
        }
    }

    async function registerProduct(e) {
        e.preventDefault();
        const form = e.target;
        const payload = {
            rfid_tag: form.rfid_tag.value,
            item_name: form.item_name.value,
            category: form.category.value,
            stock_count: Number(form.stock_count.value),
            threshold: Number(form.threshold.value),
            unit_cost: Number(form.unit_cost.value)
        };
        const res = await fetch('/api/products', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        });
        const data = await res.json();
        if (!res.ok) {
            showToast(data.error || 'Registration failed');
            return;
        }
        form.reset();
        showToast(`Provisioned ${data.product.item_name} [${data.product.rfid_tag}]`);
        await refreshAll();
    }

    async function clearLogs() {
        const res = await fetch('/api/logs', { method: 'DELETE' });
        if (res.ok) {
            showToast('Audit telemetry logs cleared.');
            await refreshAll();
        }
    }

    document.addEventListener('DOMContentLoaded', () => {
        $$('.nav-btn').forEach((btn) => btn.addEventListener('click', () => switchTab(btn.dataset.tab)));
        $('#search-input')?.addEventListener('input', renderInventoryTable);
        $('#status-filter')?.addEventListener('change', renderInventoryTable);
        $('#product-form')?.addEventListener('submit', registerProduct);
        $('#btn-autopilot')?.addEventListener('click', () => runAutopilot(null));
        $('#btn-autopilot-top')?.addEventListener('click', () => runAutopilot(null));
        $('#btn-simulate')?.addEventListener('click', simulateBurst);
        $('#btn-clear-logs')?.addEventListener('click', clearLogs);

        document.body.addEventListener('click', (e) => {
            const scanBtn = e.target.closest('[data-scan-tag]');
            if (scanBtn) {
                triggerScan(scanBtn.dataset.scanTag, scanBtn.dataset.scanAction);
                return;
            }
            const aiBtn = e.target.closest('[data-ai-tag]');
            if (aiBtn) {
                runAutopilot(aiBtn.dataset.aiTag);
                return;
            }
            const recRow = e.target.closest('[data-select-rec]');
            if (recRow) {
                state.selectedTag = recRow.dataset.selectRec;
                renderAIPanel();
            }
        });

        renderKPIs();
        renderInventoryTable();
        renderLogsTable();
        renderOverviewCharts();
        renderAIPanel();

        const initialTab = new URLSearchParams(window.location.search).get('tab');
        if (initialTab && document.getElementById(`tab-${initialTab}`)) {
            switchTab(initialTab);
        }

        setInterval(() => {
            const activeTag = document.activeElement?.tagName;
            if (activeTag !== 'INPUT' && activeTag !== 'SELECT') {
                refreshAll();
            }
        }, 6000);
    });
})();
