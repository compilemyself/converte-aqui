import math
import os
import shutil
import uuid
import warnings
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps, UnidentifiedImageError

ACCEPTED_FORMATS = {"JPEG", "PNG", "WEBP"}
MAX_PIXELS = 16_000_000
MAX_OUTPUT_PIXELS = 16_000_000
MAX_OUTPUT_DIMENSION = 8000
FORMAT_EXTENSIONS = {"jpeg": "jpg", "png": "png", "webp": "webp"}
FORMAT_MIME_TYPES = {"jpeg": "image/jpeg", "png": "image/png", "webp": "image/webp"}
PIL_FORMATS = {"jpeg": "JPEG", "png": "PNG", "webp": "WEBP"}


class InvalidImageError(Exception):
    pass


class UnsupportedFormatError(InvalidImageError):
    pass


class ImageTooLargeError(InvalidImageError):
    pass


# reúne os metadados calculados durante o processamento, incluindo os indicadores de PSNR quando aplicáveis.
@dataclass(frozen=True, slots=True)
class ProcessingResult:
    output_path: Path
    output_format: str
    width: int
    height: int
    size_bytes: int
    quality: int | None
    psnr_db: float | None = None
    psnr_exact_match: bool | None = None
    psnr_target_db: float | None = None
    psnr_target_met: bool | None = None


# validamos o conteúdo real do arquivo antes de processá-lo; extensão e MIME enviados pelo cliente não garantem que seja uma imagem válida.
def open_image(path: Path) -> Image.Image:
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(path) as probe:
                image_format = probe.format
                width, height = probe.size
                frame_count = getattr(probe, "n_frames", 1)
                if image_format not in ACCEPTED_FORMATS:
                    raise UnsupportedFormatError(f"Formato não aceito: {image_format or 'desconhecido'}")
                if width * height > MAX_PIXELS:
                    raise ImageTooLargeError(f"Imagem excede o limite de {MAX_PIXELS // 1_000_000} megapixels.")
                if frame_count > 1:
                    raise UnsupportedFormatError("Imagens animadas não são aceitas.")
                probe.verify()
            with Image.open(path) as source:
                if source.width * source.height > MAX_PIXELS:
                    raise ImageTooLargeError(f"Imagem excede o limite de {MAX_PIXELS // 1_000_000} megapixels.")
                if getattr(source, "n_frames", 1) > 1:
                    raise UnsupportedFormatError("Imagens animadas não são aceitas.")
                source.load()
                result = source.copy()
                result.format = source.format
                return result
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError, Image.DecompressionBombWarning) as exc:
        raise InvalidImageError("O arquivo não é uma imagem válida ou está corrompido.") from exc


# calcula uma caixa compatível com o modo de ajuste sem ampliar a imagem quando o usuário não autoriza upscale.
def _no_upscale_box(source_size: tuple[int, int], box: tuple[int, int], mode: str) -> tuple[int, int]:
    source_width, source_height = source_size
    box_width, box_height = box
    scale = max(box_width / source_width, box_height / source_height) if mode == "cover" else min(
        box_width / source_width, box_height / source_height
    )
    if scale <= 1:
        return box
    return max(1, round(box_width / scale)), max(1, round(box_height / scale))


# transforma a proporção escolhida em dimensões concretas e impede que a saída ultrapasse o limite definido.
def _ratio_box(source_size: tuple[int, int], params: object) -> tuple[int, int]:
    ratio_width, ratio_height = (int(value) for value in params.aspect_ratio.split(":"))
    source_width, source_height = source_size
    if params.reference_dimension == "width":
        target_width = params.reference_size or source_width
        target_height = round(target_width * ratio_height / ratio_width)
    else:
        target_height = params.reference_size or source_height
        target_width = round(target_height * ratio_width / ratio_height)
    if target_width > MAX_OUTPUT_DIMENSION or target_height > MAX_OUTPUT_DIMENSION:
        raise ValueError("As dimensões calculadas excedem 8000 pixels.")
    return max(1, target_width), max(1, target_height)


