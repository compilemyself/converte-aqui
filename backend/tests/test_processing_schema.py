import pytest
from pydantic import ValidationError

from app.schemas.processing import ProcessingParams


def test_jpg_alias_is_normalized():
    params = ProcessingParams(output_format="jpg")
    assert params.output_format == "jpeg"


def test_dimensions_and_ratio_cannot_be_combined():
    with pytest.raises(ValidationError):
        ProcessingParams(output_format="png", width=400, aspect_ratio="4:3")


def test_reference_size_requires_ratio():
    with pytest.raises(ValidationError):
        ProcessingParams(output_format="png", reference_size=400)


def test_fit_requires_both_dimensions():
    with pytest.raises(ValidationError):
        ProcessingParams(output_format="png", width=400, fit="cover")


def test_quality_and_dimensions_are_bounded():
    with pytest.raises(ValidationError):
        ProcessingParams(output_format="jpeg", quality=100)
    with pytest.raises(ValidationError):
        ProcessingParams(output_format="png", width=8001)
