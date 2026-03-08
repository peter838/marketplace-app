"""
Image optimization service for the marketplace.

Features:
- On-the-fly image resizing and format conversion
- WebP/AVIF format support with fallbacks
- Lazy loading support
- CDN integration helpers
- Image metadata extraction
"""
import io
import hashlib
from typing import Optional, Dict, List, Tuple, BinaryIO
from dataclasses import dataclass
from enum import Enum
from pathlib import Path

from app.core.logging import get_logger
from app.core.config import settings

logger = get_logger(__name__)


class ImageFormat(Enum):
    """Supported image formats."""
    JPEG = "jpeg"
    PNG = "png"
    WEBP = "webp"
    AVIF = "avif"
    GIF = "gif"
    SVG = "svg"


class ImageSize(Enum):
    """Predefined image sizes."""
    THUMBNAIL = (150, 150)
    SMALL = (300, 300)
    MEDIUM = (600, 600)
    LARGE = (1200, 1200)
    XLARGE = (1920, 1920)


@dataclass
class ImageMetadata:
    """Image metadata."""
    width: int
    height: int
    format: str
    size_bytes: int
    has_transparency: bool
    is_animated: bool


@dataclass
class OptimizedImage:
    """Optimized image result."""
    content: bytes
    format: ImageFormat
    width: int
    height: int
    original_size: int
    optimized_size: int
    content_type: str


