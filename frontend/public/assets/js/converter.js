/**
 * Tela "Converter": arquivo selecionado → envio → ajustes → prévia temporária → conversão salva.
 */
import { Images, errorMessage, fetchFile } from './api.js';
import { planOutput, readParams, renderPreview } from './processing.js';
import { initDropzone, validateFile } from './upload.js';
import {
  $, $$, UrlBag, fillMeta, formatBytes, formatDate, formatDimensions, formatName,
  loadImage, saveBlob, setBusy, setFieldError, showAlert, sizeDelta, toast,
} from './ui.js';

const urls = new UrlBag();
const state = {
  file: null,
  localUrl: null,
  localImage: null,
  record: null,
  sourceImage: null,
  previewUrl: null,
  previewInfo: null,
  previewSeq: 0,
  conversion: null,
  resultUrl: null,
  convertedKey: null,
  outputMode: 'preview',
  busy: false,
  selectSeq: 0,
};
let previewTimer = null;
let onChange = () => {};

function showStage(name) {
  $('#stage-select').hidden = name !== 'select';
  $('#stage-edit').hidden = name !== 'edit';
}

function setDropzoneError(message) {
  const node = $('#dropzone-error');
  node.textContent = message || '';
  node.hidden = !message;
  $('#dropzone').classList.toggle('is-error', Boolean(message));
}

function clearLocalFile() {
  urls.revoke(state.localUrl);
  Object.assign(state, { file: null, localUrl: null, localImage: null });
  $('#file-thumb').removeAttribute('src');
  $('#file-card').hidden = true;
  $('#dropzone').hidden = false;
}

async function selectFile(file, notice) {
  const seq = ++state.selectSeq;
  setDropzoneError('');
  const check = await validateFile(file);
  if (seq !== state.selectSeq) return;
  if (!check.ok) { setDropzoneError(check.message); return; }

  clearLocalFile();
  const url = urls.create(file);
  let image;
  try {
    image = await loadImage(url);
  } catch {
    urls.revoke(url);
    setDropzoneError('Não foi possível ler esta imagem. O arquivo pode estar corrompido.');
    return;
  }
  if (seq !== state.selectSeq) { urls.revoke(url); return; }
  if (image.naturalWidth * image.naturalHeight > 40_000_000) {
    urls.revoke(url);
    setDropzoneError('A imagem excede o limite de 40 megapixels.');
    return;
  }

  Object.assign(state, { file, localUrl: url, localImage: image });
  $('#file-thumb').src = url;
  $('#file-name').textContent = file.name;
  fillMeta($('#file-meta'), [
    ['Formato', formatName(check.format)],
    ['Dimensões', formatDimensions(image.naturalWidth, image.naturalHeight)],
    ['Tamanho', formatBytes(file.size)],
  ]);
  $('#dropzone').hidden = true;
  $('#file-card').hidden = false;
  $('#upload-button').focus();
  if (notice) toast(notice, 'info');
}

async function uploadSelected() {
  if (!state.file || state.busy) return;
  const button = $('#upload-button');
  state.busy = true;
  setBusy(button, true, 'Enviando…');
  $('#file-clear-button').disabled = true;
  try {
    const record = await Images.upload(state.file);
    toast('Imagem enviada e salva na sua conta.', 'success');
    const { localUrl, localImage } = state;
    Object.assign(state, { file: null, localUrl: null, localImage: null });
    $('#file-card').hidden = true;
    $('#dropzone').hidden = false;
    enterEdit(record, localUrl, localImage);
    onChange();
  } catch (error) {
    setDropzoneError(errorMessage(error));
  } finally {
    state.busy = false;
    setBusy(button, false);
    $('#file-clear-button').disabled = false;
  }
}

function clearEditState() {
  window.clearTimeout(previewTimer);
  state.previewSeq += 1;
  [state.sourceUrl, state.previewUrl, state.resultUrl].forEach((url) => urls.revoke(url));
  Object.assign(state, {
    record: null, sourceImage: null, sourceUrl: null, previewUrl: null, previewInfo: null,
    conversion: null, resultUrl: null, convertedKey: null, outputMode: 'preview',
  });
  $('#original-image').removeAttribute('src');
  $('#output-image').removeAttribute('src');
  $('#result-card').hidden = true;
  showAlert($('#editor-alert'), '');
}

