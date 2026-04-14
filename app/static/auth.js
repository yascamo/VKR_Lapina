(function () {
	const $ = (id) => document.getElementById(id)
	const out = (msg) => { const el = $("auth-out"); if (el) el.textContent = msg }

	let accessToken = localStorage.getItem('accessToken') || null
	let apiKey = localStorage.getItem('apiKey') || null

	function syncUiAuth() {
		const keyEl = $("api-key"); if (keyEl) keyEl.textContent = apiKey || '—'
		const curlEl = $("curl-snippet"); if (curlEl) {
			curlEl.textContent = `curl -X POST ${location.origin}/api/stats -H "Content-Type: application/json" -H "X-API-Key: ${apiKey || '<API_KEY>'}" -d '{"cpu_usage":35.6,"ram_used":2048,"ram_total":8192,"disk_used":120000,"disk_total":250000}'`
		}
	}

	async function register() {
		const res = await fetch('/api/auth/register', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ login: $("login").value, password: $("password").value }) })
		if (!res.ok) { out('Ошибка регистрации'); return }
		const data = await res.json()
		accessToken = data.access_token; apiKey = data.api_key
		localStorage.setItem('accessToken', accessToken)
		localStorage.setItem('apiKey', apiKey)
    out('Успешная регистрация')
    syncUiAuth()
    if (window.toast) window.toast('Регистрация успешна, переходим в дашборд', 'success')
    location.href = '/ui/dashboard.html'
	}

	async function login() {
		const res = await fetch('/api/auth/login', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ login: $("login").value, password: $("password").value }) })
		if (!res.ok) { out('Ошибка входа'); return }
		const data = await res.json()
		accessToken = data.access_token; apiKey = data.api_key
		localStorage.setItem('accessToken', accessToken)
		localStorage.setItem('apiKey', apiKey)
    out('Успешный вход')
    syncUiAuth()
    if (window.toast) window.toast('Вход выполнен, переходим в дашборд', 'success')
    location.href = '/ui/dashboard.html'
	}

	function logout() {
		accessToken = null; apiKey = null
		localStorage.removeItem('accessToken')
		localStorage.removeItem('apiKey')
		out('Выход выполнен')
		syncUiAuth()
	}

	async function copyKey() { if (!apiKey) return; await navigator.clipboard.writeText(apiKey); out('API Key скопирован') }

	const r = $("btn-register"); if (r) r.onclick = register
	const l = $("btn-login"); if (l) l.onclick = login
	const o = $("btn-logout"); if (o) o.onclick = logout
	const c = $("btn-copy-key"); if (c) c.onclick = copyKey

	syncUiAuth()
  // Если уже залогинены — сразу на дашборд
  if (accessToken) {
    location.replace('/ui/dashboard.html')
  }
})()


