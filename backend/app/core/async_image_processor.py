"""
Async Image Processing with Worker Queue

Provides asynchronous image processing using background workers.
Supports resizing, format conversion, and optimization.
"""
import asyncio
import io
from typing import Optional, BinaryIO, Callable, Dict, Any, List
from dataclasses import dataclass
from enum import Enum
from PIL import Image

from app.core.logging import get_logger
from app.core.background_jobs import job_queue

logger = get_logger(__name__)


class ImageFormat(Enum):
    """Supported image formats."""
    JPEG = "jpeg"
    PNG = "png"
    WEBP = "webp"
    GIF = "gif"


class ImageOperation(Enum):
    """Supported image operations."""
    RESIZE = "resize"
    CROP = "crop"
    CONVERT = "convert"
    OPTIMIZE = "optimize"
    THUMBNAIL = "thumbnail"


@dataclass
class ImageProcessingTask:
    """Image processing task definition."""
    operation: ImageOperation
    image_data: bytes
    params: Dict[str, Any]
    output_format: Optional[ImageFormat] = None
    quality: int = 85


@dataclass
class ProcessedImage:
    """Result of image processing."""
    data: bytes
    format: str
    width: int
    height: int
    size_bytes: int


class ImageProcessor:
    """
    Synchronous image processor.
    
    Performs actual image manipulation using PIL.
    """
    
    def process(self, task: ImageProcessingTask) -> ProcessedImage:
        """Process an image task."""
        # Load image
        img = Image.open(io.BytesIO(task.image_data))
        original_format = img.format
        
        # Perform operation
        if task.operation == ImageOperation.RESIZE:
            img = self._resize(img, task.params)
        elif task.operation == ImageOperation.CROP:
            img = self._crop(img, task.params)
        elif task.operation == ImageOperation.THUMBNAIL:
            img = self._thumbnail(img, task.params)
        elif task.operation == ImageOperation.CONVERT:
            img = self._convert(img, task.params)
        
        # Optimize if requested
        if task.operation == ImageOperation.OPTIMIZE or task.params.get("optimize"):
            img = self._optimize(img)
        
        # Save to output format
        output_format = task.output_format
        if output_format is None:
            output_format = ImageFormat(original_format.lower()) if original_format else ImageFormat.JPEG
        
        # Save to bytes
        output = io.BytesIO()
        save_kwargs = {"quality": task.quality, "optimize": True}
        
        if output_format == ImageFormat.PNG:
            save_kwargs = {"optimize": True}
        elif output_format == ImageFormat.WEBP:
            save_kwargs = {"quality": task.quality, "method": 6}
        
        # Convert RGBA to RGB for JPEG
        if output_format == ImageFormat.JPEG and img.mode in ("RGBA", "P"):
            img = img.convert("RGB")
        
        img.save(output, format=output_format.value.upper(), **save_kwargs)
        output.seek(0)
        
        return ProcessedImage(
            data=output.read(),
            format=output_format.value,
            width=img.width,
            height=img.height,
            size_bytes=output.tell(),
        )
    
    def _resize(self, img: Image.Image, params: Dict[str, Any]) -> Image.Image:
        """Resize image."""
        width = params.get("width")
        height = params.get("height")
        
        if width and height:
            return img.resize((width, height), Image.Resampling.LANCZOS)
        elif width:
            ratio = width / img.width
            height = int(img.height * ratio)
            return img.resize((width, height), Image.Resampling.LANCZOS)
        elif height:
            ratio = height / img.height
            width = int(img.width * ratio)
            return img.resize((width, height), Image.Resampling.LANCZOS)
        
        return img
    
    def _crop(self, img: Image.Image, params: Dict[str, Any]) -> Image.Image:
        """Crop image."""
        left = params.get("left", 0)
        top = params.get("top", 0)
        right = params.get("right", img.width)
        bottom = params.get("bottom", img.height)
        return img.crop((left, top, right, bottom))
    
    def _thumbnail(self, img: Image.Image, params: Dict[str, Any]) -> Image.Image:
        """Create thumbnail."""
        size = params.get("size", (128, 128))
        img.thumbnail(size, Image.Resampling.LANCZOS)
        return img
    
    def _convert(self, img: Image.Image, params: Dict[str, Any]) -> Image.Image:
        """Convert image mode."""
        mode = params.get("mode", "RGB")
        return img.convert(mode)
    
    def _optimize(self, img: Image.Image) -> Image.Image:
        """Optimize image."""
        # Remove metadata
        img.info = {}
        return img