# centraliza as estratégias de redimensionamento: cover preenche a caixa com corte, enquanto contain preserva todo o conteúdo.
def _resize(image: Image.Image, params: object) -> Image.Image:
    source_width, source_height = image.size
    resample = Image.Resampling.LANCZOS

    if params.aspect_ratio:
        box = _ratio_box(image.size, params)
        if not params.allow_upscale:
            box = _no_upscale_box(image.size, box, "cover")
        return ImageOps.fit(image, box, method=resample, centering=(0.5, 0.5))

    if params.width is not None and params.height is not None:
        box = (params.width, params.height)
        if not params.allow_upscale:
            box = _no_upscale_box(image.size, box, params.fit)
        if params.fit == "cover":
            return ImageOps.fit(image, box, method=resample, centering=(0.5, 0.5))
        return ImageOps.contain(image, box, method=resample)

    if params.width is not None or params.height is not None:
        if params.width is not None:
            target_width = params.width
            target_height = round(source_height * target_width / source_width)
        else:
            target_height = params.height
            target_width = round(source_width * target_height / source_height)
        if not params.allow_upscale and (target_width > source_width or target_height > source_height):
            return image.copy()
        return image.resize((max(1, target_width), max(1, target_height)), resample=resample)

    return image.copy()


# ajustamos o modo de cor ao formato de saída; no JPEG, a transparência precisa ser composta sobre um fundo, pois o formato não possui canal alfa.
def _prepare_mode(image: Image.Image, output_format: str) -> Image.Image:
    has_alpha = image.mode in ("RGBA", "LA", "PA", "RGBa", "La") or (
        image.mode == "P" and "transparency" in image.info
    )
    if output_format == "jpeg":
        if has_alpha:
            rgba = image.convert("RGBA")
            background = Image.new("RGB", rgba.size, (255, 255, 255))
            background.paste(rgba, mask=rgba.getchannel("A"))
            return background
        return image if image.mode == "RGB" else image.convert("RGB")
    if has_alpha:
        return image.convert("RGBA")
    if image.mode in ("RGB", "L"):
        return image.copy()
    return image.convert("RGB")


# reúne as opções específicas de cada formato e preserva o perfil ICC quando ele existe.
def _save(image: Image.Image, temporary_path: Path, params: object, quality: int | None = None) -> int | None:
    effective_quality = params.quality if quality is None else quality
    profile = image.info.get("icc_profile")
    save_options = {"icc_profile": profile} if profile else {}
    if params.output_format == "jpeg":
        image.save(
            temporary_path,
            format="JPEG",
            quality=effective_quality,
            optimize=True,
            progressive=True,
            **save_options,
        )
        return effective_quality
    if params.output_format == "webp":
        webp_options = {"format": "WEBP", "method": 4, "lossless": params.lossless, **save_options}
        if not params.lossless:
            webp_options["quality"] = effective_quality
        image.save(temporary_path, **webp_options)
        return None if params.lossless else effective_quality
    image.save(temporary_path, format="PNG", optimize=True, **save_options)
    return None


# compara a imagem reconstruída com a referência pelo erro quadrático médio; o processamento em blocos reduz o pico de memória.
def _calculate_psnr(reference: Image.Image, reconstructed: Image.Image) -> float:
    if reference.size != reconstructed.size:
        raise ValueError("As imagens precisam ter as mesmas dimensões para calcular o PSNR.")
    reference_array = np.asarray(reference, dtype=np.uint8)
    reconstructed_image = reconstructed if reconstructed.mode == reference.mode else reconstructed.convert(reference.mode)
    reconstructed_array = np.asarray(reconstructed_image, dtype=np.uint8)
    if reference_array.shape != reconstructed_array.shape:
        raise ValueError("As imagens precisam ter a mesma representação para calcular o PSNR.")
    squared_error = 0
    for start in range(0, reference_array.shape[0], 256):
        reference_rows = reference_array[start:start + 256].astype(np.int16)
        reconstructed_rows = reconstructed_array[start:start + 256].astype(np.int16)
        difference = reference_rows - reconstructed_rows
        squared_error += int(np.square(difference, dtype=np.int32).sum(dtype=np.int64))
    mse = squared_error / reference_array.size
    if mse == 0:
        return math.inf
    return 10 * math.log10((255 ** 2) / mse)


