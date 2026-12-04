/**
 * Regras de processamento no cliente:
 *  - monta o payload ProcessingParams aceito pela API;
 *  - valida as combinações proibidas pelo schema antes do envio;
 *  - estima a geometria de saída (espelha backend/app/services/image_processing.py);
 *  - gera a prévia temporária no navegador (canvas), que NÃO é salva.
 */

export const MAX_SIDE = 8000;
export const RATIOS = ['1:1', '4:3', '3:2', '16:9', '3:4', '2:3', '9:16'];
const MIME = { jpeg: 'image/jpeg', png: 'image/png', webp: 'image/webp' };

function intOrNull(value) {
  const text = String(value ?? '').trim();
  if (!text) return null;
  const number = Number(text);
  return Number.isFinite(number) ? number : NaN;
}

/** Lê o formulário do editor e devolve { params, errors }. */
export function readParams(form) {
  const data = new FormData(form);
  const outputFormat = String(data.get('output_format') || 'webp');
  const mode = String(data.get('resize_mode') || 'keep');
  const lossless = outputFormat === 'webp' && data.get('lossless') === 'on';
  const errors = {};

  const params = { output_format: outputFormat, quality: Number(data.get('quality') || 80), lossless };

  if (mode === 'ratio') {
    params.aspect_ratio = String(data.get('aspect_ratio') || '1:1');
    params.reference_dimension = data.get('reference_dimension') === 'height' ? 'height' : 'width';
    const size = intOrNull(data.get('reference_size'));
    if (size !== null) {
      if (!Number.isInteger(size) || size < 1 || size > MAX_SIDE) errors.reference_size = `Use um número inteiro entre 1 e ${MAX_SIDE}.`;
      else params.reference_size = size;
    }
  } else if (mode === 'custom') {
    const width = intOrNull(data.get('width'));
    const height = intOrNull(data.get('height'));
    const invalid = (v) => v !== null && (!Number.isInteger(v) || v < 1 || v > MAX_SIDE);
    if (width === null && height === null) errors.custom = 'Informe a largura, a altura ou as duas.';
    else if (invalid(width) || invalid(height)) errors.custom = `Use números inteiros entre 1 e ${MAX_SIDE}.`;
    else {
      if (width !== null) params.width = width;
      if (height !== null) params.height = height;
      // fit só é aceito quando largura e altura são informadas.
      if (width !== null && height !== null) params.fit = data.get('fit') === 'cover' ? 'cover' : 'contain';
    }
  }

  if (mode !== 'keep') params.allow_upscale = data.get('allow_upscale') === 'on';
  return { params, mode, errors };
}

/* ---------- Geometria (mesmas regras do backend) ---------- */

function noUpscaleBox([sw, sh], [bw, bh], mode) {
  const scale = mode === 'cover' ? Math.max(bw / sw, bh / sh) : Math.min(bw / sw, bh / sh);
  if (scale <= 1) return [bw, bh];
  return [Math.max(1, Math.round(bw / scale)), Math.max(1, Math.round(bh / scale))];
}

function containSize([sw, sh], [bw, bh]) {
  const imageRatio = sw / sh;
  const boxRatio = bw / bh;
  if (imageRatio === boxRatio) return [bw, bh];
  if (imageRatio > boxRatio) return [bw, Math.max(1, Math.round((sh / sw) * bw))];
  return [Math.max(1, Math.round((sw / sh) * bh)), bh];
}

/** Recorte central equivalente a ImageOps.fit. */
function centerCrop([sw, sh], [tw, th]) {
  const targetRatio = tw / th;
  if (sw / sh > targetRatio) {
    const cropWidth = sh * targetRatio;
    return { sx: (sw - cropWidth) / 2, sy: 0, sw: cropWidth, sh };
  }
  const cropHeight = sw / targetRatio;
  return { sx: 0, sy: (sh - cropHeight) / 2, sw, sh: cropHeight };
}

/**
 * Calcula o tamanho final e a região de origem usada.
 * @returns {{width: number, height: number, crop: {sx:number, sy:number, sw:number, sh:number}, cropped: boolean, error?: string}}
 */
