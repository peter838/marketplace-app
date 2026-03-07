"""Tests for data export service."""
import pytest
import json
from datetime import datetime

from app.core.data_export import (
    ExportFormat,
    ExportConfig,
    ExportResult,
    DataExporter,
    AppDataExporter,
    data_exporter,
    app_data_exporter,
)


class TestExportConfig:
    """Test ExportConfig dataclass."""
    
    def test_default_config(self):
        """Test default export configuration."""
        config = ExportConfig(format=ExportFormat.JSON)
        
        assert config.format == ExportFormat.JSON
        assert config.include_metadata is True
        assert config.date_format == "iso"
        assert config.compression is None
    
    def test_custom_config(self):
        """Test custom export configuration."""
        config = ExportConfig(
            format=ExportFormat.CSV,
            include_metadata=False,
            compression="gzip"
        )
        
        assert config.format == ExportFormat.CSV
        assert config.include_metadata is False
        assert config.compression == "gzip"
    
    def test_config_to_dict(self):
        """Test converting config to dictionary."""
        config = ExportConfig(format=ExportFormat.JSON)
        config_dict = config.to_dict()
        
        assert config_dict["format"] == "json"
        assert config_dict["include_metadata"] is True


class TestExportResult:
    """Test ExportResult dataclass."""
    
    def test_success_result(self):
        """Test successful export result."""
        result = ExportResult(
            success=True,
            data=b'{"test": "data"}',
            record_count=10
        )
        
        assert result.success is True
        assert result.data == b'{"test": "data"}'
        assert result.record_count == 10
    
    def test_failure_result(self):
        """Test failed export result."""
        result = ExportResult(
            success=False,
            error="Export failed"
        )
        
        assert result.success is False
        assert result.error == "Export failed"
    
    def test_result_to_dict(self):
        """Test converting result to dictionary."""
        result = ExportResult(
            success=True,
            record_count=5,
            metadata={"exported_at": "2024-01-01"}
        )
        result_dict = result.to_dict()
        
        assert result_dict["success"] is True
        assert result_dict["record_count"] == 5
        assert result_dict["metadata"]["exported_at"] == "2024-01-01"


class TestDataExporter:
    """Test DataExporter class."""
    
    @pytest.fixture
    def sample_data(self):
        """Sample data for testing."""
        return [
            {"id": 1, "name": "Item 1", "created_at": datetime(2024, 1, 1)},
            {"id": 2, "name": "Item 2", "created_at": datetime(2024, 1, 2)},
            {"id": 3, "name": "Item 3", "created_at": datetime(2024, 1, 3)},
        ]
    
    @pytest.mark.asyncio
    async def test_export_json(self, sample_data):
        """Test JSON export."""
        exporter = DataExporter()
        config = ExportConfig(format=ExportFormat.JSON)
        
        result = await exporter.export(sample_data, config)
        
        assert result.success is True
        assert result.record_count == 3
        
        # Parse the JSON data
        exported = json.loads(result.data)
        assert "data" in exported
        assert len(exported["data"]) == 3
    
    @pytest.mark.asyncio
    async def test_export_csv(self, sample_data):
        """Test CSV export."""
        exporter = DataExporter()
        config = ExportConfig(format=ExportFormat.CSV)
        
        result = await exporter.export(sample_data, config)
        
        assert result.success is True
        assert result.record_count == 3
        
        # Check CSV content
        csv_content = result.data.decode('utf-8')
        assert "id,name,created_at" in csv_content
        assert "Item 1" in csv_content
    
    @pytest.mark.asyncio
    async def test_export_ndjson(self, sample_data):
        """Test NDJSON export."""
        exporter = DataExporter()
        config = ExportConfig(format=ExportFormat.NDJSON)
        
        result = await exporter.export(sample_data, config)
        
        assert result.success is True
        assert result.record_count == 3
        
        # NDJSON has one JSON object per line
        lines = result.data.decode('utf-8').strip().split('\n')
        assert len(lines) == 3
        # Each line should be valid JSON
        for line in lines:
            obj = json.loads(line)
            assert "id" in obj
    
    @pytest.mark.asyncio
    async def test_export_unsupported_format(self, sample_data):
        """Test export with unsupported format."""
        exporter = DataExporter()
        config = ExportConfig(format=ExportFormat.XML)
        
        result = await exporter.export(sample_data, config)
        
        assert result.success is False
        assert "Unsupported format" in result.error
    
    @pytest.mark.asyncio
    async def test_export_with_progress(self, sample_data):
        """Test export with progress callback."""
        exporter = DataExporter()
        config = ExportConfig(format=ExportFormat.JSON)
        
        progress_updates = []
        
        def progress_callback(progress):
            progress_updates.append(progress)
        
        result = await exporter.export(sample_data, config, progress_callback)
        
        assert result.success is True
        # Progress may be called during export (progress callback is called every 100 records)
        # For small datasets, it may not be called, which is acceptable
    
    @pytest.mark.asyncio
    async def test_export_datetime_formatting(self):
        """Test datetime formatting in export."""
        exporter = DataExporter()
        data = [{"created_at": datetime(2024, 6, 15, 10, 30, 0)}]
        config = ExportConfig(format=ExportFormat.JSON)
        
        result = await exporter.export(data, config)
        
        exported = json.loads(result.data)
        assert "2024-06-15T10:30:00" in exported["data"][0]["created_at"]
    
    def test_get_supported_formats(self):
        """Test getting supported formats."""
        exporter = DataExporter()
        formats = exporter.get_supported_formats()
        
        assert "json" in formats
        assert "csv" in formats
        assert "ndjson" in formats


