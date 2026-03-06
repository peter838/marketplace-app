"""
File upload validation and security utilities.
Provides comprehensive validation for images and other file types.
"""
import imghdr
import io
import mimetypes
import re
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Optional, Tuple, Union

from app.core.logging import get_logger

logger = get_logger(__name__)


class FileValidationError(Exception):
    """Raised when file validation fails."""
    pass


class FileType(Enum):
    """Supported file types for upload."""
    IMAGE = "image"
    DOCUMENT = "document"
    VIDEO = "video"


@dataclass
class FileValidationResult:
    """Result of file validation."""
    is_valid: bool
    error_message: Optional[str] = None
    detected_mime_type: Optional[str] = None
    file_extension: Optional[str] = None
    file_size_bytes: Optional[int] = None
    sanitized_filename: Optional[str] = None


# Allowed MIME types for each file category
ALLOWED_IMAGE_TYPES = {
    "image/jpeg",
    "image/png",
    "image/gif",
    "image/webp",
    "image/svg+xml",
}

ALLOWED_DOCUMENT_TYPES = {
    "application/pdf",
    "text/plain",
    "text/markdown",
}

ALLOWED_VIDEO_TYPES = {
    "video/mp4",
    "video/webm",
    "video/ogg",
}

# Maximum file sizes (in bytes)
MAX_FILE_SIZES = {
    FileType.IMAGE: 10 * 1024 * 1024,      # 10 MB
    FileType.DOCUMENT: 50 * 1024 * 1024,   # 50 MB
    FileType.VIDEO: 100 * 1024 * 1024,     # 100 MB
}

# Image dimension limits
MAX_IMAGE_DIMENSIONS = {
    "width": 4096,
    "height": 4096,
}

# Dangerous file extensions to block
DANGEROUS_EXTENSIONS = {
    ".exe", ".dll", ".bat", ".cmd", ".sh", ".php", ".jsp", ".asp", ".aspx",
    ".py", ".rb", ".pl", ".cgi", ".jar", ".war", ".ear", ".ps1", ".vbs",
    ".js", ".html", ".htm", ".svg",  # SVG can contain scripts
}


def sanitize_filename(filename: Optional[str]) -> Optional[str]:
    """
    Sanitize a filename to prevent path traversal and other attacks.
    
    Args:
        filename: Original filename
        
    Returns:
        Sanitized filename or None if invalid
    """
    if not filename:
        return None
    
    # Remove path traversal attempts
    filename = Path(filename).name
    
    # Remove null bytes
    filename = filename.replace("\x00", "")
    
    # Remove control characters
    filename = re.sub(r"[\x00-\x1f\x7f-\x9f]", "", filename)
    
    # Limit length
    max_length = 255
    if len(filename) > max_length:
        name, ext = Path(filename).stem, Path(filename).suffix
        filename = name[:max_length - len(ext)] + ext
    
    # Ensure filename is not empty after sanitization
    if not filename or filename == "." or filename == "..":
        return None
    
    return filename


def get_file_extension(filename: str) -> str:
    """Get lowercase file extension from filename."""
    return Path(filename).suffix.lower()


def detect_mime_type(file_content: bytes, filename: str) -> Optional[str]:
    """
    Detect MIME type from file content using multiple methods.
    
    Args:
        file_content: Raw file bytes
        filename: Original filename for fallback
        
    Returns:
        Detected MIME type or None
    """
    # Try python-magic if available (more reliable)
    try:
        import magic
        mime = magic.from_buffer(file_content, mime=True)
        if mime and mime != "application/octet-stream":
            return mime
    except ImportError:
        pass
    
    # Try imghdr for images
    image_type = imghdr.what(None, file_content)
    if image_type:
        mime_map = {
            "jpeg": "image/jpeg",
            "png": "image/png",
            "gif": "image/gif",
            "webp": "image/webp",
        }
        return mime_map.get(image_type)
    
    # Fallback to mimetypes module
    mime_type, _ = mimetypes.guess_type(filename)
    return mime_type


def validate_image_dimensions(file_content: bytes) -> Tuple[bool, Optional[str]]:
    """
    Validate image dimensions are within limits.
    
    Args:
        file_content: Raw image bytes
        
    Returns:
        Tuple of (is_valid, error_message)
    """
    try:
        from PIL import Image
        
        img = Image.open(io.BytesIO(file_content))
        width, height = img.size
        
        if width > MAX_IMAGE_DIMENSIONS["width"]:
            return False, f"Image width {width}px exceeds maximum {MAX_IMAGE_DIMENSIONS['width']}px"
        
        if height > MAX_IMAGE_DIMENSIONS["height"]:
            return False, f"Image height {height}px exceeds maximum {MAX_IMAGE_DIMENSIONS['height']}px"
        
        return True, None
        
    except ImportError:
        # PIL not installed, skip dimension check
        return True, None
    except Exception as e:
        return False, f"Could not validate image dimensions: {str(e)}"


