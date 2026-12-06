import pytest
from PIL import Image
from pydantic import ValidationError

from app.schemas.processing import ProcessingParams
from app.services.image_processing import process_image


@pytest.fixture
def source_image(tmp_path):
    path = tmp_path / "source.png"
    image = Image.effect_noise((256, 192), 100).convert("RGB")
    image.save(path)
    image.close()
    return path


def test_psnr_mode_selects_a_quality_that_meets_the_target(source_image, tmp_path):
    destination = tmp_path / "converted.jpg"
    params = ProcessingParams(output_format="jpeg", quality_mode="psnr", psnr_target_db=30)

    result = process_image(source_image, destination, params)

    assert 1 <= result.quality <= 95
    assert result.psnr_db is not None
    assert result.psnr_db >= 30
    assert result.psnr_target_met is True
    assert result.psnr_target_db == 30


def test_psnr_mode_supports_lossy_webp(source_image, tmp_path):
    destination = tmp_path / "converted.webp"
    params = ProcessingParams(output_format="webp", quality_mode="psnr", psnr_target_db=30)

    result = process_image(source_image, destination, params)

    assert result.quality is not None
    assert result.psnr_db is not None
    assert result.psnr_db >= 30
    assert result.psnr_target_met is True


def test_psnr_mode_returns_best_available_quality_when_target_is_unreachable(source_image, tmp_path):
    destination = tmp_path / "converted.jpg"
    params = ProcessingParams(output_format="jpeg", quality_mode="psnr", psnr_target_db=50)

    result = process_image(source_image, destination, params)

    assert result.quality == 95
    assert result.psnr_db is not None
    assert result.psnr_db < 50
    assert result.psnr_target_met is False


def test_manual_lossy_compression_also_reports_psnr(source_image, tmp_path):
    low = process_image(
        source_image,
        tmp_path / "low.jpg",
        ProcessingParams(output_format="jpeg", quality=35),
    )
    high = process_image(
        source_image,
        tmp_path / "high.jpg",
        ProcessingParams(output_format="jpeg", quality=90),
    )

    assert low.psnr_db is not None
    assert high.psnr_db is not None
    assert high.psnr_db > low.psnr_db
    assert low.psnr_target_met is None


def test_psnr_mode_rejects_png_and_lossless_webp():
    with pytest.raises(ValidationError):
        ProcessingParams(output_format="png", quality_mode="psnr", psnr_target_db=35)
    with pytest.raises(ValidationError):
        ProcessingParams(output_format="webp", lossless=True, quality_mode="psnr", psnr_target_db=35)


def test_psnr_mode_requires_a_target():
    with pytest.raises(ValidationError):
        ProcessingParams(output_format="jpeg", quality_mode="psnr")


def test_manual_mode_rejects_psnr_target_without_psnr_mode():
    with pytest.raises(ValidationError):
        ProcessingParams(output_format="jpeg", psnr_target_db=35)


def test_png_does_not_report_psnr(source_image, tmp_path):
    result = process_image(
        source_image,
        tmp_path / "lossless.png",
        ProcessingParams(output_format="png"),
    )

    assert result.psnr_db is None
    assert result.psnr_exact_match is None
