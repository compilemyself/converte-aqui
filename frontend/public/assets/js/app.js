/**
 * Ponto de entrada do cliente: sessão, navegação entre telas (#converter / #historico) e
 * ligação entre os módulos.
 */
import { config } from './api.js';
import { initAuthForms, logout, onSessionChange, restoreSession, selectAuthTab, showAuthMessage } from './auth.js';
import { disposeConverter, initConverter, openImageForEditing, resetConverter } from './converter.js';
import { disposeHistory, initHistory, loadHistory, markHistoryStale } from './history.js';
import { $, $$, toast } from './ui.js';

const ROUTES = { '#converter': 'converter', '#historico': 'historico' };
let signedIn = false;
let lastRoute = 'converter';

/** Rota atual; âncoras que não são rotas (ex.: #main do link de acessibilidade) mantêm a tela. */
function currentRoute() {
  const hash = window.location.hash;
  if (ROUTES[hash]) lastRoute = ROUTES[hash];
  else if (!hash) lastRoute = 'converter';
  return lastRoute;
}

function render() {
  $('#boot-state').hidden = true;
  $$('[data-auth-only]').forEach((node) => { node.hidden = node.dataset.authOnly !== (signedIn ? 'in' : 'out'); });

  if (!signedIn) {
    $('#view-auth').hidden = false;
    $('#view-converter').hidden = true;
    $('#view-history').hidden = true;
    document.title = 'Entrar — ConverteAqui';
    return;
  }

  const route = currentRoute();
  $('#view-auth').hidden = true;
  $('#view-converter').hidden = route !== 'converter';
  $('#view-history').hidden = route !== 'historico';
  $$('[data-nav]').forEach((link) => {
    if (link.dataset.nav === route) link.setAttribute('aria-current', 'page');
    else link.removeAttribute('aria-current');
  });
  document.title = route === 'historico' ? 'Histórico — ConverteAqui' : 'Converter — ConverteAqui';
  if (route === 'historico') loadHistory();
}

function focusMain() {
  $('#main').focus({ preventScroll: true });
}

function openAuth(tab, keepMessage = false) {
  selectAuthTab(tab);
  if (!keepMessage) showAuthMessage('');
  $(tab === 'register' ? '#register-name' : '#login-email')?.focus();
}

function boot() {
  $$('[data-max-upload]').forEach((node) => { node.textContent = `${config.maxUploadMb} MB`; });

  initAuthForms();
  initConverter({ onHistoryChanged: markHistoryStale });
  initHistory({
    onEditImage: async (image) => {
      await openImageForEditing(image);
      window.location.hash = '#converter';
    },
  });

  $$('[data-open-auth]').forEach((button) => button.addEventListener('click', () => openAuth(button.dataset.openAuth)));
  $('#logout-button').addEventListener('click', () => {
    logout('logout');
    toast('Você saiu da sua conta.', 'info');
  });

  onSessionChange((user, reason) => {
    const wasSignedIn = signedIn;
    signedIn = Boolean(user);
    $('#account-name').textContent = user?.name || '';
    $('#account-email').textContent = user?.email || '';
    if (!signedIn) {
      disposeConverter();
      disposeHistory();
    } else if (!wasSignedIn) {
      resetConverter();
      markHistoryStale();
      if (reason === 'login') {
        toast(`Olá, ${user.name.split(' ')[0]}!`, 'success');
        if (!ROUTES[window.location.hash]) window.location.hash = '#converter';
      }
    }
    render();
    if (!signedIn && wasSignedIn) openAuth('login', true);
    else if (reason === 'login') focusMain();
  });

  window.addEventListener('hashchange', () => {
    render();
    if (signedIn) focusMain();
  });

  restoreSession();
}

boot();
