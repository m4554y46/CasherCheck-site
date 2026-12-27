// Mise à jour immédiate : dès qu'une nouvelle version du service worker prend le contrôle,
// la page se recharge (sinon elle garde l'ancien JavaScript jusqu'à un rechargement manuel).
// Externalisé depuis index.html le 27/12/2026 pour permettre une CSP stricte (script-src 'self').
if ('serviceWorker' in navigator) {
  let rechargee = false
  navigator.serviceWorker.addEventListener('controllerchange', () => {
    if (!rechargee) { rechargee = true; location.reload() }
  })
  window.addEventListener('load', () => {
    navigator.serviceWorker.register('./sw.js').catch(() => {})
  })
}