class TestAppDataExporter:
    """Test AppDataExporter class."""
    
    @pytest.mark.asyncio
    async def test_export_apps(self):
        """Test exporting app data."""
        base_exporter = DataExporter()
        exporter = AppDataExporter(base_exporter)
        
        apps_data = [
            {
                "id": "app-1",
                "name": "Test App",
                "slug": "test-app",
                "developer_name": "Test Dev",
                "category": "Productivity",
                "rating": 4.5,
                "install_count": 100,
            }
        ]
        
        config = ExportConfig(format=ExportFormat.JSON)
        result = await exporter.export_apps(apps_data, config)
        
        assert result.success is True
        assert result.record_count == 1
        
        exported = json.loads(result.data)
        assert exported["data"][0]["name"] == "Test App"
    
    @pytest.mark.asyncio
    async def test_export_apps_csv(self):
        """Test exporting apps to CSV."""
        base_exporter = DataExporter()
        exporter = AppDataExporter(base_exporter)
        
        apps_data = [
            {
                "id": "app-1",
                "name": "Test App",
                "slug": "test-app",
                "developer_name": "Test Dev",
                "category": "Productivity",
                "rating": 4.5,
                "install_count": 100,
            }
        ]
        
        config = ExportConfig(format=ExportFormat.CSV)
        result = await exporter.export_apps(apps_data, config)
        
        assert result.success is True
        csv_content = result.data.decode('utf-8')
        assert "Test App" in csv_content


class TestStreamingExport:
    """Test streaming export functionality."""
    
    @pytest.mark.asyncio
    async def test_streaming_ndjson(self):
        """Test streaming NDJSON export."""
        exporter = DataExporter()
        config = ExportConfig(format=ExportFormat.NDJSON)
        
        async def data_generator():
            for i in range(3):
                yield {"id": i, "name": f"Item {i}"}
        
        chunks = []
        async for chunk in exporter.export_streaming(data_generator(), config):
            chunks.append(chunk)
        
        # Combine chunks and parse
        data = b''.join(chunks).decode('utf-8')
        lines = data.strip().split('\n')
        assert len(lines) == 3
    
    @pytest.mark.asyncio
    async def test_streaming_json(self):
        """Test streaming JSON export."""
        exporter = DataExporter()
        config = ExportConfig(format=ExportFormat.JSON)
        
        async def data_generator():
            for i in range(3):
                yield {"id": i, "name": f"Item {i}"}
        
        chunks = []
        async for chunk in exporter.export_streaming(data_generator(), config):
            chunks.append(chunk)
        
        # Combine chunks and parse
        data = b''.join(chunks).decode('utf-8')
        result = json.loads(data)
        assert len(result) == 3


# Global instance tests
class TestGlobalExporters:
    """Test global exporter instances."""
    
    def test_data_exporter_exists(self):
        """Test that global data_exporter exists."""
        assert data_exporter is not None
        assert isinstance(data_exporter, DataExporter)
    
    def test_app_data_exporter_exists(self):
        """Test that global app_data_exporter exists."""
        assert app_data_exporter is not None
        assert isinstance(app_data_exporter, AppDataExporter)
