import hashlib
import io

import pytest
from PIL import Image, ImageDraw

from app.schemas.processing import ProcessingParams
from app.services.image_processing import (
    ImageTooLargeError,
    InvalidImageError,
    UnsupportedFormatError,
    process_image,
)


@pytest.fixture
def make_image(tmp_path):
    def build(name="source.png", size=(800, 600), mode="RGB", image_format=None, **save_options):
        path = tmp_path / name
        color = (200, 80, 40, 255) if mode == "RGBA" else (200, 80, 40)
        Image.new(mode, size, color).save(path, format=image_format, **save_options)
        return path

    return build


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(source, destination, **params):
    return process_image(source, destination, ProcessingParams(**params))


@pytest.mark.parametrize("output_format,pil_format", [("jpeg", "JPEG"), ("png", "PNG"), ("webp", "WEBP")])
def test_converts_to_all_supported_formats(make_image, tmp_path, output_format, pil_format):
    source = make_image()
    destination = tmp_path / f"result.{'jpg' if output_format == 'jpeg' else output_format}"
    result = run(source, destination, output_format=output_format)
    with Image.open(destination) as image:
        assert image.format == pil_format
        assert image.size == (800, 600)
    assert result.output_format == output_format
    assert result.size_bytes == destination.stat().st_size


def test_jpeg_with_transparency_gets_white_background(tmp_path):
    source = tmp_path / "alpha.png"
    image = Image.new("RGBA", (20, 20), (10, 20, 30, 0))
    image.save(source)
    destination = tmp_path / "flattened.jpg"
    run(source, destination, output_format="jpeg")
    with Image.open(destination) as converted:
        assert converted.mode == "RGB"
        assert converted.getpixel((0, 0)) == (255, 255, 255)


def test_webp_preserves_transparency(tmp_path):
    source = tmp_path / "alpha.png"
    Image.new("RGBA", (20, 20), (10, 20, 30, 0)).save(source)
    destination = tmp_path / "alpha.webp"
    run(source, destination, output_format="webp")
    with Image.open(destination) as converted:
        assert converted.mode == "RGBA"
        assert converted.getpixel((0, 0))[3] == 0


def test_width_only_keeps_aspect_ratio(make_image, tmp_path):
    source = make_image(size=(800, 600))
    destination = tmp_path / "width.png"
    result = run(source, destination, output_format="png", width=400)
    assert (result.width, result.height) == (400, 300)


def test_height_only_keeps_aspect_ratio(make_image, tmp_path):
    source = make_image(size=(800, 600))
    destination = tmp_path / "height.png"
    result = run(source, destination, output_format="png", height=300)
    assert (result.width, result.height) == (400, 300)


def test_contain_fits_box_without_distortion(make_image, tmp_path):
    source = make_image(size=(800, 600))
    destination = tmp_path / "contain.png"
    result = run(source, destination, output_format="png", width=400, height=400, fit="contain")
    assert result.width == 400
    assert result.height == 300


def test_cover_outputs_exact_box(make_image, tmp_path):
    source = make_image(size=(800, 600))
    destination = tmp_path / "cover.png"
    result = run(source, destination, output_format="png", width=400, height=400, fit="cover")
    assert (result.width, result.height) == (400, 400)


def test_aspect_ratio_uses_reference_width(make_image, tmp_path):
    source = make_image(size=(1200, 900))
    destination = tmp_path / "ratio.png"
    result = run(
        source,
        destination,
        output_format="png",
        aspect_ratio="16:9",
        reference_dimension="width",
        reference_size=800,
    )
    assert (result.width, result.height) == (800, 450)


def test_portrait_to_landscape_ratio_crops_to_ratio(make_image, tmp_path):
    source = make_image(size=(600, 900))
    destination = tmp_path / "landscape.png"
    result = run(source, destination, output_format="png", aspect_ratio="16:9")
    assert result.width / result.height == pytest.approx(16 / 9, rel=0.002)
    assert result.width <= 600


def test_does_not_upscale_by_default(make_image, tmp_path):
    source = make_image(size=(100, 80))
    destination = tmp_path / "no-upscale.png"
    result = run(source, destination, output_format="png", width=500, height=400, fit="cover")
    assert (result.width, result.height) == (100, 80)


def test_upscale_can_be_enabled(make_image, tmp_path):
    source = make_image(size=(100, 80))
    destination = tmp_path / "upscale.png"
    result = run(
        source,
        destination,
        output_format="png",
        width=500,
        height=400,
        fit="cover",
        allow_upscale=True,
    )
    assert (result.width, result.height) == (500, 400)


