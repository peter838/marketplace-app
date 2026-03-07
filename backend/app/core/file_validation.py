"""
File upload validation and security utilities.
Provides comprehensive validation for images and other file types.
"""
import io
import mimetypes
import re
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Optional, Tuple, Union

from app.core.logging import get_logger

logger = get_logger(__name__)


# Python 3.13+ compatible image type detection (imghdr removed)
def _get_image_type(file_bytes: bytes) -> Optional[str]:
    """Detect image type from file bytes."""
    # Check for common image formats by magic bytes
    if file_bytes.startswith(b'\xff\xd8\xff'):
        return 'jpeg'
    elif file_bytes.startswith(b'\x89PNG\r\n\x1a\n'):
        return 'png'
    elif file_bytes.startswith(b'GIF87a') or file_bytes.startswith(b'GIF89a'):
        return 'gif'
    elif file_bytes.startswith(b'RIFF') and file_bytes[8:12] == b'WEBP':
        return 'webp'
    elif file_bytes.startswith(b'BM'):
        return 'bmp'
    elif file_bytes.startswith(b'\x49\x49\x2a\x00') or file_bytes.startswith(b'\x4d\x4d\x00\x2a'):
        return 'tiff'
    elif file_bytes.startswith(b'\x00\x00\x01\x00') or file_bytes.startswith(b'\x00\x00\x02\x00'):
        return 'ico'
    return None


class FileValidationError(Exception):
    """Raised when file validation fails."""
    pass


class FileType(Enum):
    """Supported file types for upload."""
    IMAGE = "image"
    DOCUMENT = "document"
    VIDEO = "video"
    AUDIO = "audio"
    ARCHIVE = "archive"
    UNKNOWN = "unknown"


@dataclass
class FileValidationResult:
    """Result of file validation."""
    is_valid: bool
    file_type: FileType
    mime_type: str
    extension: str
    size_bytes: int
    error_message: Optional[str] = None
    width: Optional[int] = None
    height: Optional[int] = None
    
    @property
    def is_image(self) -> bool:
        return self.file_type == FileType.IMAGE


# Maximum file sizes (in bytes)
MAX_FILE_SIZES = {
    FileType.IMAGE: 10 * 1024 * 1024,      # 10MB
    FileType.DOCUMENT: 50 * 1024 * 1024,   # 50MB
    FileType.VIDEO: 100 * 1024 * 1024,     # 100MB
    FileType.AUDIO: 20 * 1024 * 1024,      # 20MB
    FileType.ARCHIVE: 100 * 1024 * 1024,   # 100MB
}

# Allowed MIME types per file category
ALLOWED_MIME_TYPES = {
    FileType.IMAGE: {
        'image/jpeg', 'image/png', 'image/gif', 'image/webp', 
        'image/svg+xml', 'image/bmp', 'image/tiff'
    },
    FileType.DOCUMENT: {
        'application/pdf', 'text/plain', 'text/markdown',
        'application/msword', 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
        'application/vnd.ms-excel', 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        'application/vnd.ms-powerpoint', 'application/vnd.openxmlformats-officedocument.presentationml.presentation'
    },
    FileType.VIDEO: {
        'video/mp4', 'video/webm', 'video/ogg', 'video/quicktime'
    },
    FileType.AUDIO: {
        'audio/mpeg', 'audio/ogg', 'audio/wav', 'audio/webm'
    },
    FileType.ARCHIVE: {
        'application/zip', 'application/x-tar', 'application/gzip'
    }
}

# Dangerous extensions to block
DANGEROUS_EXTENSIONS = {
    '.exe', '.dll', '.bat', '.cmd', '.sh', '.php', '.jsp', '.asp', '.aspx',
    '.py', '.rb', '.pl', '.cgi', '.jar', '.war', '.ear', '.ps1', '.vbs',
    '.js', '.wsf', '.hta', '.scr', '.msi', '.com', '.pif', '.gadget'
}


def sanitize_filename(filename: str) -> str:
    """
    Sanitize filename to prevent path traversal and ensure safety.
    
    Args:
        filename: Original filename
        
    Returns:
        Sanitized filename
    """
    # Remove path components
    filename = Path(filename).name
    
    # Remove null bytes
    filename = filename.replace('\x00', '')
    
    # Replace dangerous characters
    filename = re.sub(r'[<>:"/\\|?*\x00-\x1f]', '_', filename)
    
    # Limit length
    if len(filename) > 255:
        name, ext = Path(filename).stem, Path(filename).suffix
        filename = name[:255 - len(ext)] + ext
    
    # Ensure filename is not empty
    if not filename or filename == '.' or filename == '..':
        filename = 'unnamed_file'
    
    return filename