def validate_file_content(
    file_content: bytes,
    filename: str,
    file_type: FileType,
    expected_mime_types: Optional[set] = None,
) -> FileValidationResult:
    """
    Validate file content for security and compliance.
    
    Args:
        file_content: Raw file bytes
        filename: Original filename
        file_type: Expected file type category
        expected_mime_types: Optional set of allowed MIME types (overrides defaults)
        
    Returns:
        FileValidationResult with validation status and details
    """
    # Sanitize filename
    sanitized_filename = sanitize_filename(filename)
    if not sanitized_filename:
        return FileValidationResult(
            is_valid=False,
            error_message="Invalid filename",
        )
    
    # Check file extension
    extension = get_file_extension(sanitized_filename)
    if extension in DANGEROUS_EXTENSIONS:
        return FileValidationResult(
            is_valid=False,
            error_message=f"File type '{extension}' is not allowed for security reasons",
            sanitized_filename=sanitized_filename,
        )
    
    # Check file size
    file_size = len(file_content)
    max_size = MAX_FILE_SIZES.get(file_type, 10 * 1024 * 1024)
    if file_size > max_size:
        return FileValidationResult(
            is_valid=False,
            error_message=f"File size {file_size / 1024 / 1024:.1f}MB exceeds maximum {max_size / 1024 / 1024:.0f}MB",
            file_size_bytes=file_size,
            sanitized_filename=sanitized_filename,
        )
    
    # Detect MIME type from content
    detected_mime = detect_mime_type(file_content, sanitized_filename)
    
    # Determine allowed MIME types
    if expected_mime_types:
        allowed_types = expected_mime_types
    else:
        allowed_types = {
            FileType.IMAGE: ALLOWED_IMAGE_TYPES,
            FileType.DOCUMENT: ALLOWED_DOCUMENT_TYPES,
            FileType.VIDEO: ALLOWED_VIDEO_TYPES,
        }.get(file_type, set())
    
    # Validate MIME type
    if detected_mime and detected_mime not in allowed_types:
        return FileValidationResult(
            is_valid=False,
            error_message=f"File type '{detected_mime}' is not allowed. Allowed types: {', '.join(sorted(allowed_types))}",
            detected_mime_type=detected_mime,
            file_size_bytes=file_size,
            sanitized_filename=sanitized_filename,
        )
    
    # Additional validation for images
    if file_type == FileType.IMAGE:
        is_valid, error = validate_image_dimensions(file_content)
        if not is_valid:
            return FileValidationResult(
                is_valid=False,
                error_message=error,
                detected_mime_type=detected_mime,
                file_size_bytes=file_size,
                sanitized_filename=sanitized_filename,
            )
    
    return FileValidationResult(
        is_valid=True,
        detected_mime_type=detected_mime,
        file_extension=extension,
        file_size_bytes=file_size,
        sanitized_filename=sanitized_filename,
    )


def validate_image_file(
    file_content: bytes,
    filename: str,
    allowed_types: Optional[set] = None,
) -> FileValidationResult:
    """
    Convenience function to validate image uploads.
    
    Args:
        file_content: Raw image bytes
        filename: Original filename
        allowed_types: Optional set of allowed MIME types
        
    Returns:
        FileValidationResult
    """
    return validate_file_content(
        file_content=file_content,
        filename=filename,
        file_type=FileType.IMAGE,
        expected_mime_types=allowed_types or ALLOWED_IMAGE_TYPES,
    )


def validate_app_icon(file_content: bytes, filename: str) -> FileValidationResult:
    """
    Validate app icon upload (stricter than general images).
    
    Args:
        file_content: Raw image bytes
        filename: Original filename
        
    Returns:
        FileValidationResult
    """
    # Icons should be square and reasonable size
    result = validate_image_file(
        file_content=file_content,
        filename=filename,
        allowed_types={"image/png", "image/jpeg", "image/webp"},
    )
    
    if not result.is_valid:
        return result
    
    # Additional icon-specific validation
    try:
        from PIL import Image
        img = Image.open(io.BytesIO(file_content))
        width, height = img.size
        
        # Icons should be square or close to it
        aspect_ratio = width / height
        if aspect_ratio < 0.8 or aspect_ratio > 1.2:
            logger.warning(
                "App icon is not square",
                filename=filename,
                width=width,
                height=height,
            )
        
        # Recommended minimum size for icons
        if width < 64 or height < 64:
            logger.warning(
                "App icon is smaller than recommended 64x64",
                filename=filename,
                width=width,
                height=height,
            )
            
    except ImportError:
        pass
    except Exception as e:
        logger.warning("Could not validate icon dimensions", error=str(e))
    
    return result


def validate_app_screenshot(file_content: bytes, filename: str) -> FileValidationResult:
    """
    Validate app screenshot upload.
    
    Args:
        file_content: Raw image bytes
        filename: Original filename
        
    Returns:
        FileValidationResult
    """
    return validate_image_file(
        file_content=file_content,
        filename=filename,
        allowed_types={"image/png", "image/jpeg", "image/webp"},
    )