class AsyncImageProcessor:
    """
    Asynchronous image processor using background workers.
    
    Queues image processing tasks and executes them asynchronously.
    """
    
    def __init__(self, max_workers: int = 4):
        self.max_workers = max_workers
        self._processor = ImageProcessor()
        self._semaphore = asyncio.Semaphore(max_workers)
        self._pending_tasks: Dict[str, asyncio.Future] = {}
    
    async def process(
        self,
        image_data: bytes,
        operation: ImageOperation,
        params: Dict[str, Any],
        output_format: Optional[ImageFormat] = None,
        quality: int = 85,
    ) -> ProcessedImage:
        """
        Process an image asynchronously.
        
        Args:
            image_data: Raw image bytes
            operation: Operation to perform
            params: Operation parameters
            output_format: Desired output format
            quality: Output quality (1-100)
        
        Returns:
            ProcessedImage with result
        """
        task = ImageProcessingTask(
            operation=operation,
            image_data=image_data,
            params=params,
            output_format=output_format,
            quality=quality,
        )
        
        # Process with semaphore to limit concurrent operations
        async with self._semaphore:
            # Run in thread pool since PIL is synchronous
            loop = asyncio.get_event_loop()
            return await loop.run_in_executor(
                None,
                self._processor.process,
                task
            )
    
    async def resize(
        self,
        image_data: bytes,
        width: Optional[int] = None,
        height: Optional[int] = None,
        output_format: Optional[ImageFormat] = None,
        quality: int = 85,
    ) -> ProcessedImage:
        """Resize image."""
        return await self.process(
            image_data,
            ImageOperation.RESIZE,
            {"width": width, "height": height},
            output_format,
            quality,
        )
    
    async def thumbnail(
        self,
        image_data: bytes,
        size: tuple = (128, 128),
        output_format: Optional[ImageFormat] = None,
        quality: int = 85,
    ) -> ProcessedImage:
        """Create thumbnail."""
        return await self.process(
            image_data,
            ImageOperation.THUMBNAIL,
            {"size": size},
            output_format,
            quality,
        )
    
    async def convert(
        self,
        image_data: bytes,
        output_format: ImageFormat,
        quality: int = 85,
    ) -> ProcessedImage:
        """Convert image format."""
        return await self.process(
            image_data,
            ImageOperation.CONVERT,
            {},
            output_format,
            quality,
        )
    
    async def optimize(
        self,
        image_data: bytes,
        quality: int = 85,
    ) -> ProcessedImage:
        """Optimize image."""
        return await self.process(
            image_data,
            ImageOperation.OPTIMIZE,
            {"optimize": True},
            quality=quality,
        )
    
    def get_stats(self) -> Dict[str, Any]:
        """Get processor statistics."""
        return {
            "max_workers": self.max_workers,
            "active_workers": self.max_workers - self._semaphore._value,
            "pending_tasks": len(self._pending_tasks),
        }


# Global async processor instance
_async_processor: Optional[AsyncImageProcessor] = None


def get_async_image_processor() -> AsyncImageProcessor:
    """Get global async image processor."""
    global _async_processor
    if _async_processor is None:
        _async_processor = AsyncImageProcessor()
    return _async_processor


# Background job processor for queued processing
async def process_image_job(
    image_data: bytes,
    operation: str,
    params: Dict[str, Any],
    output_format: Optional[str] = None,
    quality: int = 85,
) -> Dict[str, Any]:
    """
    Background job for image processing.
    
    Can be queued using the background jobs system.
    """
    processor = get_async_image_processor()
    
    op = ImageOperation(operation)
    fmt = ImageFormat(output_format) if output_format else None
    
    result = await processor.process(
        image_data,
        op,
        params,
        fmt,
        quality,
    )
    
    return {
        "format": result.format,
        "width": result.width,
        "height": result.height,
        "size_bytes": result.size_bytes,
    }