def get_file_type_from_mime(mime_type: str) -> FileType:
    """Determine file type from MIME type."""
    for file_type, mime_types in ALLOWED_MIME_TYPES.items():
        if mime_type in mime_types:
            return file_type
    return FileType.UNKNOWN


def validate_file_content(
    file_content: bytes,
    declared_mime_type: Optional[str] = None,
    declared_extension: Optional[str] = None,
    max_size: Optional[int] = None
) -> FileValidationResult:
    """
    Validate file content for security and compliance.
    
    Args:
        file_content: Raw file bytes
        declared_mime_type: MIME type declared by client
        declared_extension: File extension declared by client
        max_size: Maximum allowed size (uses default if not specified)
        
    Returns:
        FileValidationResult with validation details
    """
    size_bytes = len(file_content)
    
    # Detect actual file type from content
    detected_type = _get_image_type(file_content)
    
    if detected_type:
        actual_mime_type = f'image/{detected_type}'
        file_type = FileType.IMAGE
    else:
        # Try to detect from magic bytes for other types
        actual_mime_type = _detect_mime_from_content(file_content) or 'application/octet-stream'
        file_type = get_file_type_from_mime(actual_mime_type)
    
    # Validate extension
    if declared_extension:
        declared_extension = declared_extension.lower()
        if declared_extension in DANGEROUS_EXTENSIONS:
            return FileValidationResult(
                is_valid=False,
                file_type=file_type,
                mime_type=actual_mime_type,
                extension=declared_extension or '',
                size_bytes=size_bytes,
                error_message=f"File type '{declared_extension}' is not allowed for security reasons"
            )
    
    # Check file size
    size_limit = max_size or MAX_FILE_SIZES.get(file_type, 10 * 1024 * 1024)
    if size_bytes > size_limit:
        return FileValidationResult(
            is_valid=False,
            file_type=file_type,
            mime_type=actual_mime_type,
            extension=declared_extension or '',
            size_bytes=size_bytes,
            error_message=f"File size ({size_bytes / 1024 / 1024:.1f}MB) exceeds limit ({size_limit / 1024 / 1024:.1f}MB)"
        )
    
    # For images, validate dimensions
    width, height = None, None
    if file_type == FileType.IMAGE:
        width, height = _get_image_dimensions(file_content)
        if width and height:
            max_dimension = 4096
            if width > max_dimension or height > max_dimension:
                return FileValidationResult(
                    is_valid=False,
                    file_type=file_type,
                    mime_type=actual_mime_type,
                    extension=declared_extension or '',
                    size_bytes=size_bytes,
                    error_message=f"Image dimensions ({width}x{height}) exceed maximum ({max_dimension}x{max_dimension})"
                )
    
    # Validate MIME type consistency
    if declared_mime_type and declared_mime_type != actual_mime_type:
        # Check if the declared type is in the same category
        declared_type = get_file_type_from_mime(declared_mime_type)
        if declared_type != file_type:
            return FileValidationResult(
                is_valid=False,
                file_type=file_type,
                mime_type=actual_mime_type,
                extension=declared_extension or '',
                size_bytes=size_bytes,
                error_message=f"File content does not match declared type (declared: {declared_mime_type}, actual: {actual_mime_type})"
            )
    
    return FileValidationResult(
        is_valid=True,
        file_type=file_type,
        mime_type=actual_mime_type,
        extension=declared_extension or Path(actual_mime_type).suffix if actual_mime_type else '',
        size_bytes=size_bytes,
        width=width,
        height=height
    )


def _detect_mime_from_content(file_bytes: bytes) -> Optional[str]:
    """Detect MIME type from file content magic bytes."""
    # PDF
    if file_bytes.startswith(b'%PDF'):
        return 'application/pdf'
    # ZIP (also covers docx, xlsx, etc.)
    if file_bytes.startswith(b'PK\x03\x04') or file_bytes.startswith(b'PK\x05\x06'):
        return 'application/zip'
    # GZIP
    if file_bytes.startswith(b'\x1f\x8b'):
        return 'application/gzip'
    # MP4
    if file_bytes[4:8] == b'ftyp':
        return 'video/mp4'
    # WebM
    if file_bytes.startswith(b'\x1aE\xdf\xa3'):
        return 'video/webm'
    return None


