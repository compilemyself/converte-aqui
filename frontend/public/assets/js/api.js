/**
 * Serviço HTTP central: URL base, token Bearer, serialização e tratamento uniforme de erros.
 * Todas as chamadas à API passam por aqui.
 */

const STATUS_MESSAGES = {
  0: 'Não foi possível conectar à API. Verifique sua conexão ou se o servidor está em execução.',
  400: 'Não foi possível entender a solicitação. Revise os dados.',
  401: 'Sua sessão expirou ou você precisa entrar novamente.',
  403: 'Você não tem permissão para acessar este recurso.',
  404: 'A imagem ou conversão não foi encontrada.',
  409: 'Este e-mail já está cadastrado.',
  413: 'O arquivo excede o limite permitido.',
  415: 'Formato de imagem não suportado.',
  422: 'A imagem ou os parâmetros são inválidos. Revise e tente novamente.',
  500: 'Ocorreu um erro interno. Tente novamente.',
  502: 'A API não respondeu. Tente novamente em instantes.',
  503: 'Serviço temporariamente indisponível. Tente novamente em instantes.',
};

function readConfig() {
  const fallback = { apiMode: 'proxy', apiBase: '/api.php', maxUploadMb: 10 };
  const node = document.getElementById('app-config');
  if (!node) return fallback;
  try {
    return { ...fallback, ...JSON.parse(node.textContent || '{}') };
  } catch (error) {
    console.warn('Configuração do cliente inválida; usando valores padrão.');
    return fallback;
  }
}

export const config = Object.freeze(readConfig());

export class ApiError extends Error {
  /**
   * @param {number} status código HTTP (0 = falha de rede)
   * @param {string} message mensagem amigável para exibir
   * @param {{detail?: string|null, fieldErrors?: Record<string,string>, details?: string[]}} [extra]
   */
  constructor(status, message, extra = {}) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.detail = extra.detail ?? null;
    this.fieldErrors = extra.fieldErrors ?? {};
    this.details = extra.details ?? [];
  }
}

let token = null;
let unauthorizedHandler = null;

export function setToken(value) { token = value || null; }
export function hasToken() { return Boolean(token); }
export function onUnauthorized(handler) { unauthorizedHandler = handler; }

/** Monta a URL final de uma rota da API (ex.: "/api/v1/images"). */
export function apiUrl(path) {
  if (!path.startsWith('/api/v1/')) throw new Error('Rota da API inválida.');
  if (config.apiMode === 'proxy') return `${config.apiBase}?r=${encodeURIComponent(path)}`;
  return `${config.apiBase}${path}`;
}

/** Tradução de mensagens de validação do Pydantic que podem chegar ao usuário. */
function translateValidation(message) {
  const text = String(message || '').replace(/^Value error,\s*/i, '');
  const known = [
    [/valid email/i, 'Informe um e-mail válido.'],
    [/at least (\d+) characters?/i, (m) => `Use pelo menos ${m[1]} caracteres.`],
    [/at most (\d+) characters?/i, (m) => `Use no máximo ${m[1]} caracteres.`],
    [/field required/i, 'Campo obrigatório.'],
    [/greater than or equal to (\d+)/i, (m) => `Use um valor maior ou igual a ${m[1]}.`],
    [/less than or equal to (\d+)/i, (m) => `Use um valor menor ou igual a ${m[1]}.`],
  ];
  for (const [pattern, replacement] of known) {
    const match = text.match(pattern);
    if (match) return typeof replacement === 'function' ? replacement(match) : replacement;
  }
  return text;
}

async function buildError(response) {
  let body = null;
  try {
    const type = response.headers.get('content-type') || '';
    body = type.includes('json') ? await response.json() : null;
  } catch {
    body = null;
  }
  const status = response.status;
  const fallback = STATUS_MESSAGES[status] || STATUS_MESSAGES[500];
  const detail = body?.detail;

  if (Array.isArray(detail)) {
    const fieldErrors = {};
    const details = [];
    for (const item of detail) {
      const loc = Array.isArray(item?.loc) ? item.loc : [];
      const field = loc.length > 1 ? String(loc[loc.length - 1]) : null;
      const message = translateValidation(item?.msg);
      if (field && !(field in fieldErrors)) fieldErrors[field] = message;
      details.push(message);
    }
    return new ApiError(status, fallback, { fieldErrors, details });
  }

  if (typeof detail === 'string' && detail.trim()) {
    return new ApiError(status, detail.trim(), { detail: detail.trim() });
  }
  return new ApiError(status, fallback);
}

