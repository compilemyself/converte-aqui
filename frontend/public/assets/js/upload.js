/**
 * Seleção de arquivo (botão e arrastar/soltar) e validação preliminar no navegador.
 * A validação definitiva é feita pela API.
 */
import { config } from './api.js';
import { $ } from './ui.js';

const ACCEPTED_EXTENSIONS = ['jpg', 'jpeg', 'png', 'webp'];
const ACCEPTED_MIME = ['image/jpeg', 'image/png', 'image/webp'];

export const maxUploadBytes = config.maxUploadMb * 1024 * 1024;

/** Identifica o formato pela assinatura dos primeiros bytes (não confia só no nome/MIME). */
async function sniffFormat(file) {
  const bytes = new Uint8Array(await file.slice(0, 12).arrayBuffer());
  const ascii = (start, end) => String.fromCharCode(...bytes.slice(start, end));
  if (bytes[0] === 0xff && bytes[1] === 0xd8 && bytes[2] === 0xff) return 'jpeg';
  if (bytes[0] === 0x89 && ascii(1, 4) === 'PNG') return 'png';
  if (ascii(0, 4) === 'RIFF' && ascii(8, 12) === 'WEBP') return 'webp';
  return null;
}

/** @returns {Promise<{ok: true, format: string} | {ok: false, message: string}>} */
export async function validateFile(file) {
  if (!file) return { ok: false, message: 'Nenhum arquivo selecionado.' };
  const extension = (file.name.split('.').pop() || '').toLowerCase();
  if (!ACCEPTED_EXTENSIONS.includes(extension) || (file.type && !ACCEPTED_MIME.includes(file.type))) {
    return { ok: false, message: 'Formato não aceito. Envie uma imagem JPG/JPEG, PNG ou WebP.' };
  }
  if (file.size === 0) return { ok: false, message: 'O arquivo está vazio.' };
  if (file.size > maxUploadBytes) {
    return { ok: false, message: `O arquivo excede o limite de ${config.maxUploadMb} MB.` };
  }
  const format = await sniffFormat(file);
  if (!format) return { ok: false, message: 'O conteúdo do arquivo não corresponde a uma imagem JPG, PNG ou WebP.' };
  return { ok: true, format };
}

/**
 * Liga o input de arquivo e a área de soltar.
 * @param {(file: File) => void} onFile
 */
export function initDropzone(onFile) {
  const zone = $('#dropzone');
  const input = $('#file-input');
  let depth = 0;

  input.addEventListener('change', () => {
    const [file] = input.files || [];
    if (file) onFile(file);
    input.value = '';
  });

  zone.addEventListener('dragenter', (event) => {
    event.preventDefault();
    depth += 1;
    zone.classList.add('is-dragover');
  });
  zone.addEventListener('dragover', (event) => {
    event.preventDefault();
    if (event.dataTransfer) event.dataTransfer.dropEffect = 'copy';
  });
  zone.addEventListener('dragleave', () => {
    depth = Math.max(0, depth - 1);
    if (depth === 0) zone.classList.remove('is-dragover');
  });
  zone.addEventListener('drop', (event) => {
    event.preventDefault();
    depth = 0;
    zone.classList.remove('is-dragover');
    const files = Array.from(event.dataTransfer?.files || []);
    if (files.length > 1) {
      onFile(files[0], 'Apenas um arquivo por vez: usando o primeiro da seleção.');
    } else if (files.length === 1) {
      onFile(files[0]);
    }
  });

  // Evita que soltar fora da área abra o arquivo no navegador.
  ['dragover', 'drop'].forEach((type) => window.addEventListener(type, (event) => {
    if (!zone.contains(event.target)) event.preventDefault();
  }));
}