def test_exif_orientation_is_applied(tmp_path):
    source = tmp_path / "oriented.jpg"
    image = Image.new("RGB", (80, 40), (200, 50, 50))
    exif = image.getexif()
    exif[274] = 6
    image.save(source, exif=exif)
    destination = tmp_path / "oriented.png"
    result = run(source, destination, output_format="png")
    assert (result.width, result.height) == (40, 80)


def test_jpeg_quality_changes_output_size(tmp_path):
    source = tmp_path / "texture.png"
    texture = Image.effect_noise((800, 600), 100).convert("RGB")
    draw = ImageDraw.Draw(texture)
    for index in range(0, 800, 20):
        draw.line((index, 0, 800 - index, 600), fill=(index % 255, 80, 160), width=2)
    texture.save(source)
    low = tmp_path / "low.jpg"
    high = tmp_path / "high.jpg"
    low_result = run(source, low, output_format="jpeg", quality=30)
    high_result = run(source, high, output_format="jpeg", quality=90)
    assert low_result.size_bytes < high_result.size_bytes


def test_png_has_no_effective_quality(make_image, tmp_path):
    source = make_image()
    result = run(source, tmp_path / "quality.png", output_format="png", quality=35)
    assert result.quality is None


def test_lossless_webp_has_no_effective_quality(make_image, tmp_path):
    source = make_image()
    low_quality = run(
        source, tmp_path / "lossless-low.webp", output_format="webp", quality=10, lossless=True
    )
    high_quality = run(
        source, tmp_path / "lossless-high.webp", output_format="webp", quality=95, lossless=True
    )
    assert low_quality.quality is None
    assert high_quality.quality is None
    assert low_quality.output_path.read_bytes() == high_quality.output_path.read_bytes()
    with Image.open(low_quality.output_path) as image:
        assert image.format == "WEBP"
        assert image.getpixel((0, 0)) == (200, 80, 40)


def test_invalid_file_is_rejected(tmp_path):
    source = tmp_path / "text.png"
    source.write_text("not an image", encoding="utf-8")
    with pytest.raises(InvalidImageError):
        run(source, tmp_path / "out.png", output_format="png")


def test_truncated_file_is_rejected(tmp_path):
    valid = io.BytesIO()
    Image.new("RGB", (50, 50), (1, 2, 3)).save(valid, format="JPEG")
    source = tmp_path / "truncated.jpg"
    source.write_bytes(valid.getvalue()[:30])
    with pytest.raises(InvalidImageError):
        run(source, tmp_path / "out.png", output_format="png")


def test_unsupported_bmp_is_rejected(tmp_path):
    source = tmp_path / "source.bmp"
    Image.new("RGB", (20, 20)).save(source, format="BMP")
    with pytest.raises(UnsupportedFormatError):
        run(source, tmp_path / "out.png", output_format="png")


def test_animated_gif_is_rejected(tmp_path):
    source = tmp_path / "animated.gif"
    first = Image.new("RGB", (20, 20), (255, 0, 0))
    second = Image.new("RGB", (20, 20), (0, 0, 255))
    first.save(source, save_all=True, append_images=[second], duration=100, loop=0)
    with pytest.raises(UnsupportedFormatError):
        run(source, tmp_path / "out.png", output_format="png")


def test_pixel_limit_is_enforced(tmp_path, monkeypatch):
    import app.services.image_processing as processing

    source = tmp_path / "large.png"
    Image.new("RGB", (20, 20)).save(source)
    monkeypatch.setattr(processing, "MAX_PIXELS", 100)
    with pytest.raises(ImageTooLargeError):
        run(source, tmp_path / "out.png", output_format="png")


def test_original_is_preserved(make_image, tmp_path):
    source = make_image()
    original_digest = digest(source)
    run(source, tmp_path / "converted.webp", output_format="webp")
    assert digest(source) == original_digest


def test_source_and_destination_must_differ(make_image):
    source = make_image()
    with pytest.raises(ValueError):
        run(source, source, output_format="png")


def test_failed_save_leaves_no_temporary_file(make_image, tmp_path, monkeypatch):
    import app.services.image_processing as processing

    source = make_image()
    destination = tmp_path / "failed.png"

    def fail_save(*args, **kwargs):
        raise OSError("save failure")

    monkeypatch.setattr(processing, "_save", fail_save)
    with pytest.raises(OSError):
        run(source, destination, output_format="png")
    assert not destination.exists()
    assert not list(tmp_path.glob("*.tmp"))
    assert not list(tmp_path.glob(".*.tmp"))
