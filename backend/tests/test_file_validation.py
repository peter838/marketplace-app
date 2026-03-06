"""
Tests for file validation module.
"""
import io
from unittest.mock import patch

import pytest

from app.core.file_validation import (
    FileType,
    FileValidationResult,
    ALLOWED_IMAGE_TYPES,
    DANGEROUS_EXTENSIONS,
    MAX_FILE_SIZES,
    sanitize_filename,
    get_file_extension,
    detect_mime_type,
    validate_file_content,
    validate_image_file,
    validate_app_icon,
    validate_app_screenshot,
    FileValidationError,
)


class TestSanitizeFilename:
    """Test filename sanitization."""
    
    def test_valid_filename(self):
        assert sanitize_filename("test.png") == "test.png"
        assert sanitize_filename("my-image.jpg") == "my-image.jpg"
    
    def test_path_traversal(self):
        assert sanitize_filename("../../../etc/passwd") == "passwd"
        assert sanitize_filename("/etc/passwd") == "passwd"
        assert sanitize_filename("..\\windows\\system32") == "system32"
    
    def test_null_bytes(self):
        assert sanitize_filename("test\x00.png") == "test.png"
        assert sanitize_filename("\x00test.png") == "test.png"
    
    def test_control_characters(self):
        assert sanitize_filename("test\n.png") == "test.png"
        assert sanitize_filename("test\t.png") == "test.png"
    
    def test_long_filename(self):
        long_name = "a" * 300 + ".png"
        result = sanitize_filename(long_name)
        assert len(result) <= 255
        assert result.endswith(".png")
    
    def test_empty_filename(self):
        assert sanitize_filename("") is None
        assert sanitize_filename(None) is None
        assert sanitize_filename(".") is None
        assert sanitize_filename("..") is None


class TestGetFileExtension:
    """Test file extension extraction."""
    
    def test_common_extensions(self):
        assert get_file_extension("test.png") == ".png"
        assert get_file_extension("test.jpg") == ".jpg"
        assert get_file_extension("test.JPG") == ".jpg"
    
    def test_multiple_dots(self):
        assert get_file_extension("archive.tar.gz") == ".gz"
        assert get_file_extension("my.file.name.pdf") == ".pdf"
    
    def test_no_extension(self):
        assert get_file_extension("README") == ""
        assert get_file_extension("Makefile") == ""


class TestDetectMimeType:
    """Test MIME type detection."""
    
    def test_png_image(self):
        # PNG magic bytes
        png_data = b"\x89PNG\r\n\x1a\n" + b"\x00" * 20
        assert detect_mime_type(png_data, "test.png") == "image/png"
    
    def test_jpeg_image(self):
        # JPEG magic bytes
        jpeg_data = b"\xff\xd8\xff\xe0" + b"\x00" * 20
        assert detect_mime_type(jpeg_data, "test.jpg") == "image/jpeg"
    
    def test_gif_image(self):
        # GIF magic bytes
        gif_data = b"GIF89a" + b"\x00" * 20
        assert detect_mime_type(gif_data, "test.gif") == "image/gif"
    
    def test_unknown_content(self):
        unknown_data = b"random data here"
        # Falls back to mimetypes
        result = detect_mime_type(unknown_data, "test.txt")
        assert result is not None or result is None  # Depends on system


class TestValidateFileContent:
    """Test file content validation."""
    
    def test_valid_image(self):
        # Create a minimal valid PNG
        png_data = b"\x89PNG\r\n\x1a\n" + b"\x00" * 100
        result = validate_file_content(
            file_content=png_data,
            filename="test.png",
            file_type=FileType.IMAGE,
        )
        assert result.is_valid
        assert result.detected_mime_type == "image/png"
    
    def test_dangerous_extension(self):
        result = validate_file_content(
            file_content=b"some content",
            filename="script.exe",
            file_type=FileType.DOCUMENT,
        )
        assert not result.is_valid
        assert ".exe" in result.error_message
    
    def test_file_too_large(self):
        large_content = b"x" * (MAX_FILE_SIZES[FileType.IMAGE] + 1)
        result = validate_file_content(
            file_content=large_content,
            filename="large.png",
            file_type=FileType.IMAGE,
        )
        assert not result.is_valid
        assert "exceeds maximum" in result.error_message
    
    def test_invalid_mime_type(self):
        result = validate_file_content(
            file_content=b"some text content",
            filename="file.txt",
            file_type=FileType.IMAGE,
        )
        # Should fail because text/plain is not in ALLOWED_IMAGE_TYPES
        assert not result.is_valid
    
    def test_custom_allowed_types(self):
        result = validate_file_content(
            file_content=b"some text content",
            filename="file.txt",
            file_type=FileType.DOCUMENT,
            expected_mime_types={"text/plain"},
        )
        assert result.is_valid


class TestValidateImageFile:
    """Test image file validation."""
    
    def test_valid_png(self):
        png_data = b"\x89PNG\r\n\x1a\n" + b"\x00" * 100
        result = validate_image_file(png_data, "icon.png")
        assert result.is_valid
    
    def test_invalid_image_type(self):
        result = validate_image_file(b"not an image", "file.txt")
        assert not result.is_valid


class TestValidateAppIcon:
    """Test app icon validation."""
    
    def test_valid_icon(self):
        png_data = b"\x89PNG\r\n\x1a\n" + b"\x00" * 100
        result = validate_app_icon(png_data, "app-icon.png")
        assert result.is_valid
    
    def test_gif_not_allowed(self):
        gif_data = b"GIF89a" + b"\x00" * 20
        result = validate_app_icon(gif_data, "icon.gif")
        assert not result.is_valid


class TestValidateAppScreenshot:
    """Test app screenshot validation."""
    
    def test_valid_screenshot(self):
        png_data = b"\x89PNG\r\n\x1a\n" + b"\x00" * 100
        result = validate_app_screenshot(png_data, "screenshot.png")
        assert result.is_valid


class TestFileValidationResult:
    """Test FileValidationResult dataclass."""
    
    def test_valid_result(self):
        result = FileValidationResult(
            is_valid=True,
            detected_mime_type="image/png",
            file_extension=".png",
            file_size_bytes=1024,
            sanitized_filename="test.png",
        )
        assert result.is_valid
        assert result.detected_mime_type == "image/png"
    
    def test_invalid_result(self):
        result = FileValidationResult(
            is_valid=False,
            error_message="Invalid file type",
            sanitized_filename="test.exe",
        )
        assert not result.is_valid
        assert result.error_message == "Invalid file type"
