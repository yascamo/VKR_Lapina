(function () {
	const btnTheme = document.getElementById('btn-theme')
	function applyTheme() {
		const theme = localStorage.getItem('theme') || 'light'
		document.documentElement.setAttribute('data-theme', theme)
	}
	function toggleTheme() {
		const cur = document.documentElement.getAttribute('data-theme') || 'light'
		const next = cur === 'light' ? 'dark' : 'light'
		document.documentElement.setAttribute('data-theme', next)
		localStorage.setItem('theme', next)
	}
	if (btnTheme) btnTheme.addEventListener('click', toggleTheme)
	applyTheme()

	// Toasts
	const container = document.createElement('div')
	container.className = 'toast-container'
	document.body.appendChild(container)
	window.toast = function (msg, type = '') {
		const el = document.createElement('div')
		el.className = `toast ${type}`
		el.textContent = msg
		container.appendChild(el)
		setTimeout(() => { el.style.opacity = '0'; setTimeout(() => el.remove(), 300) }, 2500)
	}

	// Logout helper (in header)
	function logout() {
		localStorage.removeItem('accessToken')
		localStorage.removeItem('apiKey')
		window.toast && window.toast('Вы вышли из системы', 'success')
		location.href = '/ui/login.html'
	}
	const btnLogoutHeader = document.getElementById('btn-logout-header')
	if (btnLogoutHeader) btnLogoutHeader.addEventListener('click', logout)
})()

