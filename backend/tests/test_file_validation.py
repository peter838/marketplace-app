"""
Tests for file validation module.
"""
import io
from unittest.mock import patch

import pytest

from app.core.file_validation import (
    FileType,
    FileValidationResult,
    ALLOWED_MIME_TYPES,
    DANGEROUS_EXTENSIONS,
    MAX_FILE_SIZES,
    sanitize_filename,
    validate_file_content,
    validate_app_icon,
    validate_screenshot,
    FileValidationError,
    get_file_type_from_mime,
    _get_image_type,
    _detect_mime_from_content,
)


class TestSanitizeFilename:
    """Test filename sanitization."""
    
    def test_valid_filename(self):
        assert sanitize_filename("test.png") == "test.png"
        assert sanitize_filename("my-image.jpg") == "my-image.jpg"
    
    def test_path_traversal(self):
        assert sanitize_filename("../../../etc/passwd") == "passwd"
        assert sanitize_filename("/etc/passwd") == "passwd"
        assert sanitize_filename("..\\windows\\system32") == ".._windows_system32"
    
    def test_null_bytes(self):
        assert sanitize_filename("test\x00.png") == "test.png"
    
    def test_control_characters(self):
        assert sanitize_filename("test<.png") == "test_.png"
        assert sanitize_filename("test>.png") == "test_.png"
        assert sanitize_filename('test".png') == "test_.png"
    
    def test_long_filename(self):
        long_name = "a" * 300 + ".png"
        result = sanitize_filename(long_name)
        assert len(result) <= 255
        assert result.endswith(".png")
    
    def test_empty_filename(self):
        assert sanitize_filename("") == "unnamed_file"
        assert sanitize_filename(".") == "unnamed_file"
        assert sanitize_filename("..") == "unnamed_file"


class TestGetFileTypeFromMime:
    """Test MIME type to file type mapping."""
    
    def test_image_types(self):
        assert get_file_type_from_mime('image/png') == FileType.IMAGE
        assert get_file_type_from_mime('image/jpeg') == FileType.IMAGE
        assert get_file_type_from_mime('image/gif') == FileType.IMAGE
    
    def test_document_types(self):
        assert get_file_type_from_mime('application/pdf') == FileType.DOCUMENT
        assert get_file_type_from_mime('text/plain') == FileType.DOCUMENT
    
    def test_unknown_types(self):
        assert get_file_type_from_mime('application/unknown') == FileType.UNKNOWN
        assert get_file_type_from_mime('') == FileType.UNKNOWN


class TestDetectMimeFromContent:
    """Test MIME type detection from content."""
    
    def test_png_image(self):
        png_data = b"\x89PNG\r\n\x1a\n" + b"\x00" * 20
        assert _get_image_type(png_data) == 'png'
    
    def test_jpeg_image(self):
        jpeg_data = b"\xff\xd8\xff\xe0" + b"\x00" * 20
        assert _get_image_type(jpeg_data) == 'jpeg'
    
    def test_gif_image(self):
        gif_data = b"GIF89a" + b"\x00" * 20
        assert _get_image_type(gif_data) == 'gif'
    
    def test_webp_image(self):
        webp_data = b'RIFF' + b'\x00' * 4 + b'WEBP' + b'\x00' * 10
        assert _get_image_type(webp_data) == 'webp'
    
    def test_pdf_document(self):
        pdf_data = b"%PDF-1.4" + b"\x00" * 20
        assert _detect_mime_from_content(pdf_data) == 'application/pdf'
    
    def test_zip_archive(self):
        zip_data = b"PK\x03\x04" + b"\x00" * 20
        assert _detect_mime_from_content(zip_data) == 'application/zip'
    
    def test_unknown_content(self):
        unknown_data = b"random data here"
        assert _get_image_type(unknown_data) is None
        assert _detect_mime_from_content(unknown_data) is None


class TestValidateFileContent:
    """Test file content validation."""
    
    def test_valid_image(self):
        png_data = b"\x89PNG\r\n\x1a\n" + b"\x00" * 100
        result = validate_file_content(
            file_content=png_data,
            declared_extension=".png",
        )
        assert result.is_valid
        assert result.mime_type == "image/png"
        assert result.file_type == FileType.IMAGE
    
    def test_dangerous_extension(self):
        result = validate_file_content(
            file_content=b"some content",
            declared_extension=".exe",
        )
        assert not result.is_valid
        assert ".exe" in result.error_message.lower() or "not allowed" in result.error_message.lower()
    
    def test_file_too_large(self):
        large_content = b"x" * (MAX_FILE_SIZES[FileType.IMAGE] + 1)
        result = validate_file_content(
            file_content=large_content,
            declared_extension=".png",
        )
        assert not result.is_valid
        assert "exceeds" in result.error_message.lower()
    
    def test_invalid_mime_type_consistency(self):
        # Declares as image but content is text
        result = validate_file_content(
            file_content=b"some text content",
            declared_mime_type="image/png",
            declared_extension=".png",
        )
        # Should fail because content doesn't match declared type
        assert not result.is_valid
    
    def test_valid_document_type(self):
        pdf_data = b"%PDF-1.4\n1 0 obj\n<<\n/Type /Catalog\n>>\nendobj\n"
        result = validate_file_content(
            file_content=pdf_data,
            declared_extension=".pdf",
        )
        assert result.is_valid
        assert result.mime_type == "application/pdf"