class ImageOptimizer:
    """
    Image optimization service.
    
    Supports Pillow for basic operations and optional advanced libraries.
    """
    
    # Quality settings for different formats
    QUALITY_SETTINGS = {
        ImageFormat.JPEG: 85,
        ImageFormat.WEBP: 85,
        ImageFormat.AVIF: 80,
        ImageFormat.PNG: 9,  # Compression level
    }
    
    # Content type mapping
    CONTENT_TYPES = {
        ImageFormat.JPEG: "image/jpeg",
        ImageFormat.PNG: "image/png",
        ImageFormat.WEBP: "image/webp",
        ImageFormat.AVIF: "image/avif",
        ImageFormat.GIF: "image/gif",
        ImageFormat.SVG: "image/svg+xml",
    }
    
    def __init__(self):
        self._cache: Dict[str, bytes] = {}
        self._cache_max_size = 100  # Max cached images
    
    async def optimize(
        self,
        image_data: bytes,
        target_format: Optional[ImageFormat] = None,
        max_width: Optional[int] = None,
        max_height: Optional[int] = None,
        quality: Optional[int] = None
    ) -> OptimizedImage:
        """
        Optimize an image.
        
        Args:
            image_data: Original image bytes
            target_format: Desired output format
            max_width: Maximum width
            max_height: Maximum height
            quality: Quality setting (1-100)
            
        Returns:
            OptimizedImage with result
        """
        try:
            from PIL import Image
        except ImportError:
            logger.error("Pillow not installed. Image optimization unavailable.")
            raise RuntimeError("Image optimization requires Pillow")
        
        original_size = len(image_data)
        
        # Load image
        img = Image.open(io.BytesIO(image_data))
        
        # Get metadata
        metadata = self._get_metadata(img, original_size)
        
        # Determine target format
        if target_format is None:
            target_format = self._select_optimal_format(metadata)
        
        # Resize if needed
        if max_width or max_height:
            img = self._resize_image(img, max_width, max_height)
        
        # Convert format
        if target_format == ImageFormat.JPEG and metadata.has_transparency:
            # Remove transparency for JPEG
            img = img.convert("RGB")
        
        # Save to buffer
        output = io.BytesIO()
        save_kwargs = self._get_save_kwargs(target_format, quality)
        img.save(output, format=target_format.value.upper(), **save_kwargs)
        output.seek(0)
        
        optimized_data = output.read()
        
        # Log optimization results
        savings = original_size - len(optimized_data)
        savings_pct = (savings / original_size * 100) if original_size > 0 else 0
        
        logger.info(
            "Image optimized",
            original_size=original_size,
            optimized_size=len(optimized_data),
            savings_bytes=savings,
            savings_percent=f"{savings_pct:.1f}%",
            format=target_format.value,
            width=img.width,
            height=img.height
        )
        
        return OptimizedImage(
            content=optimized_data,
            format=target_format,
            width=img.width,
            height=img.height,
            original_size=original_size,
            optimized_size=len(optimized_data),
            content_type=self.CONTENT_TYPES[target_format]
        )
    
    def _get_metadata(self, img, size_bytes: int) -> ImageMetadata:
        """Extract metadata from image."""
        has_transparency = (
            img.mode in ("RGBA", "P", "LA") or
            (img.mode == "P" and "transparency" in img.info)
        )
        
        is_animated = getattr(img, "is_animated", False)
        
        return ImageMetadata(
            width=img.width,
            height=img.height,
            format=img.format or "UNKNOWN",
            size_bytes=size_bytes,
            has_transparency=has_transparency,
            is_animated=is_animated
        )
    
    def _select_optimal_format(self, metadata: ImageMetadata) -> ImageFormat:
        """Select optimal format based on image characteristics."""
        if metadata.is_animated:
            return ImageFormat.GIF
        
        if metadata.has_transparency:
            # Use WebP for transparency (better compression than PNG)
            return ImageFormat.WEBP
        
        # Use WebP for photos (better compression than JPEG)
        return ImageFormat.WEBP
    
    def _resize_image(
        self,
        img: "Image.Image",
        max_width: Optional[int],
        max_height: Optional[int]
    ) -> "Image.Image":
        """Resize image maintaining aspect ratio."""
        if not max_width and not max_height:
            return img
        
        width, height = img.size
        
        # Calculate new dimensions
        if max_width and width > max_width:
            ratio = max_width / width
            width = max_width
            height = int(height * ratio)
        
        if max_height and height > max_height:
            ratio = max_height / height
            height = max_height
            width = int(width * ratio)
        
        if (width, height) != img.size:
            img = img.resize((width, height), Image.Resampling.LANCZOS)
        
        return img
    
    def _get_save_kwargs(
        self,
        format: ImageFormat,
        quality: Optional[int]
    ) -> Dict:
        """Get format-specific save kwargs."""
        kwargs = {}
        
        if format in (ImageFormat.JPEG, ImageFormat.WEBP):
            kwargs["quality"] = quality or self.QUALITY_SETTINGS[format]
            kwargs["optimize"] = True
            if format == ImageFormat.JPEG:
                kwargs["progressive"] = True
        
        elif format == ImageFormat.PNG:
            kwargs["optimize"] = True
            kwargs["compress_level"] = self.QUALITY_SETTINGS[format]
        
        return kwargs
    
    def generate_variants(
        self,
        image_data: bytes,
        sizes: List[ImageSize] = None
    ) -> Dict[str, OptimizedImage]:
        """
        Generate multiple size variants of an image.
        
        Args:
            image_data: Original image
            sizes: List of sizes to generate
            
        Returns:
            Dictionary of size name -> OptimizedImage
        """
        sizes = sizes or [
            ImageSize.THUMBNAIL,
            ImageSize.SMALL,
            ImageSize.MEDIUM,
            ImageSize.LARGE
        ]
        
        variants = {}
        for size in sizes:
            max_width, max_height = size.value
            variant = self.optimize(
                image_data,
                max_width=max_width,
                max_height=max_height
            )
            variants[size.name.lower()] = variant
        
        return variants


class ImageCDN:
    """
    CDN integration for optimized images.
    
    Generates CDN URLs with transformation parameters.
    """
    
    def __init__(self, base_url: str):
        self.base_url = base_url.rstrip("/")
    
    def get_optimized_url(
        self,
        image_path: str,
        width: Optional[int] = None,
        height: Optional[int] = None,
        format: Optional[str] = None,
        quality: Optional[int] = None
    ) -> str:
        """
        Generate CDN URL with optimization parameters.
        
        Args:
            image_path: Path to image
            width: Desired width
            height: Desired height
            format: Output format
            quality: Quality setting
            
        Returns:
            CDN URL
        """
        params = []
        
        if width:
            params.append(f"w={width}")
        if height:
            params.append(f"h={height}")
        if format:
            params.append(f"f={format}")
        if quality:
            params.append(f"q={quality}")
        
        url = f"{self.base_url}/{image_path.lstrip('/')}"
        
        if params:
            url += "?" + "&".join(params)
        
        return url
    
    def get_responsive_srcset(
        self,
        image_path: str,
        widths: List[int] = None
    ) -> str:
        """
        Generate srcset attribute for responsive images.
        
        Args:
            image_path: Path to image
            widths: List of widths to include
            
        Returns:
            srcset string
        """
        widths = widths or [320, 640, 960, 1280, 1920]
        
        srcset_parts = []
        for width in widths:
            url = self.get_optimized_url(image_path, width=width)
            srcset_parts.append(f"{url} {width}w")
        
        return ", ".join(srcset_parts)


