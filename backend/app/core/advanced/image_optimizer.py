"""
Image Optimization Service

Provides WebP conversion, responsive image generation, and CDN integration helpers.
"""
import io
import hashlib
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union, BinaryIO
import asyncio

from app.core.logging import get_logger

logger = get_logger(__name__)


class ImageFormat(str, Enum):
    """Supported image formats."""
    WEBP = "webp"
    JPEG = "jpeg"
    PNG = "png"
    AVIF = "avif"


class ImageSize(str, Enum):
    """Standard responsive image sizes."""
    THUMBNAIL = "thumbnail"      # 150x150
    SMALL = "small"              # 320x240
    MEDIUM = "medium"            # 640x480
    LARGE = "large"              # 1024x768
    XLARGE = "xlarge"            # 1920x1080
    ORIGINAL = "original"        # Keep original size


# Size dimensions
SIZE_DIMENSIONS: Dict[ImageSize, Tuple[int, int]] = {
    ImageSize.THUMBNAIL: (150, 150),
    ImageSize.SMALL: (320, 240),
    ImageSize.MEDIUM: (640, 480),
    ImageSize.LARGE: (1024, 768),
    ImageSize.XLARGE: (1920, 1080),
}


@dataclass
class OptimizationResult:
    """Result of image optimization."""
    success: bool
    original_size: int
    optimized_size: int
    format: ImageFormat
    width: int
    height: int
    data: Optional[bytes]
    url: Optional[str]
    error: Optional[str] = None
    
    @property
    def compression_ratio(self) -> float:
        """Calculate compression ratio."""
        if self.original_size > 0:
            return 1.0 - (self.optimized_size / self.original_size)
        return 0.0
    
    @property
    def savings_percent(self) -> float:
        """Get savings as percentage."""
        return self.compression_ratio * 100


@dataclass
class ResponsiveImageSet:
    """Set of responsive images for different screen sizes."""
    original: OptimizationResult
    variants: Dict[ImageSize, OptimizationResult]
    srcset: str
    sizes_attribute: str
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "original": {
                "url": self.original.url,
                "width": self.original.width,
                "height": self.original.height,
                "size": self.original.optimized_size,
            },
            "variants": {
                size.value: {
                    "url": result.url,
                    "width": result.width,
                    "height": result.height,
                    "size": result.optimized_size,
                }
                for size, result in self.variants.items()
            },
            "srcset": self.srcset,
            "sizes": self.sizes_attribute,
        }


