(() => {
	const $ = (id) => document.getElementById(id)
	const out = (msg) => { $("auth-out").textContent = msg }

	let accessToken = localStorage.getItem('accessToken') || null
	let apiKey = localStorage.getItem('apiKey') || null
	let ws = null
	let wsReconnectTimer = null

	const chartOpts = {
		type: 'line',
		options: {
			animation: false,
			responsive: true,
			plugins: { legend: { display: true } },
			scales: { x: { ticks: { maxTicksLimit: 8 } } }
		}
	}
	const cpuChart = new Chart($("chartCpu"), {
		...chartOpts,
		data: { labels: [], datasets: [{ label: 'CPU %', data: [], borderColor: '#e74c3c' }] },
	})
	const ramChart = new Chart($("chartRam"), {
		...chartOpts,
		data: { labels: [], datasets: [{ label: 'RAM used', data: [], borderColor: '#3498db' }] },
	})
	const diskChart = new Chart($("chartDisk"), {
		...chartOpts,
		data: { labels: [], datasets: [{ label: 'Disk used', data: [], borderColor: '#2ecc71' }] },
	})

	function updateWsStatus(connected) {
		$("ws-status").textContent = connected ? 'подключено' : 'не подключено'
		$("ws-dot").style.background = connected ? '#22c55e' : '#aaaaaa'
	}

	function setLastUpdate(ts) {
		$("last-update").textContent = ts ? `обновлено: ${new Date(ts).toLocaleTimeString()}` : ''
	}

	function syncUiAuth() {
		$("api-key").textContent = apiKey || '—'
		const curl = `curl -X POST ${location.origin}/api/stats -H "Content-Type: application/json" -H "X-API-Key: ${apiKey || '<API_KEY>'}" -d '{"cpu_usage":35.6,"ram_used":2048,"ram_total":8192,"disk_used":120000,"disk_total":250000}'`
		$("curl-snippet").textContent = curl
	}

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

	async function register() {
		const res = await fetch('/api/auth/register', {
			method: 'POST', headers: { 'Content-Type': 'application/json' },
			body: JSON.stringify({ login: $("login").value, password: $("password").value })
		})
		if (!res.ok) { out('Ошибка регистрации'); return }
		const data = await res.json()
		accessToken = data.access_token; apiKey = data.api_key
		localStorage.setItem('accessToken', accessToken)
		localStorage.setItem('apiKey', apiKey)
		out(`JWT получен. API Key: ${apiKey}`)
		syncUiAuth()
	}

	async function login() {
		const res = await fetch('/api/auth/login', {
			method: 'POST', headers: { 'Content-Type': 'application/json' },
			body: JSON.stringify({ login: $("login").value, password: $("password").value })
		})
		if (!res.ok) { out('Ошибка входа'); return }
		const data = await res.json()
		accessToken = data.access_token; apiKey = data.api_key
		localStorage.setItem('accessToken', accessToken)
		localStorage.setItem('apiKey', apiKey)
		out(`JWT получен. API Key: ${apiKey}`)
		syncUiAuth()
	}

	function logout() {
		accessToken = null; apiKey = null
		localStorage.removeItem('accessToken')
		localStorage.removeItem('apiKey')
		out('Вышли из системы')
		syncUiAuth()
	}

	async function loadHistory() {
		if (!accessToken) { out('Сначала войдите'); return }
		const res = await fetch('/api/stats/history?limit=100', {
			headers: { 'Authorization': `Bearer ${accessToken}` }
		})
		if (!res.ok) { out('Ошибка загрузки истории'); return }
		const arr = await res.json()
		cpuChart.data.labels = []; cpuChart.data.datasets[0].data = []
		ramChart.data.labels = []; ramChart.data.datasets[0].data = []
		diskChart.data.labels = []; diskChart.data.datasets[0].data = []
		arr.reverse().forEach(s => {
			pushPoint(cpuChart, s.timestamp, s.cpu_usage)
			pushPoint(ramChart, s.timestamp, s.ram_used)
			pushPoint(diskChart, s.timestamp, s.disk_used)
		})
		setLastUpdate(arr.length ? arr[arr.length - 1].timestamp : null)
	}

	function scheduleReconnect() {
		clearTimeout(wsReconnectTimer)
		wsReconnectTimer = setTimeout(connectWS, 2000)
	}

	function connectWS() {
		if (!accessToken) { out('Сначала войдите'); return }
		if (ws && ws.readyState === WebSocket.OPEN) return
		const proto = location.protocol === 'https:' ? 'wss' : 'ws'
		ws = new WebSocket(`${proto}://${location.host}/ws/stats?token=${accessToken}`)
		ws.onopen = () => { updateWsStatus(true) }
		ws.onclose = () => { updateWsStatus(false); scheduleReconnect() }
		ws.onmessage = (ev) => {
			try {
				const msg = JSON.parse(ev.data)
				if (msg.type === 'stat') {
					const s = msg.payload
					pushPoint(cpuChart, s.timestamp, s.cpu_usage)
					pushPoint(ramChart, s.timestamp, s.ram_used)
					pushPoint(diskChart, s.timestamp, s.disk_used)
					setLastUpdate(s.timestamp)
				}
			} catch { }
		}
	}

	function toggleTheme() {
		const cur = document.documentElement.getAttribute('data-theme') || 'light'
		const next = cur === 'light' ? 'dark' : 'light'
		document.documentElement.setAttribute('data-theme', next)
		localStorage.setItem('theme', next)
	}

	$("btn-register").onclick = register
	$("btn-login").onclick = login
	$("btn-logout").onclick = logout
	$("btn-history").onclick = loadHistory
	$("btn-connect").onclick = connectWS
	$("btn-theme").onclick = toggleTheme
	$("btn-copy-key").onclick = async () => {
		if (!apiKey) return
		await navigator.clipboard.writeText(apiKey)
		out('API Key скопирован в буфер')
	}

	// initial
	syncUiAuth()
	const theme = localStorage.getItem('theme') || 'light'
	document.documentElement.setAttribute('data-theme', theme)
	if (accessToken) {
		connectWS()
		loadHistory()
	}
})()