function enterEdit(record, sourceUrl, sourceImage) {
  clearEditState();
  Object.assign(state, { record, sourceUrl, sourceImage });
  $('#edit-file-name').textContent = record.original_filename;
  $('#edit-file-meta').textContent = `· enviada em ${formatDate(record.uploaded_at)}`;
  $('#original-image').src = sourceUrl;
  $('#original-image').alt = `Original: ${record.original_filename}`;
  fillMeta($('#original-meta'), [
    ['Formato', formatName(record.format)],
    ['Dimensões', formatDimensions(sourceImage.naturalWidth, sourceImage.naturalHeight)],
    ['Tamanho', formatBytes(record.size_bytes)],
  ]);
  showStage('edit');
  updateEditor();
  $('#stage-edit').scrollIntoView({ block: 'start', behavior: 'smooth' });
}

function describeDimensions(params, mode) {
  if (mode === 'ratio') {
    const side = params.reference_dimension === 'height' ? 'altura' : 'largura';
    return `Proporção ${params.aspect_ratio} · ${side} ${params.reference_size ? `${params.reference_size} px` : 'original'}`;
  }
  if (mode === 'custom') {
    const w = params.width ? `${params.width}` : 'auto';
    const hgt = params.height ? `${params.height}` : 'auto';
    const fit = params.fit ? ` · ${params.fit === 'cover' ? 'preencher' : 'conter'}` : '';
    return `${w} × ${hgt} px${fit}`;
  }
  return 'Manter originais';
}

function describeQuality(params) {
  if (params.output_format === 'png') return 'Não se aplica (PNG sem perdas)';
  if (params.lossless) return 'Sem perdas';
  if (params.quality_mode === 'psnr') return `Automática (PSNR ${Number(params.psnr_target_db).toFixed(1)} dB)`;
  return String(params.quality);
}

function initQualityModeControls() {
  const group = $('#quality-group');
  if (!group || $('#quality-mode-panel')) return;
  const modePanel = document.createElement('div');
  modePanel.id = 'quality-mode-panel';
  modePanel.className = 'field';
  modePanel.innerHTML = `
    <span class="sublabel">Controle de qualidade</span>
    <div class="segmented segmented-2">
      <label><input type="radio" name="quality_mode" value="manual" checked><span>Manual</span></label>
      <label><input type="radio" name="quality_mode" value="psnr"><span>Por PSNR</span></label>
    </div>`;
  modePanel.querySelector('.segmented').style.gridTemplateColumns = 'repeat(2, minmax(0, 1fr))';
  group.insertBefore(modePanel, group.querySelector('.presets'));

  const targetPanel = document.createElement('div');
  targetPanel.id = 'psnr-field';
  targetPanel.className = 'field';
  targetPanel.hidden = true;
  targetPanel.innerHTML = `
    <div class="range-head">
      <label for="psnr-target">PSNR mínimo desejado</label>
      <output for="psnr-target" id="psnr-output">35,0 dB</output>
    </div>
    <input type="range" id="psnr-target" name="psnr_target_db" min="20" max="50" step="0.5" value="35" aria-describedby="psnr-hint">
    <p class="field-hint" id="psnr-hint">A API ajustará a qualidade automaticamente para atingir esta meta. Metas mais altas tendem a gerar arquivos maiores.</p>`;
  group.insertBefore(targetPanel, $('#quality').closest('.field'));
}

function readEditorParams(form) {
  const result = readParams(form);
  const qualityMode = form.querySelector('input[name="quality_mode"]:checked')?.value || 'manual';
  result.params.quality_mode = qualityMode;
  if (qualityMode === 'psnr') {
    result.params.psnr_target_db = Number(form.querySelector('[name="psnr_target_db"]').value);
  }
  return result;
}

function psnrText(conversion) {
  if (conversion.psnr_exact_match) return '∞ dB (pixels idênticos)';
  if (conversion.psnr_db !== null && conversion.psnr_db !== undefined && Number.isFinite(Number(conversion.psnr_db))) {
    return `${Number(conversion.psnr_db).toFixed(1)} dB`;
  }
  return null;
}

