/**
 * Tela "Histórico": originais da conta e versões derivadas, com download e exclusão.
 * Os dados vêm de GET /api/v1/images e GET /api/v1/conversions (somente da conta autenticada).
 */
import { Conversions, Images, errorMessage, fetchFile } from './api.js';
import {
  $, UrlBag, confirmDialog, formatBytes, formatDate, formatDimensions, formatName,
  h, icon, saveBlob, setBusy, sizeDelta, toast,
} from './ui.js';

const thumbs = new UrlBag();
let loadSeq = 0;
let stale = true;
let observer = null;
let onEdit = async () => {};

export function markHistoryStale() { stale = true; }

function container() { return $('#history-content'); }

function renderLoading() {
  container().setAttribute('aria-busy', 'true');
  container().replaceChildren(
    h('p', { class: 'visually-hidden', text: 'Carregando histórico…' }),
    h('div', { class: 'history-list' }, [1, 2, 3].map(() => h('div', { class: 'skeleton', 'aria-hidden': 'true' })))
  );
}

function renderError(message) {
  container().replaceChildren(
    h('div', { class: 'state-box is-error', role: 'alert' },
      icon('alert'),
      h('h2', { text: 'Não foi possível carregar o histórico' }),
      h('p', { text: message }),
      h('button', { type: 'button', class: 'btn btn-secondary', onclick: () => loadHistory(true) }, icon('refresh'), h('span', { text: 'Tentar novamente' })))
  );
}

function renderEmpty() {
  container().replaceChildren(
    h('div', { class: 'empty' },
      icon('image'),
      h('h2', { text: 'Nenhuma imagem ainda' }),
      h('p', { text: 'As imagens enviadas e as versões convertidas aparecerão aqui.' }),
      h('a', { class: 'btn btn-primary', href: '#converter' }, icon('upload'), h('span', { text: 'Enviar uma imagem' })))
  );
}

async function downloadFile(url, button, fallback) {
  setBusy(button, true);
  try {
    const { blob, filename } = await fetchFile(url);
    saveBlob(blob, filename || fallback);
  } catch (error) {
    toast(errorMessage(error), 'error');
  } finally {
    setBusy(button, false);
  }
}

async function removeConversion(conversion, button) {
  const ok = await confirmDialog({
    title: 'Excluir esta versão?',
    message: `A versão ${formatName(conversion.output_format)} de ${formatDimensions(conversion.target_width, conversion.target_height)} será excluída permanentemente. O original continua salvo.`,
    confirmLabel: 'Excluir versão',
  });
  if (!ok) return;
  setBusy(button, true);
  try {
    await Conversions.remove(conversion.id);
    toast('Versão excluída.', 'success');
    await loadHistory(true);
  } catch (error) {
    toast(errorMessage(error), 'error');
    setBusy(button, false);
  }
}

async function removeImage(image, versions, button) {
  const extra = versions.length ? ` e ${versions.length === 1 ? 'a versão convertida' : `as ${versions.length} versões convertidas`}` : '';
  const ok = await confirmDialog({
    title: 'Excluir esta imagem?',
    message: `“${image.original_filename}”${extra} serão excluídos permanentemente. Esta ação não pode ser desfeita.`,
    confirmLabel: 'Excluir imagem',
  });
  if (!ok) return;
  setBusy(button, true);
  try {
    await Images.remove(image.id);
    toast('Imagem excluída.', 'success');
    await loadHistory(true);
  } catch (error) {
    toast(errorMessage(error), 'error');
    setBusy(button, false);
  }
}

function iconButton(label, iconName, onClick, extraClass = 'btn-ghost') {
  return h('button', { type: 'button', class: `btn btn-sm ${extraClass}`, onclick: onClick, 'aria-label': label.full || null },
    icon(iconName), h('span', { text: label.short || label }));
}

function psnrLabel(conversion) {
  if (conversion.psnr_exact_match) return 'PSNR ∞ dB';
  if (conversion.psnr_db !== null && conversion.psnr_db !== undefined && Number.isFinite(Number(conversion.psnr_db))) {
    return `PSNR ${Number(conversion.psnr_db).toFixed(1)} dB`;
  }
  return null;
}

function versionItem(conversion, image) {
  const delta = sizeDelta(image.size_bytes, conversion.output_size_bytes);
  const fitLabel = conversion.resize_mode === 'cover' ? 'recorte' : conversion.resize_mode === 'contain' ? 'conter' : null;
  const measuredPsnr = psnrLabel(conversion);
  return h('li', { class: 'version' },
    h('div', { class: 'version-info' },
      h('span', { class: 'badge badge-format', text: formatName(conversion.output_format) }),
      h('span', { class: 'strong', text: formatDimensions(conversion.target_width, conversion.target_height) }),
      h('span', { text: formatBytes(conversion.output_size_bytes) }),
      h('span', { class: `delta-${delta.tone}`, text: delta.label }),
      conversion.quality ? h('span', { class: 'muted', text: `qualidade ${conversion.quality}` }) : null,
      measuredPsnr ? h('span', { class: 'muted', text: measuredPsnr }) : null,
      conversion.psnr_target_db !== null && conversion.psnr_target_db !== undefined
        ? h('span', { class: 'muted', text: `meta ${Number(conversion.psnr_target_db).toFixed(1)} dB${conversion.psnr_target_met === false ? ' não atingida' : ''}` })
        : null,
      fitLabel ? h('span', { class: 'muted', text: fitLabel }) : null,
      h('span', { class: 'muted', text: formatDate(conversion.created_at) })),
    h('div', { class: 'version-actions' },
      iconButton({ short: 'Baixar', full: `Baixar versão ${formatName(conversion.output_format)} de ${image.original_filename}` }, 'download',
        (event) => downloadFile(conversion.download_url, event.currentTarget, 'imagem-convertida')),
      iconButton({ short: 'Excluir', full: `Excluir versão ${formatName(conversion.output_format)} de ${image.original_filename}` }, 'trash',
        (event) => removeConversion(conversion, event.currentTarget), 'btn-danger-ghost'))
  );
}

