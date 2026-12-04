/** Utilitários de interface: elementos, formatação, feedback e diálogos. */

export const $ = (selector, root = document) => root.querySelector(selector);
export const $$ = (selector, root = document) => Array.from(root.querySelectorAll(selector));

/**
 * Cria um elemento com atributos e filhos. Texto sempre via textContent (sem innerHTML).
 * @param {string} tag
 * @param {Record<string, any>} [attrs]
 * @param {...(Node|string|null|undefined|false)} children
 */
export function h(tag, attrs = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(attrs || {})) {
    if (value === null || value === undefined || value === false) continue;
    if (key === 'class') node.className = value;
    else if (key === 'text') node.textContent = value;
    else if (key.startsWith('on') && typeof value === 'function') node.addEventListener(key.slice(2), value);
    else if (key === 'dataset') Object.assign(node.dataset, value);
    else node.setAttribute(key, value === true ? '' : String(value));
  }
  for (const child of children.flat()) {
    if (child === null || child === undefined || child === false) continue;
    node.append(child instanceof Node ? child : document.createTextNode(String(child)));
  }
  return node;
}

const SVG_NS = 'http://www.w3.org/2000/svg';
export function icon(name, extraClass = '') {
  const svg = document.createElementNS(SVG_NS, 'svg');
  svg.setAttribute('class', `icon ${extraClass}`.trim());
  svg.setAttribute('aria-hidden', 'true');
  const use = document.createElementNS(SVG_NS, 'use');
  use.setAttribute('href', `#i-${name}`);
  svg.append(use);
  return svg;
}

/* ---------- Formatação ---------- */

const numberFormat = new Intl.NumberFormat('pt-BR');
const decimalFormat = new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 1, minimumFractionDigits: 0 });
const dateFormat = new Intl.DateTimeFormat('pt-BR', { dateStyle: 'short', timeStyle: 'short' });

export function formatBytes(bytes) {
  if (!Number.isFinite(bytes)) return '—';
  if (bytes < 1024) return `${numberFormat.format(bytes)} B`;
  if (bytes < 1024 * 1024) return `${decimalFormat.format(bytes / 1024)} KB`;
  return `${decimalFormat.format(bytes / (1024 * 1024))} MB`;
}

export function formatDimensions(width, height) {
  if (!width || !height) return '—';
  return `${numberFormat.format(width)} × ${numberFormat.format(height)} px`;
}

export function formatDate(value) {
  if (!value) return '—';
  // Datas sem fuso vindas da API são tratadas como UTC.
  const text = /[zZ]|[+-]\d\d:?\d\d$/.test(value) ? value : `${value}Z`;
  const date = new Date(text);
  return Number.isNaN(date.getTime()) ? '—' : dateFormat.format(date);
}

export function formatName(format) {
  return { jpeg: 'JPEG', jpg: 'JPEG', png: 'PNG', webp: 'WebP' }[String(format).toLowerCase()] || String(format).toUpperCase();
}

/**
 * Diferença de tamanho entre original e resultado. Não força valores positivos.
 * @returns {{bytes: number, percent: number, label: string, tone: 'down'|'up'|'same'}}
 */
export function sizeDelta(originalBytes, outputBytes) {
  const differenceBytes = originalBytes - outputBytes;
  const differencePercent = originalBytes > 0 ? (differenceBytes / originalBytes) * 100 : 0;
  if (differenceBytes > 0) {
    return { bytes: differenceBytes, percent: differencePercent, tone: 'down',
      label: `${decimalFormat.format(differencePercent)}% menor (−${formatBytes(differenceBytes)})` };
  }
  if (differenceBytes < 0) {
    return { bytes: differenceBytes, percent: differencePercent, tone: 'up',
      label: `${decimalFormat.format(Math.abs(differencePercent))}% maior (+${formatBytes(-differenceBytes)})` };
  }
  return { bytes: 0, percent: 0, tone: 'same', label: 'Mesmo tamanho' };
}

