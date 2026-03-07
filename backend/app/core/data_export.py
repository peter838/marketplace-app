"""
Data Export Service

Supports exporting data in multiple formats with streaming and progress tracking.
"""
import csv
import io
import json
from enum import Enum
from typing import Optional, Dict, Any, List, AsyncGenerator, Callable
from dataclasses import dataclass, asdict
from datetime import datetime
import asyncio


class ExportFormat(Enum):
    """Supported export formats."""
    JSON = "json"
    CSV = "csv"
    NDJSON = "ndjson"  # Newline-delimited JSON
    XML = "xml"


@dataclass
class ExportConfig:
    """Configuration for data export."""
    format: ExportFormat
    include_metadata: bool = True
    date_format: str = "iso"
    timezone: str = "UTC"
    compression: Optional[str] = None  # gzip, deflate
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "format": self.format.value,
            "include_metadata": self.include_metadata,
            "date_format": self.date_format,
            "timezone": self.timezone,
            "compression": self.compression,
        }


@dataclass
class ExportResult:
    """Result of a data export operation."""
    success: bool
    data: Optional[bytes] = None
    record_count: int = 0
    error: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "success": self.success,
            "record_count": self.record_count,
            "error": self.error,
            "metadata": self.metadata,
        }


class DataExporter:
    """Service for exporting data in various formats."""
    
    def __init__(self):
        self._exporters: Dict[ExportFormat, Callable] = {
            ExportFormat.JSON: self._export_json,
            ExportFormat.CSV: self._export_csv,
            ExportFormat.NDJSON: self._export_ndjson,
        }
    
    async def export(
        self,
        data: List[Dict[str, Any]],
        config: ExportConfig,
        progress_callback: Optional[Callable[[float], None]] = None
    ) -> ExportResult:
        """
        Export data in the specified format.
        
        Args:
            data: List of dictionaries to export
            config: Export configuration
            progress_callback: Optional callback for progress updates (0.0 - 1.0)
        
        Returns:
            ExportResult with the exported data
        """
        if config.format not in self._exporters:
            return ExportResult(
                success=False,
                error=f"Unsupported format: {config.format}"
            )
        
        try:
            exporter = self._exporters[config.format]
            result = await exporter(data, config, progress_callback)
            return result
        except Exception as e:
            return ExportResult(
                success=False,
                error=str(e)
            )
    
    async def export_streaming(
        self,
        data_generator: AsyncGenerator[Dict[str, Any], None],
        config: ExportConfig
    ) -> AsyncGenerator[bytes, None]:
        """
        Export data as a stream (memory-efficient for large datasets).
        
        Args:
            data_generator: Async generator yielding data records
            config: Export configuration
        
        Yields:
            Chunks of exported data
        """
        if config.format == ExportFormat.NDJSON:
            async for record in data_generator:
                yield json.dumps(record).encode('utf-8') + b'\n'
        elif config.format == ExportFormat.JSON:
            yield b'['
            first = True
            async for record in data_generator:
                if not first:
                    yield b','
                first = False
                yield json.dumps(record).encode('utf-8')
            yield b']'
        else:
            raise ValueError(f"Streaming not supported for format: {config.format}")
    
    async def _export_json(
        self,
        data: List[Dict[str, Any]],
        config: ExportConfig,
        progress_callback: Optional[Callable[[float], None]] = None
    ) -> ExportResult:
        """Export as JSON."""
        total = len(data)
        processed = 0
        
        # Process data in batches for progress updates
        processed_data = []
        for record in data:
            processed_data.append(self._format_record(record, config))
            processed += 1
            
            if progress_callback and processed % 100 == 0:
                await asyncio.sleep(0)  # Yield control
                progress_callback(processed / total)
        
        output = {
            "data": processed_data,
            "metadata": {
                "exported_at": datetime.utcnow().isoformat(),
                "record_count": len(processed_data),
                "format": "json",
            } if config.include_metadata else None
        }
        
        if not config.include_metadata:
            del output["metadata"]
        
        return ExportResult(
            success=True,
            data=json.dumps(output, indent=2).encode('utf-8'),
            record_count=len(processed_data),
            metadata=output.get("metadata")
        )
    
    async def _export_ndjson(
        self,
        data: List[Dict[str, Any]],
        config: ExportConfig,
        progress_callback: Optional[Callable[[float], None]] = None
    ) -> ExportResult:
        """Export as newline-delimited JSON."""
        output = io.BytesIO()
        total = len(data)
        
        for i, record in enumerate(data):
            formatted = self._format_record(record, config)
            output.write(json.dumps(formatted).encode('utf-8'))
            output.write(b'\n')
            
            if progress_callback and i % 100 == 0:
                await asyncio.sleep(0)
                progress_callback((i + 1) / total)
        
        return ExportResult(
            success=True,
            data=output.getvalue(),
            record_count=len(data)
        )
    
    async def _export_csv(
        self,
        data: List[Dict[str, Any]],
        config: ExportConfig,
        progress_callback: Optional[Callable[[float], None]] = None
    ) -> ExportResult:
        """Export as CSV."""
        if not data:
            return ExportResult(
                success=True,
                data=b"",
                record_count=0
            )
        
        output = io.StringIO()
        fieldnames = list(data[0].keys())
        writer = csv.DictWriter(output, fieldnames=fieldnames)
        
        writer.writeheader()
        total = len(data)
        
        for i, record in enumerate(data):
            formatted = self._format_record(record, config)
            writer.writerow(formatted)
            
            if progress_callback and i % 100 == 0:
                await asyncio.sleep(0)
                progress_callback((i + 1) / total)
        
        return ExportResult(
            success=True,
            data=output.getvalue().encode('utf-8'),
            record_count=len(data)
        )
    
    def _format_record(
        self,
        record: Dict[str, Any],
        config: ExportConfig
    ) -> Dict[str, Any]:
        """Format a record for export."""
        formatted = {}
        
        for key, value in record.items():
            if isinstance(value, datetime):
                if config.date_format == "iso":
                    formatted[key] = value.isoformat()
                else:
                    formatted[key] = value.strftime(config.date_format)
            elif isinstance(value, (dict, list)):
                formatted[key] = json.dumps(value)
            else:
                formatted[key] = value
        
        return formatted
    
    def get_supported_formats(self) -> List[str]:
        """Get list of supported export formats."""
        return [fmt.value for fmt in self._exporters.keys()]


class AppDataExporter:
    """Specialized exporter for App Marketplace data."""
    
    def __init__(self, exporter: DataExporter):
        self.exporter = exporter
    
    async def export_apps(
        self,
        apps: List[Dict[str, Any]],
        config: ExportConfig
    ) -> ExportResult:
        """Export app data."""
        return await self.exporter.export(apps, config)
    
    async def export_analytics(
        self,
        analytics_data: List[Dict[str, Any]],
        config: ExportConfig
    ) -> ExportResult:
        """Export analytics data."""
        return await self.exporter.export(analytics_data, config)
    
    async def export_audit_logs(
        self,
        logs: List[Dict[str, Any]],
        config: ExportConfig
    ) -> ExportResult:
        """Export audit logs."""
        return await self.exporter.export(logs, config)


# Global instances
data_exporter = DataExporter()
app_data_exporter = AppDataExporter(data_exporter)