# procura por busca binária a menor qualidade que atinge a meta de PSNR, mantendo o melhor arquivo candidato e descartando o temporário ao final.
def _find_quality_for_psnr(
    image: Image.Image,
    temporary_path: Path,
    params: object,
) -> tuple[int, float, bool]:
    candidate_path = temporary_path.with_name(f".{uuid.uuid4().hex}.candidate")
    lower = 1
    upper = 95
    best_quality = None
    best_psnr = None
    best_size = None
    try:
        while lower <= upper:
            quality = (lower + upper) // 2
            _save(image, candidate_path, params, quality=quality)
            with Image.open(candidate_path) as reconstructed:
                psnr = _calculate_psnr(image, reconstructed)
            if psnr >= params.psnr_target_db:
                candidate_size = candidate_path.stat().st_size
                if best_size is None or candidate_size < best_size:
                    best_quality = quality
                    best_psnr = psnr
                    best_size = candidate_size
                    shutil.copyfile(candidate_path, temporary_path)
                upper = quality - 1
            else:
                lower = quality + 1

        if best_quality is None:
            best_quality = 95
            _save(image, candidate_path, params, quality=best_quality)
            with Image.open(candidate_path) as reconstructed:
                best_psnr = _calculate_psnr(image, reconstructed)
            shutil.copyfile(candidate_path, temporary_path)
            return best_quality, best_psnr, False

        return best_quality, best_psnr, True
    finally:
        candidate_path.unlink(missing_ok=True)


# coordena leitura, orientação EXIF, redimensionamento e codificação
# o destino só é substituído após a conclusão do arquivo temporário.
def process_image(source: Path, destination: Path, params: object) -> ProcessingResult:
    source_path = Path(source)
    destination_path = Path(destination)
    if source_path.resolve() == destination_path.resolve():
        raise ValueError("O destino não pode ser o arquivo original.")
    if destination_path.suffix.lower().lstrip(".") not in set(FORMAT_EXTENSIONS.values()):
        raise ValueError("A extensão do destino não corresponde a um formato aceito.")

    source_image = None
    oriented_image = None
    resized_image = None
    prepared_image = None
    temporary_path = None

    try:
        source_image = open_image(source_path)
        oriented_image = ImageOps.exif_transpose(source_image)
        resized_image = _resize(oriented_image, params)
        prepared_image = _prepare_mode(resized_image, params.output_format)
        output_width, output_height = prepared_image.size
        if output_width > MAX_OUTPUT_DIMENSION or output_height > MAX_OUTPUT_DIMENSION:
            raise ValueError("A saída excede o limite de 8000 pixels por lado.")
        if output_width * output_height > MAX_OUTPUT_PIXELS:
            raise ValueError("A saída excede o limite de 16 megapixels.")

        destination_path.parent.mkdir(parents=True, exist_ok=True)
        temporary_path = destination_path.with_name(f".{uuid.uuid4().hex}.tmp")
        if params.quality_mode == "psnr":
            effective_quality, psnr_db, psnr_target_met = _find_quality_for_psnr(
                prepared_image, temporary_path, params
            )
        else:
            effective_quality = _save(prepared_image, temporary_path, params)
            psnr_db = None
            psnr_target_met = None
            if params.output_format in {"jpeg", "webp"} and not params.lossless:
                with Image.open(temporary_path) as reconstructed:
                    psnr_db = _calculate_psnr(prepared_image, reconstructed)

        os.replace(temporary_path, destination_path)
        psnr_exact_match = math.isinf(psnr_db) if psnr_db is not None else None
        stored_psnr = None if psnr_exact_match else psnr_db

        return ProcessingResult(
            output_path=destination_path,
            output_format=params.output_format,
            width=output_width,
            height=output_height,
            size_bytes=destination_path.stat().st_size,
            quality=effective_quality,
            psnr_db=stored_psnr,
            psnr_exact_match=psnr_exact_match,
            psnr_target_db=params.psnr_target_db,
            psnr_target_met=psnr_target_met,
        )
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)
        closed = set()
        for image in (prepared_image, resized_image, oriented_image, source_image):
            if image is not None and id(image) not in closed:
                image.close()
                closed.add(id(image))