class ImageOptimizer:
    """
    Image optimization service with WebP conversion and responsive images.
    
    Features:
    - WebP conversion for better compression
    - Responsive image generation
    - CDN URL generation
    - Lazy loading support
    - Format detection and optimization
    """
    
    # Quality settings for different formats
    QUALITY_SETTINGS: Dict[ImageFormat, int] = {
        ImageFormat.WEBP: 85,
        ImageFormat.JPEG: 90,
        ImageFormat.PNG: 95,
        ImageFormat.AVIF: 80,
    }
    
    # MIME type mapping
    MIME_TYPES: Dict[ImageFormat, str] = {
        ImageFormat.WEBP: "image/webp",
        ImageFormat.JPEG: "image/jpeg",
        ImageFormat.PNG: "image/png",
        ImageFormat.AVIF: "image/avif",
    }
    
    def __init__(
        self,
        storage_backend=None,
        cdn_base_url: Optional[str] = None,
        enable_webp: bool = True,
        enable_avif: bool = False,  # AVIF is slower to encode
    ):
        self._storage = storage_backend
        self._cdn_base_url = cdn_base_url
        self._enable_webp = enable_webp
        self._enable_avif = enable_avif
        self._pil_available = self._check_pil()
    
    def _check_pil(self) -> bool:
        """Check if PIL/Pillow is available."""
        try:
            from PIL import Image
            return True
        except ImportError:
            logger.warning("PIL/Pillow not available. Image optimization disabled.")
            return False
    
    async def optimize(
        self,
        image_data: Union[bytes, BinaryIO],
        target_format: Optional[ImageFormat] = None,
        max_width: Optional[int] = None,
        max_height: Optional[int] = None,
        quality: Optional[int] = None,
        preserve_aspect: bool = True,
    ) -> OptimizationResult:
        """
        Optimize an image.
        
        Args:
            image_data: Raw image bytes or file-like object
            target_format: Target format (default: WebP if enabled)
            max_width: Maximum width (None = no limit)
            max_height: Maximum height (None = no limit)
            quality: Compression quality (None = use default)
            preserve_aspect: Whether to preserve aspect ratio
            
        Returns:
            OptimizationResult with optimized image data
        """
        if not self._pil_available:
            return OptimizationResult(
                success=False,
                original_size=0,
                optimized_size=0,
                format=target_format or ImageFormat.WEBP,
                width=0,
                height=0,
                data=None,
                url=None,
                error="PIL/Pillow not available",
            )
        
        from PIL import Image
        
        try:
            # Read image data
            if isinstance(image_data, bytes):
                original_size = len(image_data)
                image = Image.open(io.BytesIO(image_data))
            else:
                image_data.seek(0)
                data = image_data.read()
                original_size = len(data)
                image = Image.open(io.BytesIO(data))
            
            original_width, original_height = image.size
            
            # Determine target format
            if target_format is None:
                if self._enable_webp:
                    target_format = ImageFormat.WEBP
                elif image.format:
                    target_format = ImageFormat(image.format.lower())
                else:
                    target_format = ImageFormat.JPEG
            
            # Convert to RGB if necessary
            if target_format in (ImageFormat.JPEG, ImageFormat.WEBP, ImageFormat.AVIF):
                if image.mode in ("RGBA", "P"):
                    # Create white background for transparency
                    background = Image.new("RGB", image.size, (255, 255, 255))
                    if image.mode == "P":
                        image = image.convert("RGBA")
                    background.paste(image, mask=image.split()[-1])
                    image = background
                elif image.mode != "RGB":
                    image = image.convert("RGB")
            
            # Resize if needed
            new_width, new_height = original_width, original_height
            if max_width or max_height:
                if preserve_aspect:
                    image.thumbnail(
                        (max_width or original_width, max_height or original_height),
                        Image.Resampling.LANCZOS
                    )
                    new_width, new_height = image.size
                else:
                    new_width = max_width or original_width
                    new_height = max_height or original_height
                    image = image.resize((new_width, new_height), Image.Resampling.LANCZOS)
            
            # Determine quality
            if quality is None:
                quality = self.QUALITY_SETTINGS.get(target_format, 85)
            
            # Save to buffer
            output = io.BytesIO()
            save_kwargs: Dict[str, Any] = {"quality": quality, "optimize": True}
            
            if target_format == ImageFormat.WEBP:
                save_kwargs["method"] = 6  # Best compression
            elif target_format == ImageFormat.PNG:
                save_kwargs = {"optimize": True}
            
            image.save(output, format=target_format.value.upper(), **save_kwargs)
            optimized_data = output.getvalue()
            optimized_size = len(optimized_data)
            
            return OptimizationResult(
                success=True,
                original_size=original_size,
                optimized_size=optimized_size,
                format=target_format,
                width=new_width,
                height=new_height,
                data=optimized_data,
                url=None,  # Will be set after upload
            )
            
        except Exception as e:
            logger.error("Image optimization failed", error=str(e))
            return OptimizationResult(
                success=False,
                original_size=0,
                optimized_size=0,
                format=target_format or ImageFormat.WEBP,
                width=0,
                height=0,
                data=None,
                url=None,
                error=str(e),
            )
    
    async def create_responsive_set(
        self,
        image_data: Union[bytes, BinaryIO],
        sizes: Optional[List[ImageSize]] = None,
        generate_srcset: bool = True,
    ) -> ResponsiveImageSet:
        """
        Create a set of responsive images.
        
        Args:
            image_data: Original image data
            sizes: List of sizes to generate (default: all except original)
            generate_srcset: Whether to generate srcset attribute
            
        Returns:
            ResponsiveImageSet with all variants
        """
        if sizes is None:
            sizes = [ImageSize.THUMBNAIL, ImageSize.SMALL, ImageSize.MEDIUM, ImageSize.LARGE]
        
        # Optimize original first
        original = await self.optimize(image_data, target_format=ImageFormat.WEBP)
        
        variants: Dict[ImageSize, OptimizationResult] = {}
        
        # Generate variants
        for size in sizes:
            if size == ImageSize.ORIGINAL:
                continue
            
            dimensions = SIZE_DIMENSIONS.get(size)
            if dimensions:
                # Reset data for each optimization
                if isinstance(image_data, bytes):
                    data = image_data
                else:
                    image_data.seek(0)
                    data = image_data.read()
                
                result = await self.optimize(
                    data,
                    target_format=ImageFormat.WEBP,
                    max_width=dimensions[0],
                    max_height=dimensions[1],
                )
                
                if result.success:
                    variants[size] = result
        
        # Generate srcset
        srcset = ""
        sizes_attr = ""
        
        if generate_srcset and variants:
            srcset_parts = []
            for size in [ImageSize.SMALL, ImageSize.MEDIUM, ImageSize.LARGE]:
                if size in variants:
                    result = variants[size]
                    if result.url:
                        srcset_parts.append(f"{result.url} {result.width}w")
            
            srcset = ", ".join(srcset_parts)
            
            # Standard sizes attribute
            sizes_attr = "(max-width: 640px) 100vw, (max-width: 1024px) 50vw, 33vw"
        
        return ResponsiveImageSet(
            original=original,
            variants=variants,
            srcset=srcset,
            sizes_attribute=sizes_attr,
        )
    
    def generate_cdn_url(
        self,
        image_path: str,
        width: Optional[int] = None,
        height: Optional[int] = None,
        format: Optional[ImageFormat] = None,
        quality: Optional[int] = None,
    ) -> str:
        """
        Generate CDN URL with transformation parameters.
        
        This is a generic implementation - actual CDN integration depends on provider.
        """
        if not self._cdn_base_url:
            return image_path
        
        params = []
        
        if width:
            params.append(f"w={width}")
        if height:
            params.append(f"h={height}")
        if format:
            params.append(f"f={format.value}")
        if quality:
            params.append(f"q={quality}")
        
        url = f"{self._cdn_base_url}/{image_path}"
        
        if params:
            url += "?" + "&".join(params)
        
        return url
    
    def generate_html_picture(
        self,
        image_set: ResponsiveImageSet,
        alt: str = "",
        class_name: Optional[str] = None,
        loading: str = "lazy",
    ) -> str:
        """
        Generate HTML picture element with WebP and fallback.
        
        Args:
            image_set: Responsive image set
            alt: Alt text
            class_name: CSS class
            loading: Loading strategy (lazy, eager, auto)
            
        Returns:
            HTML picture element
        """
        classes = f' class="{class_name}"' if class_name else ""
        
        html = f'<picture{classes}>\n'
        
        # WebP source
        if image_set.srcset:
            html += f'  <source srcset="{image_set.srcset}" sizes="{image_set.sizes_attribute}" type="image/webp">\n'
        
        # Fallback image
        original = image_set.original
        html += f'  <img src="{original.url or ''}" alt="{alt}" width="{original.width}" height="{original.height}" loading="{loading}">\n'
        
        html += '</picture>'
        
        return html
    
    async def upload_to_storage(
        self,
        result: OptimizationResult,
        path: str,
        content_type: Optional[str] = None,
    ) -> str:
        """
        Upload optimized image to storage.
        
        Args:
            result: Optimization result with image data
            path: Storage path
            content_type: MIME type
            
        Returns:
            Public URL of uploaded image
        """
        if not result.success or not result.data:
            raise ValueError("Cannot upload failed optimization result")
        
        if not self._storage:
            raise ValueError("No storage backend configured")
        
        if content_type is None:
            content_type = self.MIME_TYPES.get(result.format, "image/webp")
        
        # Upload and get URL
        url = await self._storage.upload(
            path=path,
            data=result.data,
            content_type=content_type,
        )
        
        return url
    
    def get_mime_type(self, format: ImageFormat) -> str:
        """Get MIME type for image format."""
        return self.MIME_TYPES.get(format, "application/octet-stream")
    
    def get_format_from_mime(self, mime_type: str) -> Optional[ImageFormat]:
        """Get image format from MIME type."""
        for fmt, mime in self.MIME_TYPES.items():
            if mime == mime_type:
                return fmt
        return None


# Global instance
image_optimizer = ImageOptimizer()