function imageCard(image, versions) {
  const thumb = h('div', { class: 'history-thumb checker', dataset: { url: image.download_url } }, icon('image'));
  observer?.observe(thumb);
  return h('article', { class: 'card history-item', 'aria-label': image.original_filename },
    h('div', { class: 'history-main' },
      thumb,
      h('div', { class: 'history-info' },
        h('p', { class: 'history-name', text: image.original_filename }),
        h('dl', { class: 'meta-list' },
          h('div', {}, h('dt', { text: 'Original' }), h('dd', { text: formatName(image.format) })),
          h('div', {}, h('dt', { text: 'Dimensões' }), h('dd', { text: formatDimensions(image.width, image.height) })),
          h('div', {}, h('dt', { text: 'Tamanho' }), h('dd', { text: formatBytes(image.size_bytes) })),
          h('div', {}, h('dt', { text: 'Enviada em' }), h('dd', { text: formatDate(image.uploaded_at) })))),
      h('div', { class: 'actions history-actions' },
        iconButton({ short: 'Original', full: `Baixar original de ${image.original_filename}` }, 'download',
          (event) => downloadFile(image.download_url, event.currentTarget, image.original_filename), 'btn-secondary'),
        iconButton({ short: 'Nova versão', full: `Criar nova versão de ${image.original_filename}` }, 'wand', async (event) => {
          const button = event.currentTarget;
          setBusy(button, true);
          try { await onEdit(image); } catch (error) { toast(errorMessage(error), 'error'); } finally { setBusy(button, false); }
        }),
        iconButton({ short: 'Excluir', full: `Excluir ${image.original_filename} e suas versões` }, 'trash',
          (event) => removeImage(image, versions, event.currentTarget), 'btn-danger-ghost'))),
    h('div', { class: 'versions' },
      h('p', { class: 'versions-title', text: versions.length ? `Versões convertidas (${versions.length})` : 'Nenhuma versão convertida ainda.' }),
      versions.length ? h('ul', { class: 'version-list' }, versions.map((item) => versionItem(item, image))) : null)
  );
}

function setupObserver() {
  observer?.disconnect();
  observer = 'IntersectionObserver' in window
    ? new IntersectionObserver((entries) => entries.forEach((entry) => {
      if (!entry.isIntersecting) return;
      observer.unobserve(entry.target);
      loadThumb(entry.target);
    }), { rootMargin: '200px' })
    : null;
}

async function loadThumb(node) {
  const seq = loadSeq;
  try {
    const { blob } = await fetchFile(node.dataset.url);
    if (seq !== loadSeq || !node.isConnected) return;
    const url = thumbs.create(blob);
    node.replaceChildren(h('img', { src: url, alt: '', loading: 'lazy' }));
  } catch { /* mantém o ícone */ }
}

export async function loadHistory(force = false) {
  if (!force && !stale) return;
  const seq = ++loadSeq;
  const refresh = $('#history-refresh');
  setBusy(refresh, true);
  renderLoading();
  try {
    const [images, conversions] = await Promise.all([Images.list(), Conversions.list()]);
    if (seq !== loadSeq) return;
    stale = false;
    thumbs.clear();
    setupObserver();
    if (!images.length) { renderEmpty(); return; }

    const byImage = new Map();
    for (const conversion of conversions) {
      if (!byImage.has(conversion.image_id)) byImage.set(conversion.image_id, []);
      byImage.get(conversion.image_id).push(conversion);
    }
    const newest = (image) => {
      const versions = byImage.get(image.id) || [];
      return Math.max(Date.parse(image.uploaded_at) || 0, ...versions.map((v) => Date.parse(v.created_at) || 0));
    };
    const ordered = [...images].sort((a, b) => newest(b) - newest(a) || b.id - a.id);

    const total = conversions.length;
    container().replaceChildren(
      h('p', { class: 'muted small', text: `${images.length} ${images.length === 1 ? 'imagem' : 'imagens'} · ${total} ${total === 1 ? 'versão' : 'versões'}` }),
      h('div', { class: 'history-list' }, ordered.map((image) => imageCard(image, byImage.get(image.id) || [])))
    );
    if (!observer) container().querySelectorAll('.history-thumb').forEach(loadThumb);
  } catch (error) {
    if (seq !== loadSeq) return;
    if (error?.status === 401) return;
    renderError(errorMessage(error));
  } finally {
    if (seq === loadSeq) {
      container().setAttribute('aria-busy', 'false');
      setBusy(refresh, false);
    }
  }
}

export function disposeHistory() {
  loadSeq += 1;
  observer?.disconnect();
  thumbs.clear();
  stale = true;
  container().replaceChildren();
}

export function initHistory({ onEditImage }) {
  onEdit = onEditImage;
  $('#history-refresh').addEventListener('click', () => loadHistory(true));
}