/**
 * Executa uma requisição.
 * @param {string} method
 * @param {string} path rota iniciada por /api/v1/
 * @param {{json?: unknown, formData?: FormData, auth?: boolean, as?: 'json'|'blob'|'none', signal?: AbortSignal}} [options]
 */
export async function request(method, path, options = {}) {
  const { json, formData, auth = true, as = 'json', signal } = options;
  const headers = { Accept: as === 'blob' ? '*/*' : 'application/json' };
  let body;

  if (formData) {
    body = formData; // o navegador define Content-Type com o boundary
  } else if (json !== undefined) {
    headers['Content-Type'] = 'application/json';
    body = JSON.stringify(json);
  }
  if (auth) {
    if (!token) {
      unauthorizedHandler?.();
      throw new ApiError(401, STATUS_MESSAGES[401]);
    }
    headers.Authorization = `Bearer ${token}`;
  }

  let response;
  try {
    response = await fetch(apiUrl(path), { method, headers, body, signal, credentials: 'omit', cache: 'no-store' });
  } catch (error) {
    if (error?.name === 'AbortError') throw error;
    throw new ApiError(0, STATUS_MESSAGES[0]);
  }

  if (!response.ok) {
    const error = await buildError(response);
    if (response.status === 401 && auth) {
      error.message = STATUS_MESSAGES[401];
      unauthorizedHandler?.();
    }
    throw error;
  }

  if (as === 'none' || response.status === 204) return null;
  if (as === 'blob') {
    const blob = await response.blob();
    return { blob, filename: filenameFrom(response.headers.get('content-disposition')) };
  }
  const type = response.headers.get('content-type') || '';
  return type.includes('json') ? response.json() : null;
}

function filenameFrom(disposition) {
  if (!disposition) return null;
  const encoded = disposition.match(/filename\*\s*=\s*(?:UTF-8|utf-8)''([^;]+)/);
  if (encoded) {
    try { return decodeURIComponent(encoded[1].trim().replace(/^"|"$/g, '')); } catch { /* segue */ }
  }
  const plain = disposition.match(/filename\s*=\s*"?([^";]+)"?/i);
  return plain ? plain[1].trim() : null;
}

/** Mensagem amigável para qualquer erro capturado. */
export function errorMessage(error) {
  if (error instanceof ApiError) return error.message;
  return STATUS_MESSAGES[500];
}

export function friendlyStatus(status) {
  return STATUS_MESSAGES[status] || STATUS_MESSAGES[500];
}

/* ---------- Endpoints (contrato real da API /api/v1) ---------- */

export const Auth = {
  register: (payload) => request('POST', '/api/v1/auth/register', { json: payload, auth: false }),
  login: (payload) => request('POST', '/api/v1/auth/login', { json: payload, auth: false }),
  me: () => request('GET', '/api/v1/auth/me'),
};

export const Images = {
  list: () => request('GET', '/api/v1/images'),
  get: (id) => request('GET', `/api/v1/images/${Number(id)}`),
  upload: (file) => {
    const data = new FormData();
    data.append('file', file, file.name);
    return request('POST', '/api/v1/images', { formData: data });
  },
  remove: (id) => request('DELETE', `/api/v1/images/${Number(id)}`, { as: 'none' }),
  convert: (id, params) => request('POST', `/api/v1/images/${Number(id)}/conversions`, { json: params }),
};

export const Conversions = {
  list: () => request('GET', '/api/v1/conversions'),
  get: (id) => request('GET', `/api/v1/conversions/${Number(id)}`),
  remove: (id) => request('DELETE', `/api/v1/conversions/${Number(id)}`, { as: 'none' }),
};

/** Baixa um arquivo protegido a partir do download_url devolvido pela API. */
export function fetchFile(downloadUrl, signal) {
  return request('GET', downloadUrl, { as: 'blob', signal });
}