function updateEditor() {
  const form = $('#editor-form');
  const outputFormat = form.querySelector('input[name="output_format"]:checked')?.value || 'webp';
  const losslessSelected = outputFormat === 'webp' && $('#lossless').checked;
  const psnrRadio = form.querySelector('input[name="quality_mode"][value="psnr"]');
  const manualRadio = form.querySelector('input[name="quality_mode"][value="manual"]');
  const psnrAllowed = outputFormat !== 'png' && !losslessSelected;
  if (!psnrAllowed && psnrRadio.checked) manualRadio.checked = true;
  psnrRadio.disabled = !psnrAllowed;

  const { params, mode, errors } = readEditorParams(form);
  const isPng = params.output_format === 'png';
  const isWebp = params.output_format === 'webp';
  const isPsnr = params.quality_mode === 'psnr';
  $('#lossless-field').hidden = !isWebp;
  const qualityOff = isPng || params.lossless || isPsnr;
  $('#quality').disabled = qualityOff;
  $('#psnr-field').hidden = !isPsnr;
  $('#psnr-output').textContent = `${Number(params.psnr_target_db || 35).toFixed(1).replace('.', ',')} dB`;
  $$('[data-quality-preset]').forEach((chip) => {
    chip.disabled = qualityOff;
    chip.setAttribute('aria-pressed', String(!qualityOff && Number(chip.dataset.qualityPreset) === params.quality));
  });
  $('#quality-output').textContent = qualityOff ? '—' : String(params.quality);
  $('#quality-hint').textContent = isPng
    ? 'PNG é um formato sem perdas: a qualidade não se aplica. A API aplica otimização sem perdas.'
    : params.lossless
      ? 'Modo sem perdas ativo: a qualidade não é usada.'
      : isPsnr
        ? 'A qualidade será escolhida automaticamente pela API com base no PSNR mínimo desejado.'
        : 'Valores menores geram arquivos menores, com mais perda visual.';

  $('#ratio-panel').hidden = mode !== 'ratio';
  $('#custom-panel').hidden = mode !== 'custom';
  $('#upscale-field').hidden = mode === 'keep';
  const bothSides = Boolean(params.width && params.height);
  $$('input[name="fit"]').forEach((radio) => { radio.disabled = !bothSides; });
  $('#fit-hint').hidden = bothSides;

  const plan = state.sourceImage
    ? planOutput(state.sourceImage.naturalWidth, state.sourceImage.naturalHeight, params)
    : null;
  const referenceError = errors.reference_size || (mode === 'ratio' && plan?.error) || '';
  setFieldError($('#reference_size'), $('#reference-size-error'), referenceError);
  setFieldError($('#width'), $('#custom-error'), errors.custom || '');
  $('#height').setAttribute('aria-invalid', errors.custom ? 'true' : 'false');
  const hasErrors = Boolean(referenceError || errors.custom);

  fillMeta($('#params-summary'), [
    ['Formato', formatName(params.output_format)],
    ['Qualidade', describeQuality(params)],
    ['Dimensões', describeDimensions(params, mode)],
    plan && !plan.error ? ['Saída prevista', formatDimensions(plan.width, plan.height)] : null,
    mode !== 'keep' ? ['Ampliação', params.allow_upscale ? 'Permitida' : 'Não'] : null,
  ]);
  $('#params-json').textContent = JSON.stringify(params, null, 2);
  $('#convert-button').disabled = hasErrors || state.busy;

  const key = JSON.stringify(params);
  if (state.conversion && key !== state.convertedKey && state.outputMode === 'result') state.outputMode = 'preview';
  state.currentKey = key;

  if (!hasErrors && plan && !plan.error) schedulePreview(plan, params);
  else { state.previewInfo = null; renderOutput(hasErrors ? 'Corrija os campos destacados para gerar a prévia.' : ''); }
}

function schedulePreview(plan, params) {
  window.clearTimeout(previewTimer);
  const seq = ++state.previewSeq;
  if (state.outputMode === 'preview') renderOutput('Atualizando prévia…', true);
  previewTimer = window.setTimeout(async () => {
    try {
      const preview = await renderPreview(state.sourceImage, plan, params);
      if (seq !== state.previewSeq) return;
      urls.revoke(state.previewUrl);
      state.previewUrl = urls.create(preview.blob);
      state.previewInfo = { plan, params, ...preview };
      renderOutput();
    } catch {
      if (seq !== state.previewSeq) return;
      state.previewInfo = null;
      renderOutput('Não foi possível gerar a prévia neste navegador. A conversão continua disponível.');
    }
  }, 280);
}