class LazyLoadGenerator:
    """
    Generate lazy loading HTML for images.
    
    Supports:
    - Native lazy loading
    - Blur-up placeholder technique
    - LQIP (Low Quality Image Placeholder)
    """
    
    def __init__(self, optimizer: Optional[ImageOptimizer] = None):
        self.optimizer = optimizer or ImageOptimizer()
    
    def generate_lazy_image(
        self,
        src: str,
        alt: str,
        width: int,
        height: int,
        placeholder: Optional[bytes] = None,
        srcset: Optional[str] = None,
        sizes: Optional[str] = None,
        class_name: Optional[str] = None
    ) -> str:
        """
        Generate HTML for lazy-loaded image.
        
        Args:
            src: Image source URL
            alt: Alt text
            width: Image width
            height: Image height
            placeholder: Optional placeholder image data
            srcset: Optional srcset attribute
            sizes: Optional sizes attribute
            class_name: Optional CSS class
            
        Returns:
            HTML string
        """
        classes = f'class="{class_name}"' if class_name else ''
        srcset_attr = f'srcset="{srcset}"' if srcset else ''
        sizes_attr = f'sizes="{sizes}"' if sizes else ''
        
        # Generate blur-up placeholder if provided
        placeholder_attr = ""
        if placeholder:
            import base64
            placeholder_b64 = base64.b64encode(placeholder).decode()
            placeholder_attr = f'style="background-image: url(data:image/webp;base64,{placeholder_b64}); background-size: cover;"'
        
        html = f'''
        <img
            {classes}
            src="{src}"
            alt="{alt}"
            width="{width}"
            height="{height}"
            loading="lazy"
            decoding="async"
            {srcset_attr}
            {sizes_attr}
            {placeholder_attr}
        />
        '''
        
        return html.strip()
    
    def generate_picture_element(
        self,
        image_path: str,
        alt: str,
        widths: List[int] = None,
        cdn: Optional[ImageCDN] = None
    ) -> str:
        """
        Generate picture element with WebP/AVIF fallbacks.
        
        Args:
            image_path: Path to image
            alt: Alt text
            widths: Responsive widths
            cdn: Optional CDN instance
            
        Returns:
            HTML picture element
        """
        cdn = cdn or ImageCDN("")
        widths = widths or [320, 640, 960, 1280]
        
        # Generate srcset for each format
        avif_srcset = cdn.get_responsive_srcset(image_path, widths)
        webp_srcset = cdn.get_responsive_srcset(image_path, widths)
        
        # Get largest size for fallback
        largest_width = max(widths)
        fallback_url = cdn.get_optimized_url(image_path, width=largest_width)
        
        html = f'''
        <picture>
            <source
                srcset="{avif_srcset}"
                sizes="100vw"
                type="image/avif"
            />
            <source
                srcset="{webp_srcset}"
                sizes="100vw"
                type="image/webp"
            />
            <img
                src="{fallback_url}"
                alt="{alt}"
                loading="lazy"
                decoding="async"
                width="{largest_width}"
            />
        </picture>
        '''
        
        return html.strip()


# Global optimizer instance
_image_optimizer: Optional[ImageOptimizer] = None


def get_image_optimizer() -> ImageOptimizer:
    """Get or create global image optimizer."""
    global _image_optimizer
    if _image_optimizer is None:
        _image_optimizer = ImageOptimizer()
    return _image_optimizer