export function planOutput(sourceWidth, sourceHeight, params) {
  const source = [sourceWidth, sourceHeight];
  const full = { sx: 0, sy: 0, sw: sourceWidth, sh: sourceHeight };

  if (params.aspect_ratio) {
    const [rw, rh] = params.aspect_ratio.split(':').map(Number);
    let box;
    if (params.reference_dimension === 'height') {
      const th = params.reference_size || sourceHeight;
      box = [Math.round((th * rw) / rh), th];
    } else {
      const tw = params.reference_size || sourceWidth;
      box = [tw, Math.round((tw * rh) / rw)];
    }
    if (box[0] > MAX_SIDE || box[1] > MAX_SIDE) {
      return { width: box[0], height: box[1], crop: full, cropped: false, error: `As dimensões calculadas excedem ${MAX_SIDE} pixels.` };
    }
    box = [Math.max(1, box[0]), Math.max(1, box[1])];
    if (!params.allow_upscale) box = noUpscaleBox(source, box, 'cover');
    const crop = centerCrop(source, box);
    return { width: box[0], height: box[1], crop, cropped: crop.sw < sourceWidth - 0.5 || crop.sh < sourceHeight - 0.5 };
  }

  if (params.width && params.height) {
    let box = [params.width, params.height];
    if (!params.allow_upscale) box = noUpscaleBox(source, box, params.fit);
    if (params.fit === 'cover') {
      const crop = centerCrop(source, box);
      return { width: box[0], height: box[1], crop, cropped: crop.sw < sourceWidth - 0.5 || crop.sh < sourceHeight - 0.5 };
    }
    const [w, h] = containSize(source, box);
    return { width: w, height: h, crop: full, cropped: false };
  }

  if (params.width || params.height) {
    let tw;
    let th;
    if (params.width) { tw = params.width; th = Math.round((sourceHeight * tw) / sourceWidth); }
    else { th = params.height; tw = Math.round((sourceWidth * th) / sourceHeight); }
    if (!params.allow_upscale && (tw > sourceWidth || th > sourceHeight)) {
      return { width: sourceWidth, height: sourceHeight, crop: full, cropped: false, keptOriginal: true };
    }
    return { width: Math.max(1, tw), height: Math.max(1, th), crop: full, cropped: false };
  }

  return { width: sourceWidth, height: sourceHeight, crop: full, cropped: false };
}

/* ---------- Prévia temporária no navegador ---------- */

const MAX_ESTIMATE_PIXELS = 16_000_000;
const MAX_DISPLAY_SIDE = 1600;

function canvasToBlob(canvas, type, quality) {
  return new Promise((resolve) => canvas.toBlob(resolve, type, quality));
}

/**
 * Renderiza a prévia. Quando o tamanho de saída é razoável, codifica no formato escolhido
 * para estimar o tamanho do arquivo. A estimativa do navegador difere do Pillow.
 * @param {HTMLImageElement} image imagem original já carregada
 * @returns {Promise<{blob: Blob, estimatedBytes: number|null, estimateNote: string|null}>}
 */
export async function renderPreview(image, plan, params) {
  const fullPixels = plan.width * plan.height;
  const canEstimate = fullPixels <= MAX_ESTIMATE_PIXELS && !(params.output_format === 'webp' && params.lossless);
  const scale = canEstimate ? 1 : Math.min(1, MAX_DISPLAY_SIDE / Math.max(plan.width, plan.height));
  const width = Math.max(1, Math.round(plan.width * scale));
  const height = Math.max(1, Math.round(plan.height * scale));

  const canvas = document.createElement('canvas');
  canvas.width = width;
  canvas.height = height;
  const context = canvas.getContext('2d');
  if (!context) throw new Error('Canvas indisponível.');
  if (params.output_format === 'jpeg') {
    // JPEG não tem transparência: o backend compõe sobre fundo branco.
    context.fillStyle = '#FFFFFF';
    context.fillRect(0, 0, width, height);
  }
  context.imageSmoothingEnabled = true;
  context.imageSmoothingQuality = 'high';
  const { sx, sy, sw, sh } = plan.crop;
  context.drawImage(image, sx, sy, sw, sh, 0, 0, width, height);

  const type = MIME[params.output_format];
  const quality = params.output_format === 'png' ? undefined : params.quality / 100;
  const blob = await canvasToBlob(canvas, type, quality);

  if (!blob) throw new Error('Não foi possível gerar a prévia.');
  let estimateNote = null;
  let estimatedBytes = null;
  if (blob.type !== type) {
    estimateNote = 'Este navegador não gera prévia neste formato; o tamanho será conhecido após converter.';
  } else if (!canEstimate) {
    estimateNote = params.output_format === 'webp' && params.lossless
      ? 'O navegador não reproduz WebP sem perdas; o tamanho será conhecido após converter.'
      : 'Imagem grande: a prévia foi reduzida e o tamanho será conhecido após converter.';
  } else {
    estimatedBytes = blob.size;
  }
  return { blob, estimatedBytes, estimateNote };
}