def _get_image_dimensions(file_bytes: bytes) -> Tuple[Optional[int], Optional[int]]:
    """Get image dimensions from file bytes."""
    try:
        img_type = _get_image_type(file_bytes)
        if not img_type:
            return None, None
        
        if img_type == 'jpeg':
            return _get_jpeg_dimensions(file_bytes)
        elif img_type == 'png':
            return _get_png_dimensions(file_bytes)
        elif img_type == 'gif':
            return _get_gif_dimensions(file_bytes)
    except Exception as e:
        logger.warning("Failed to get image dimensions", error=str(e))
    
    return None, None


def _get_jpeg_dimensions(file_bytes: bytes) -> Tuple[Optional[int], Optional[int]]:
    """Extract dimensions from JPEG file."""
    i = 0
    while i < len(file_bytes):
        if file_bytes[i] != 0xFF:
            i += 1
            continue
        marker = file_bytes[i + 1] if i + 1 < len(file_bytes) else 0
        if marker == 0xD8:  # SOI
            i += 2
            continue
        if marker == 0xD9:  # EOI
            break
        if 0xC0 <= marker <= 0xCF and marker not in [0xC4, 0xC8, 0xCC]:
            # SOF markers
            if i + 9 < len(file_bytes):
                height = (file_bytes[i + 5] << 8) | file_bytes[i + 6]
                width = (file_bytes[i + 7] << 8) | file_bytes[i + 8]
                return width, height
        # Skip segment
        if i + 3 < len(file_bytes):
            length = (file_bytes[i + 2] << 8) | file_bytes[i + 3]
            i += 2 + length
        else:
            break
    return None, None


def _get_png_dimensions(file_bytes: bytes) -> Tuple[Optional[int], Optional[int]]:
    """Extract dimensions from PNG file."""
    if len(file_bytes) >= 24:
        width = int.from_bytes(file_bytes[16:20], 'big')
        height = int.from_bytes(file_bytes[20:24], 'big')
        return width, height
    return None, None


def _get_gif_dimensions(file_bytes: bytes) -> Tuple[Optional[int], Optional[int]]:
    """Extract dimensions from GIF file."""
    if len(file_bytes) >= 10:
        width = file_bytes[6] | (file_bytes[7] << 8)
        height = file_bytes[8] | (file_bytes[9] << 8)
        return width, height
    return None, None


def validate_app_icon(file_content: bytes) -> FileValidationResult:
    """
    Validate app icon with specific requirements.
    
    Requirements:
    - Must be an image
    - Square aspect ratio
    - Minimum 64x64 pixels
    - Maximum 1024x1024 pixels
    """
    result = validate_file_content(
        file_content,
        max_size=MAX_FILE_SIZES[FileType.IMAGE]
    )
    
    if not result.is_valid:
        return result
    
    if result.file_type != FileType.IMAGE:
        return FileValidationResult(
            is_valid=False,
            file_type=result.file_type,
            mime_type=result.mime_type,
            extension=result.extension,
            size_bytes=result.size_bytes,
            error_message="App icon must be an image file"
        )
    
    if result.width and result.height:
        min_size, max_size = 64, 1024
        
        if result.width != result.height:
            return FileValidationResult(
                is_valid=False,
                file_type=result.file_type,
                mime_type=result.mime_type,
                extension=result.extension,
                size_bytes=result.size_bytes,
                error_message=f"App icon must be square (got {result.width}x{result.height})"
            )
        
        if result.width < min_size:
            return FileValidationResult(
                is_valid=False,
                file_type=result.file_type,
                mime_type=result.mime_type,
                extension=result.extension,
                size_bytes=result.size_bytes,
                error_message=f"App icon too small (minimum {min_size}x{min_size}, got {result.width}x{result.height})"
            )
        
        if result.width > max_size:
            return FileValidationResult(
                is_valid=False,
                file_type=result.file_type,
                mime_type=result.mime_type,
                extension=result.extension,
                size_bytes=result.size_bytes,
                error_message=f"App icon too large (maximum {max_size}x{max_size}, got {result.width}x{result.height})"
            )
    
    return result


def validate_screenshot(file_content: bytes) -> FileValidationResult:
    """
    Validate app screenshot with specific requirements.
    
    Requirements:
    - Must be an image
    - Maximum 4096x4096 pixels
    """
    result = validate_file_content(
        file_content,
        max_size=MAX_FILE_SIZES[FileType.IMAGE]
    )
    
    if not result.is_valid:
        return result
    
    if result.file_type != FileType.IMAGE:
        return FileValidationResult(
            is_valid=False,
            file_type=result.file_type,
            mime_type=result.mime_type,
            extension=result.extension,
            size_bytes=result.size_bytes,
            error_message="Screenshot must be an image file"
        )
    
    return result