/** Preenche um <dl> com pares [rótulo, valor, classe opcional]. */
export function fillMeta(dl, rows) {
  dl.replaceChildren(
    ...rows.filter(Boolean).map(([term, value, className]) =>
      h('div', {}, h('dt', { text: term }), h('dd', { class: className || null, text: value })))
  );
}

/* ---------- Feedback ---------- */

export function toast(message, tone = 'info', timeout = 5000) {
  const region = $('#toast-region');
  if (!region) return;
  const iconName = tone === 'success' ? 'check' : tone === 'error' ? 'alert' : 'info';
  const node = h('div', { class: `toast toast-${tone}` }, icon(iconName), h('span', { text: message }));
  region.append(node);
  window.setTimeout(() => node.remove(), timeout);
}

/** Marca um botão como ocupado (desabilitado + indicador), preservando o rótulo. */
export function setBusy(button, busy, busyLabel) {
  if (!button) return;
  const label = button.querySelector('span');
  if (busy) {
    if (label && !button.dataset.label) button.dataset.label = label.textContent;
    if (label && busyLabel) label.textContent = busyLabel;
    button.disabled = true;
    button.setAttribute('aria-busy', 'true');
  } else {
    if (label && button.dataset.label) label.textContent = button.dataset.label;
    delete button.dataset.label;
    button.disabled = false;
    button.removeAttribute('aria-busy');
  }
}

export function showAlert(node, message, details = []) {
  if (!node) return;
  if (!message) { node.hidden = true; node.replaceChildren(); return; }
  const body = h('div', {}, h('p', { text: message }));
  const unique = [...new Set(details)].filter((item) => item && item !== message);
  if (unique.length) body.append(h('ul', {}, unique.map((item) => h('li', { text: item }))));
  node.replaceChildren(icon('alert'), body);
  node.hidden = false;
}

export function setFieldError(input, errorNode, message) {
  if (input) input.setAttribute('aria-invalid', message ? 'true' : 'false');
  if (!errorNode) return;
  errorNode.textContent = message || '';
  errorNode.hidden = !message;
}

/**
 * Diálogo de confirmação acessível (<dialog> nativo).
 * @returns {Promise<boolean>}
 */
export function confirmDialog({ title, message, confirmLabel = 'Excluir' }) {
  const dialog = $('#confirm-dialog');
  if (!dialog || typeof dialog.showModal !== 'function') {
    return Promise.resolve(window.confirm(`${title}\n\n${message}`));
  }
  $('#confirm-title', dialog).textContent = title;
  $('#confirm-message', dialog).textContent = message;
  $('#confirm-ok', dialog).textContent = confirmLabel;
  dialog.returnValue = 'cancel';
  return new Promise((resolve) => {
    dialog.addEventListener('close', () => resolve(dialog.returnValue === 'confirm'), { once: true });
    dialog.showModal();
    $('button[value="cancel"]', dialog).focus();
  });
}

/* ---------- Object URLs ---------- */

/** Registro de object URLs para revogação centralizada. */
export class UrlBag {
  constructor() { this.urls = new Set(); }
  create(blob) { const url = URL.createObjectURL(blob); this.urls.add(url); return url; }
  revoke(url) { if (url && this.urls.delete(url)) URL.revokeObjectURL(url); }
  clear() { this.urls.forEach((url) => URL.revokeObjectURL(url)); this.urls.clear(); }
}

/** Dispara o download de um Blob com o nome indicado. */
export function saveBlob(blob, filename) {
  const url = URL.createObjectURL(blob);
  const link = h('a', { href: url, download: filename || 'imagem' });
  document.body.append(link);
  link.click();
  link.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}

/** Lê dimensões de uma imagem a partir de uma URL (object URL). */
export function loadImage(url) {
  return new Promise((resolve, reject) => {
    const image = new Image();
    image.decoding = 'async';
    image.onload = () => resolve(image);
    image.onerror = () => reject(new Error('Não foi possível ler a imagem.'));
    image.src = url;
  });
}
