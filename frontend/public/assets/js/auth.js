/**
 * Sessão e telas de login/cadastro.
 *
 * O token JWT fica em sessionStorage (apagado ao fechar a aba). Qualquer script executado na
 * página consegue lê-lo, por isso a página usa Content-Security-Policy sem scripts inline e o
 * token nunca é colocado em URL, log ou mensagem. Um cookie HttpOnly exigiria mudança no backend.
 */
import { ApiError, Auth, errorMessage, onUnauthorized, setToken } from './api.js';
import { $, $$, setBusy, setFieldError, showAlert } from './ui.js';

const STORAGE_KEY = 'converteaqui.session';
const listeners = new Set();
const session = { user: null };
let expiring = false;

function storage() {
  try { return window.sessionStorage; } catch { return null; }
}

function persistToken(value) {
  const store = storage();
  try {
    if (value) store?.setItem(STORAGE_KEY, value);
    else store?.removeItem(STORAGE_KEY);
  } catch { /* armazenamento indisponível: a sessão vale só enquanto a página estiver aberta */ }
}

function emit(reason) { listeners.forEach((listener) => listener(session.user, reason)); }

export function onSessionChange(listener) { listeners.add(listener); }
export function currentUser() { return session.user; }

/** Restaura a sessão salva, validando-a com GET /auth/me. */
export async function restoreSession() {
  let saved = null;
  try { saved = storage()?.getItem(STORAGE_KEY) ?? null; } catch { saved = null; }
  if (!saved) { emit('anonymous'); return; }
  setToken(saved);
  try {
    session.user = await Auth.me();
    emit('restored');
  } catch (error) {
    if (!(error instanceof ApiError) || error.status !== 401) {
      // Falha de rede/servidor: não apaga o token, mas mostra o acesso com o aviso.
      setToken(null);
      session.user = null;
      emit('anonymous');
      showAuthMessage(errorMessage(error), 'danger');
    }
  }
}

async function startSession(tokenResponse) {
  if (!tokenResponse?.access_token) throw new ApiError(500, 'Resposta de autenticação inválida.');
  setToken(tokenResponse.access_token);
  persistToken(tokenResponse.access_token);
  expiring = false;
  session.user = await Auth.me();
  emit('login');
}

export function logout(reason = 'logout') {
  setToken(null);
  persistToken(null);
  session.user = null;
  emit(reason);
}

// 401 em rota autenticada: encerra a sessão uma única vez (sem loop).
onUnauthorized(() => {
  if (expiring) return;
  expiring = true;
  const hadUser = Boolean(session.user);
  logout('expired');
  if (hadUser) showAuthMessage('Sua sessão expirou. Entre novamente para continuar.', 'warning');
  window.setTimeout(() => { expiring = false; }, 500);
});

/* ---------- Formulários ---------- */

const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

function fieldPair(form, name) {
  const input = form.elements.namedItem(name);
  return [input, input ? document.getElementById(`${input.id}-error`) : null];
}

function clearErrors(form) {
  $$('input', form).forEach((input) => setFieldError(input, document.getElementById(`${input.id}-error`), ''));
  showAlert($('#auth-alert'), '');
}

function validate(form, rules) {
  let firstInvalid = null;
  for (const [name, check] of Object.entries(rules)) {
    const [input, errorNode] = fieldPair(form, name);
    const message = check(String(input.value));
    setFieldError(input, errorNode, message);
    if (message && !firstInvalid) firstInvalid = input;
  }
  firstInvalid?.focus();
  return !firstInvalid;
}

function applyServerErrors(form, error) {
  let placed = false;
  for (const [field, message] of Object.entries(error.fieldErrors || {})) {
    const [input, errorNode] = fieldPair(form, field);
    if (input) { setFieldError(input, errorNode, message); placed = true; }
  }
  const alert = $('#auth-alert');
  alert.className = 'alert alert-danger';
  if (error.status === 409) {
    const [input, errorNode] = fieldPair(form, 'email');
    setFieldError(input, errorNode, 'Este e-mail já está cadastrado. Tente entrar.');
    input?.focus();
    return;
  }
  showAlert(alert, placed ? 'Revise os campos destacados.' : errorMessage(error), placed ? [] : error.details);
}

export function showAuthMessage(message, tone = 'info') {
  const alert = $('#auth-alert');
  if (!alert) return;
  alert.className = `alert alert-${tone}`;
  showAlert(alert, message);
}

export function selectAuthTab(name) {
  $$('[data-auth-tab]').forEach((tab) => {
    const active = tab.dataset.authTab === name;
    tab.setAttribute('aria-selected', String(active));
    tab.tabIndex = active ? 0 : -1;
    document.getElementById(tab.getAttribute('aria-controls')).hidden = !active;
  });
}

export function initAuthForms() {
  const loginForm = $('#login-form');
  const registerForm = $('#register-form');
  let busy = false;

  $$('[data-auth-tab]').forEach((tab) => {
    tab.addEventListener('click', () => { selectAuthTab(tab.dataset.authTab); showAlert($('#auth-alert'), ''); });
    tab.addEventListener('keydown', (event) => {
      if (event.key !== 'ArrowLeft' && event.key !== 'ArrowRight') return;
      const next = tab.dataset.authTab === 'login' ? 'register' : 'login';
      selectAuthTab(next);
      $(`[data-auth-tab="${next}"]`).focus();
    });
  });

  loginForm.addEventListener('submit', async (event) => {
    event.preventDefault();
    if (busy) return;
    clearErrors(loginForm);
    const ok = validate(loginForm, {
      email: (v) => (!v.trim() ? 'Informe seu e-mail.' : EMAIL_PATTERN.test(v.trim()) ? '' : 'Informe um e-mail válido.'),
      password: (v) => (v ? '' : 'Informe sua senha.'),
    });
    if (!ok) return;
    const button = $('button[type="submit"]', loginForm);
    busy = true;
    setBusy(button, true, 'Entrando…');
    try {
      const data = new FormData(loginForm);
      await startSession(await Auth.login({ email: String(data.get('email')).trim(), password: String(data.get('password')) }));
      loginForm.reset();
    } catch (error) {
      applyServerErrors(loginForm, error);
    } finally {
      busy = false;
      setBusy(button, false);
    }
  });

  registerForm.addEventListener('submit', async (event) => {
    event.preventDefault();
    if (busy) return;
    clearErrors(registerForm);
    const ok = validate(registerForm, {
      name: (v) => (v.trim() ? (v.trim().length > 100 ? 'Use no máximo 100 caracteres.' : '') : 'Informe seu nome.'),
      email: (v) => (!v.trim() ? 'Informe seu e-mail.' : EMAIL_PATTERN.test(v.trim()) ? '' : 'Informe um e-mail válido.'),
      password: (v) => (v.length < 8 ? 'A senha precisa ter pelo menos 8 caracteres.' : v.length > 128 ? 'Use no máximo 128 caracteres.' : ''),
    });
    if (!ok) return;
    const button = $('button[type="submit"]', registerForm);
    busy = true;
    setBusy(button, true, 'Criando conta…');
    try {
      const data = new FormData(registerForm);
      await startSession(await Auth.register({
        name: String(data.get('name')).trim(),
        email: String(data.get('email')).trim(),
        password: String(data.get('password')),
      }));
      registerForm.reset();
    } catch (error) {
      applyServerErrors(registerForm, error);
    } finally {
      busy = false;
      setBusy(button, false);
    }
  });
}