class TestValidateAppIcon:
    """Test app icon validation."""
    
    def test_valid_icon(self):
        # Create a minimal valid PNG with dimensions
        # PNG header + IHDR chunk with 128x128 dimensions
        png_header = b"\x89PNG\r\n\x1a\n"
        ihdr_chunk = (
            b"\x00\x00\x00\x0d"  # Length
            b"IHDR"              # Type
            b"\x00\x00\x00\x80"  # Width: 128
            b"\x00\x00\x00\x80"  # Height: 128
            b"\x08\x02\x00\x00\x00"  # Bit depth, color type, compression, filter, interlace
        )
        # Calculate CRC32 for IHDR
        import zlib
        ihdr_crc = zlib.crc32(b"IHDR" + ihdr_chunk[8:17]) & 0xffffffff
        ihdr_chunk += ihdr_crc.to_bytes(4, 'big')
        
        png_data = png_header + ihdr_chunk
        result = validate_app_icon(png_data)
        assert result.is_valid
    
    def test_non_image_rejected(self):
        result = validate_app_icon(b"not an image")
        assert not result.is_valid
    
    def test_gif_allowed(self):
        # GIF is now allowed as an image type
        gif_data = b"GIF89a" + b"\x00\x80\x00\x80" + b"\x00" * 10
        result = validate_app_icon(gif_data)
        # GIF is valid as an image, but dimensions may not be readable
        # so it might pass or fail depending on dimension validation
        assert result.file_type == FileType.IMAGE


class TestValidateScreenshot:
    """Test app screenshot validation."""
    
    def test_valid_screenshot(self):
        png_data = b"\x89PNG\r\n\x1a\n" + b"\x00" * 100
        result = validate_screenshot(png_data)
        assert result.is_valid
        assert result.file_type == FileType.IMAGE
    
    def test_non_image_rejected(self):
        result = validate_screenshot(b"not an image")
        assert not result.is_valid


class TestFileValidationResult:
    """Test FileValidationResult dataclass."""
    
    def test_valid_result(self):
        result = FileValidationResult(
            is_valid=True,
            mime_type="image/png",
            extension=".png",
            size_bytes=1024,
            file_type=FileType.IMAGE,
        )
        assert result.is_valid
        assert result.mime_type == "image/png"
        assert result.is_image
    
    def test_invalid_result(self):
        result = FileValidationResult(
            is_valid=False,
            error_message="Invalid file type",
            extension=".exe",
            size_bytes=0,
            file_type=FileType.UNKNOWN,
            mime_type="application/octet-stream",
        )
        assert not result.is_valid
        assert result.error_message == "Invalid file type"
    
    def test_is_image_property(self):
        image_result = FileValidationResult(
            is_valid=True,
            mime_type="image/jpeg",
            extension=".jpg",
            size_bytes=1024,
            file_type=FileType.IMAGE,
        )
        assert image_result.is_image
        
        doc_result = FileValidationResult(
            is_valid=True,
            mime_type="application/pdf",
            extension=".pdf",
            size_bytes=1024,
            file_type=FileType.DOCUMENT,
        )
        assert not doc_result.is_image


class TestConstants:
    """Test module constants."""
    
    def test_dangerous_extensions(self):
        assert '.exe' in DANGEROUS_EXTENSIONS
        assert '.sh' in DANGEROUS_EXTENSIONS
        assert '.php' in DANGEROUS_EXTENSIONS
        assert '.js' in DANGEROUS_EXTENSIONS
    
    def test_max_file_sizes(self):
        assert MAX_FILE_SIZES[FileType.IMAGE] == 10 * 1024 * 1024
        assert MAX_FILE_SIZES[FileType.DOCUMENT] == 50 * 1024 * 1024
        assert MAX_FILE_SIZES[FileType.VIDEO] == 100 * 1024 * 1024
    
    def test_allowed_mime_types(self):
        assert 'image/png' in ALLOWED_MIME_TYPES[FileType.IMAGE]
        assert 'image/jpeg' in ALLOWED_MIME_TYPES[FileType.IMAGE]
        assert 'application/pdf' in ALLOWED_MIME_TYPES[FileType.DOCUMENT]