function renderOutput(placeholder = '', keepImage = false) {
  const pane = $('#output-pane');
  const img = $('#output-image');
  const showResult = state.outputMode === 'result' && state.conversion;
  pane.dataset.mode = showResult ? 'result' : 'preview';
  $('#output-switch').hidden = !state.conversion;
  $$('[data-output-mode]').forEach((chip) => chip.setAttribute('aria-pressed', String(chip.dataset.outputMode === pane.dataset.mode)));
  const badge = $('#output-badge');
  const note = $('#output-note');
  const holder = $('#output-placeholder');
  const original = state.record?.size_bytes ?? 0;

  if (showResult) {
    const c = state.conversion;
    $('#output-title').textContent = 'Resultado';
    badge.className = c.psnr_target_met === false ? 'badge badge-warning' : 'badge badge-success';
    badge.textContent = c.psnr_target_met === false ? 'Meta PSNR não atingida' : 'Salvo no histórico';
    if (state.resultUrl) img.src = state.resultUrl; else img.removeAttribute('src');
    img.alt = `Resultado convertido em ${formatName(c.output_format)}`;
    const delta = sizeDelta(original, c.output_size_bytes);
    const rows = [
      ['Formato', formatName(c.output_format)],
      ['Dimensões', formatDimensions(c.target_width, c.target_height)],
      ['Tamanho', formatBytes(c.output_size_bytes)],
      ['Diferença', delta.label, `delta-${delta.tone}`],
    ];
    const measuredPsnr = psnrText(c);
    if (measuredPsnr) rows.push(['PSNR alcançado', measuredPsnr]);
    if (c.psnr_target_db !== null && c.psnr_target_db !== undefined) {
      rows.push(['Meta mínima', `${Number(c.psnr_target_db).toFixed(1)} dB`]);
    }
    fillMeta($('#output-meta'), rows);
    const notes = [state.resultUrl ? 'Arquivo definitivo gerado pela API.' : 'Não foi possível carregar a visualização do arquivo salvo; o download continua disponível.'];
    if (c.psnr_target_met === false) notes.push('A meta não foi alcançada nem com qualidade 95; o resultado usa o maior nível de qualidade disponível.');
    note.textContent = notes.join(' ');
    holder.hidden = true;
    return;
  }

  $('#output-title').textContent = 'Prévia';
  badge.className = 'badge badge-warning';
  badge.textContent = 'Temporária · não salva';
  const info = state.previewInfo;
  if (info && !placeholder) {
    img.src = state.previewUrl;
    img.alt = 'Prévia temporária gerada no navegador';
    const rows = [
      ['Formato', formatName(info.params.output_format)],
      ['Dimensões', formatDimensions(info.plan.width, info.plan.height)],
    ];
    if (info.params.quality_mode === 'psnr') {
      rows.push(['Meta PSNR', `${Number(info.params.psnr_target_db).toFixed(1)} dB`]);
    } else if (info.estimatedBytes !== null) {
      const delta = sizeDelta(original, info.estimatedBytes);
      rows.push(['Tamanho estimado', `≈ ${formatBytes(info.estimatedBytes)}`], ['Diferença estimada', delta.label, `delta-${delta.tone}`]);
    }
    fillMeta($('#output-meta'), rows);
    const notes = [info.params.quality_mode === 'psnr'
      ? 'Prévia ilustrativa do navegador. A API escolherá a qualidade e calculará o PSNR do arquivo definitivo.'
      : 'Estimativa do navegador. O arquivo definitivo é criado pela API ao clicar em “Converter imagem”.'];
    if (info.plan.cropped) notes.push('As bordas serão recortadas para caber na proporção escolhida.');
    if (info.plan.keptOriginal) notes.push('Sem ampliação: o tamanho original será mantido.');
    if (info.estimateNote) notes.push(info.estimateNote);
    if (state.conversion) notes.push('Os parâmetros mudaram desde a última conversão.');
    note.textContent = notes.join(' ');
    holder.hidden = true;
  } else {
    if (!keepImage) { img.removeAttribute('src'); fillMeta($('#output-meta'), []); note.textContent = ''; }
    holder.textContent = placeholder || 'Gerando prévia…';
    holder.hidden = false;
  }
}

