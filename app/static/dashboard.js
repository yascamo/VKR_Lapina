(function () {
    console.log('=== Dashboard.js загружен ===')

    const $ = (id) => document.getElementById(id)

    // Проверяем localStorage
    let accessToken = localStorage.getItem('accessToken') || null
    let apiKey = localStorage.getItem('apiKey') || null

    console.log('AccessToken:', accessToken ? 'есть' : 'НЕТ')
    console.log('API Key:', apiKey ? apiKey : 'НЕТ')

    if (!accessToken) {
        console.log('Нет токена, редирект на login')
        location.href = '/ui/login.html'
        return
    }

    let ws = null, wsTimer = null

    // Функция синхронизации отображения API key
    function syncUiAuth() {
        console.log('syncUiAuth вызвана, apiKey =', apiKey)
        const keyEl = $("api-key")
        console.log('Элемент api-key:', keyEl)

        if (keyEl) {
            keyEl.textContent = apiKey || '—'
            console.log('API key установлен в элемент:', keyEl.textContent)
        } else {
            console.error('Элемент с id="api-key" НЕ НАЙДЕН!')
        }
    }

    async function copyKey() {
        console.log('copyKey вызвана, apiKey =', apiKey)
        if (!apiKey) {
            if (window.toast) window.toast('API Key отсутствует', 'error')
            alert('API Key отсутствует в localStorage')
            return
        }
        try {
            await navigator.clipboard.writeText(apiKey)
            if (window.toast) window.toast('API Key скопирован', 'success')
            alert('API Key скопирован: ' + apiKey)
        } catch (err) {
            console.error('Ошибка копирования:', err)
            if (window.toast) window.toast('Ошибка копирования', 'error')
        }
    }

    function updateWsStatus(connected) {
        const s = $("ws-status"); if (s) s.textContent = connected ? 'подключено' : 'не подключено'
        const d = $("ws-dot"); if (d) d.style.background = connected ? '#22c55e' : '#aaaaaa'
    }

    function setLastUpdate(ts) {
        const el = $("last-update")
        if (el) el.textContent = ts ? `обновлено: ${new Date(ts).toLocaleTimeString()}` : ''
    }

    function setKpi(cpu, ram, disk, ntx, nrx) {
        const kcpu = $("kpi-cpu"), kram = $("kpi-ram"), kdisk = $("kpi-disk")
        if (kcpu) kcpu.textContent = cpu != null ? cpu.toFixed(1) : '—'
        if (kram) kram.textContent = ram != null ? Math.round(ram / 1024) : '—'
        if (kdisk) kdisk.textContent = disk != null ? Math.round(disk / 1024) : '—'
        const ntxEl = $("kpi-net-tx"), nrxEl = $("kpi-net-rx")
        if (ntxEl) ntxEl.textContent = window.Intl ? Intl.NumberFormat().format(ntx || 0) : (ntx || 0)
        if (nrxEl) nrxEl.textContent = window.Intl ? Intl.NumberFormat().format(nrx || 0) : (nrx || 0)
    }

    const chartOpts = {
        type: 'line',
        options: {
            animation: false,
            responsive: true,
            plugins: { legend: { display: true } }
        }
    }
    const cpuChart = new Chart($("chartCpu"), { ...chartOpts, data: { labels: [], datasets: [{ label: 'CPU %', data: [], borderColor: '#e74c3c' }] } })
    const ramChart = new Chart($("chartRam"), { ...chartOpts, data: { labels: [], datasets: [{ label: 'RAM used', data: [], borderColor: '#3498db' }] } })
    const diskChart = new Chart($("chartDisk"), { ...chartOpts, data: { labels: [], datasets: [{ label: 'Disk used', data: [], borderColor: '#2ecc71' }] } })
    const netTxChart = new Chart($("chartNetTx"), { ...chartOpts, data: { labels: [], datasets: [{ label: 'Net TX (B/s)', data: [], borderColor: '#f59e0b' }] } })
    const netRxChart = new Chart($("chartNetRx"), { ...chartOpts, data: { labels: [], datasets: [{ label: 'Net RX (B/s)', data: [], borderColor: '#8b5cf6' }] } })

    function pushPoint(chart, ts, value) {
        const maxPoints = 200
        chart.data.labels.push(new Date(ts).toLocaleTimeString())
        chart.data.datasets[0].data.push(value)
        if (chart.data.labels.length > maxPoints) {
            chart.data.labels.shift()
            chart.data.datasets[0].data.shift()
        }
        chart.update('none')
    }

    async function loadHistory() {
        const res = await fetch('/api/stats/history?limit=100', {
            headers: authHeaders()
        })
        if (!res.ok) {
            if (res.status === 401) {
                console.log('loadHistory 401, redirect to login')
                location.href = '/ui/login.html'
            }
            return
        }
        const arr = await res.json()
        cpuChart.data.labels = []; cpuChart.data.datasets[0].data = []
        ramChart.data.labels = []; ramChart.data.datasets[0].data = []
        diskChart.data.labels = []; diskChart.data.datasets[0].data = []
        arr.reverse().forEach(s => {
            pushPoint(cpuChart, s.timestamp, s.cpu_usage)
            pushPoint(ramChart, s.timestamp, s.ram_used)
            pushPoint(diskChart, s.timestamp, s.disk_used)
            pushPoint(netTxChart, s.timestamp, s.net_tx_bps)
            pushPoint(netRxChart, s.timestamp, s.net_rx_bps)
        })
        setLastUpdate(arr.length ? arr[arr.length - 1].timestamp : null)
        if (arr.length) {
            const last = arr[arr.length - 1]
            setKpi(last.cpu_usage, last.ram_used, last.disk_used, last.net_tx_bps, last.net_rx_bps)
        }
    }

    function scheduleReconnect() {
        clearTimeout(wsTimer)
        wsTimer = setTimeout(connectWS, 2000)
    }

    function connectWS() {
        if (ws && ws.readyState === WebSocket.OPEN) return
        const proto = location.protocol === 'https:' ? 'wss' : 'ws'
        ws = new WebSocket(`${proto}://${location.host}/ws/stats?token=${accessToken}`)
        ws.onopen = () => updateWsStatus(true)
        ws.onclose = () => { updateWsStatus(false); scheduleReconnect() }
        ws.onmessage = (ev) => {
            try {
                const msg = JSON.parse(ev.data)
                if (msg.type === 'stat') {
                    const s = msg.payload
                    pushPoint(cpuChart, s.timestamp, s.cpu_usage)
                    pushPoint(ramChart, s.timestamp, s.ram_used)
                    pushPoint(diskChart, s.timestamp, s.disk_used)
                    pushPoint(netTxChart, s.timestamp, s.net_tx_bps)
                    pushPoint(netRxChart, s.timestamp, s.net_rx_bps)
                    setKpi(s.cpu_usage, s.ram_used, s.disk_used, s.net_tx_bps, s.net_rx_bps)
                } else if (msg.type === 'alert') {
                    prependAlert(msg.payload)
                }
            } catch { }
        }
    }

    // Привязка кнопок
    const bh = $("btn-history"); if (bh) bh.onclick = loadHistory
    const bc = $("btn-connect"); if (bc) bc.onclick = connectWS
    const bCopyKey = $("btn-copy-key")
    console.log('Кнопка btn-copy-key:', bCopyKey)
    if (bCopyKey) {
        bCopyKey.onclick = copyKey
    } else {
        console.error('Кнопка btn-copy-key НЕ НАЙДЕНА!')
    }

    function authHeaders() {
        if (apiKey) return { 'X-API-Key': apiKey, 'Content-Type': 'application/json' }
        if (accessToken) return { 'Authorization': `Bearer ${accessToken}`, 'Content-Type': 'application/json' }
        return { 'Content-Type': 'application/json' }
    }

    async function loadAlerts() {
        const res = await fetch('/api/alerts/list', {
            headers: authHeaders()
        })
        if (!res.ok) {
            const el = $("alerts-list")
            if (el) el.innerHTML = '<li class="muted">Не удалось загрузить алерты</li>'
            return
        }
        const arr = await res.json()
        const el = $("alerts-list"); if (!el) return
        if (!arr.length) {
            el.innerHTML = '<li class="muted">Нет алертов</li>'
            return
        }
        el.innerHTML = ''
        arr.forEach(a => {
            const li = document.createElement('li')
            li.textContent = `[${a.severity}] ${new Date(a.created_at).toLocaleString()}: ${a.message}`
            el.appendChild(li)
            el.appendChild(li)
        })
    }

    // Collapsible Alerts Logic
    const alertsHeader = $("alerts-header")
    const alertsContent = $("alerts-content")
    const alertsIcon = $("alerts-toggle-icon")

    if (alertsHeader && alertsContent && alertsIcon) {
        // Init state from local storage
        const isCollapsed = localStorage.getItem('alertsCollapsed') === 'true'
        if (isCollapsed) {
            alertsContent.classList.add('hidden')
            alertsIcon.textContent = '▶'
        } else {
            alertsContent.classList.remove('hidden')
            alertsIcon.textContent = '▼'
        }

        alertsHeader.onclick = () => {
            const hidden = alertsContent.classList.toggle('hidden')
            alertsIcon.textContent = hidden ? '▶' : '▼'
            localStorage.setItem('alertsCollapsed', hidden)
        }
    }

    function prependAlert(a) {
        const el = $("alerts-list")
        if (!el) return
        // Remove "no alerts" message if it exists
        if (el.children.length === 1 && el.children[0].classList.contains('muted')) {
            el.innerHTML = ''
        }
        const li = document.createElement('li')
        li.textContent = `[${a.severity}] ${new Date(a.created_at).toLocaleString()}: ${a.message}`
        li.style.animation = 'highlight 2s ease-out' // optional visual cue
        el.insertBefore(li, el.firstChild)
    }




    const brefresh = $("btn-refresh-alerts"); if (brefresh) brefresh.onclick = loadAlerts

    async function loadThresholds() {
        const res = await fetch('/api/thresholds', { headers: authHeaders() })
        if (!res.ok) return
        const arr = await res.json()
        const cpu = arr.find(x => x.metric === 'cpu')
        const ram = arr.find(x => x.metric === 'ram')
        const disk = arr.find(x => x.metric === 'disk')
        const cpuMinEl = $("thr-cpu-min"), cpuMaxEl = $("thr-cpu-max")
        const ramMaxEl = $("thr-ram-max"), diskMaxEl = $("thr-disk-max")
        if (cpu) {
            if (cpuMinEl) cpuMinEl.value = cpu.min_value ?? ''
            if (cpuMaxEl) cpuMaxEl.value = cpu.max_value ?? ''
        }
        if (ram && ramMaxEl) ramMaxEl.value = ram.max_value ?? ''
        if (disk && diskMaxEl) diskMaxEl.value = disk.max_value ?? ''
    }

    async function saveThresholds() {
        const cpuMinEl = $("thr-cpu-min"), cpuMaxEl = $("thr-cpu-max")
        const ramMaxEl = $("thr-ram-max"), diskMaxEl = $("thr-disk-max")

        const cpuMin = cpuMinEl ? cpuMinEl.value || null : null
        const cpuMax = cpuMaxEl ? cpuMaxEl.value || null : null
        const ramMax = ramMaxEl ? ramMaxEl.value || null : null
        const diskMax = diskMaxEl ? diskMaxEl.value || null : null

        await fetch('/api/thresholds/cpu', {
            method: 'PUT',
            headers: authHeaders(),
            body: JSON.stringify({
                metric: 'cpu',
                min_value: cpuMin ? parseFloat(cpuMin) : null,
                max_value: cpuMax ? parseFloat(cpuMax) : null
            })
        })
        await fetch('/api/thresholds/ram', {
            method: 'PUT',
            headers: authHeaders(),
            body: JSON.stringify({
                metric: 'ram',
                min_value: null,
                max_value: ramMax ? parseFloat(ramMax) : null
            })
        })
        await fetch('/api/thresholds/disk', {
            method: 'PUT',
            headers: authHeaders(),
            body: JSON.stringify({
                metric: 'disk',
                min_value: null,
                max_value: diskMax ? parseFloat(diskMax) : null
            })
        })
        window.toast && window.toast('Пороги сохранены', 'success')
        loadThresholds()
    }

    const bLoadThr = $("btn-load-thresholds"); if (bLoadThr) bLoadThr.onclick = loadThresholds
    const bSaveThr = $("btn-save-thresholds"); if (bSaveThr) bSaveThr.onclick = saveThresholds

    // Инициализация - вызываем syncUiAuth() в конце
    console.log('=== Инициализация ===')
    syncUiAuth()
    loadHistory()
    connectWS()
    loadAlerts()

    console.log('=== Dashboard.js инициализирован ===')
})()