async function convert(event) {
  event.preventDefault();
  if (!state.record || state.busy) return;
  const { params, errors } = readEditorParams($('#editor-form'));
  if (Object.keys(errors).length) { updateEditor(); return; }

  const button = $('#convert-button');
  const alert = $('#editor-alert');
  showAlert(alert, '');
  state.busy = true;
  setBusy(button, true, 'Convertendo…');
  try {
    const conversion = await Images.convert(state.record.id, params);
    urls.revoke(state.resultUrl);
    Object.assign(state, { conversion, resultUrl: null, convertedKey: JSON.stringify(params), outputMode: 'result' });
    try {
      const { blob } = await fetchFile(conversion.download_url);
      state.resultUrl = urls.create(blob);
    } catch { /* a visualização falhou; o card mostra os dados e o download */ }
    renderOutput();
    renderResultCard();
    if (conversion.psnr_target_met === false) {
      toast('Conversão concluída, mas a meta PSNR não pôde ser alcançada.', 'info');
    } else {
      toast('Conversão concluída e salva no histórico.', 'success');
    }
    onChange();
  } catch (error) {
    showAlert(alert, errorMessage(error), error.details);
  } finally {
    state.busy = false;
    setBusy(button, false);
    updateEditor();
  }
}

function renderResultCard() {
  const c = state.conversion;
  if (!c) return;
  const delta = sizeDelta(state.record.size_bytes, c.output_size_bytes);
  const rows = [
    ['Formato', formatName(c.output_format)],
    ['Dimensões', formatDimensions(c.target_width, c.target_height)],
    ['Original', formatBytes(state.record.size_bytes)],
    ['Resultado', formatBytes(c.output_size_bytes)],
    ['Diferença', delta.label, `delta-${delta.tone}`],
  ];
  const measuredPsnr = psnrText(c);
  if (measuredPsnr) rows.push(['PSNR alcançado', measuredPsnr]);
  if (c.psnr_target_db !== null && c.psnr_target_db !== undefined) {
    rows.push(['Meta PSNR', `${Number(c.psnr_target_db).toFixed(1)} dB`]);
  }
  fillMeta($('#result-stats'), rows);
  const quality = c.quality ? ` · qualidade ${c.quality}` : '';
  const targetStatus = c.psnr_target_met === false ? ' · meta não atingida' : '';
  $('#result-date').textContent = `Conversão nº ${c.id} · ${formatDate(c.created_at)}${quality}${targetStatus}`;
  const card = $('#result-card');
  card.hidden = false;
  card.focus({ preventScroll: true });
}

async function download(url, button, fallbackName) {
  if (!url) return;
  setBusy(button, true, 'Baixando…');
  try {
    const { blob, filename } = await fetchFile(url);
    saveBlob(blob, filename || fallbackName);
  } catch (error) {
    toast(errorMessage(error), 'error');
  } finally {
    setBusy(button, false);
  }
}

export function resetConverter() {
  state.selectSeq += 1;
  clearLocalFile();
  clearEditState();
  setDropzoneError('');
  showStage('select');
}

export async function openImageForEditing(record) {
  const { blob } = await fetchFile(record.download_url);
  const url = urls.create(blob);
  try {
    const image = await loadImage(url);
    clearLocalFile();
    enterEdit(record, url, image);
  } catch (error) {
    urls.revoke(url);
    throw error;
  }
}

export function disposeConverter() {
  resetConverter();
  urls.clear();
}

export function initConverter({ onHistoryChanged }) {
  onChange = onHistoryChanged || onChange;
  initQualityModeControls();
  initDropzone((file, notice) => { selectFile(file, notice); });
  $('#upload-button').addEventListener('click', uploadSelected);
  $('#file-clear-button').addEventListener('click', () => { clearLocalFile(); $('#file-input').focus(); });
  $('#new-image-button').addEventListener('click', () => { resetConverter(); $('#file-input').focus(); });
  $('#result-new-button').addEventListener('click', () => { resetConverter(); window.scrollTo({ top: 0, behavior: 'smooth' }); $('#file-input').focus(); });
  $('#download-original-button').addEventListener('click', (event) =>
    download(state.record?.download_url, event.currentTarget, state.record?.original_filename));
  $('#result-download-button').addEventListener('click', (event) =>
    download(state.conversion?.download_url, event.currentTarget, 'imagem-convertida'));

  const form = $('#editor-form');
  form.addEventListener('input', updateEditor);
  form.addEventListener('change', updateEditor);
  form.addEventListener('submit', convert);
  $$('[data-quality-preset]').forEach((chip) => chip.addEventListener('click', () => {
    $('#quality').value = chip.dataset.qualityPreset;
    updateEditor();
  }));
  $$('[data-output-mode]').forEach((chip) => chip.addEventListener('click', () => {
    state.outputMode = chip.dataset.outputMode;
    renderOutput();
  }));
}