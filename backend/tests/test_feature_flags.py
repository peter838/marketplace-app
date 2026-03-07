"""
Tests for Feature Flags System
"""
import pytest

from app.core.feature_flags import (
    FeatureFlag,
    FeatureFlagType,
    FeatureFlagManager,
    feature_flag_manager,
    feature_required,
    FeatureNotEnabledError,
)


class TestFeatureFlag:
    """Test FeatureFlag dataclass."""
    
    def test_feature_flag_creation(self):
        """Test creating a feature flag."""
        flag = FeatureFlag(
            name="test-flag",
            flag_type=FeatureFlagType.BOOLEAN,
            enabled=True,
            description="Test flag",
        )
        
        assert flag.name == "test-flag"
        assert flag.flag_type == FeatureFlagType.BOOLEAN
        assert flag.enabled is True
        assert flag.description == "Test flag"
    
    def test_feature_flag_to_dict(self):
        """Test converting flag to dictionary."""
        flag = FeatureFlag(
            name="test-flag",
            flag_type=FeatureFlagType.PERCENTAGE,
            enabled=True,
            rollout_percentage=50,
        )
        
        data = flag.to_dict()
        
        assert data["name"] == "test-flag"
        assert data["flag_type"] == "percentage"
        assert data["rollout_percentage"] == 50
    
    def test_feature_flag_from_dict(self):
        """Test creating flag from dictionary."""
        data = {
            "name": "test-flag",
            "flag_type": "boolean",
            "enabled": True,
            "description": "Test",
            "rollout_percentage": 0,
            "allowed_user_ids": [],
            "allowed_roles": [],
            "variants": {},
            "start_time": None,
            "end_time": None,
            "created_at": 1234567890,
            "updated_at": 1234567890,
            "created_by": "system",
        }
        
        flag = FeatureFlag.from_dict(data)
        
        assert flag.name == "test-flag"
        assert flag.flag_type == FeatureFlagType.BOOLEAN


class TestFeatureFlagManager:
    """Test FeatureFlagManager."""
    
    @pytest.fixture
    def manager(self):
        """Create fresh manager for each test."""
        return FeatureFlagManager()
    
    @pytest.mark.asyncio
    async def test_create_flag(self, manager):
        """Test creating a flag."""
        flag = await manager.create_flag(
            name="new-feature",
            flag_type=FeatureFlagType.BOOLEAN,
            enabled=True,
        )
        
        assert flag.name == "new-feature"
        assert flag.enabled is True
    
    @pytest.mark.asyncio
    async def test_is_enabled_boolean(self, manager):
        """Test boolean flag check."""
        await manager.create_flag(
            name="bool-flag",
            flag_type=FeatureFlagType.BOOLEAN,
            enabled=True,
        )
        
        is_enabled = await manager.is_enabled("bool-flag")
        assert is_enabled is True
    
    @pytest.mark.asyncio
    async def test_is_enabled_disabled(self, manager):
        """Test disabled flag returns False."""
        await manager.create_flag(
            name="disabled-flag",
            flag_type=FeatureFlagType.BOOLEAN,
            enabled=False,
        )
        
        is_enabled = await manager.is_enabled("disabled-flag")
        assert is_enabled is False
    
    @pytest.mark.asyncio
    async def test_is_enabled_nonexistent(self, manager):
        """Test nonexistent flag returns False."""
        is_enabled = await manager.is_enabled("does-not-exist")
        assert is_enabled is False
    
    @pytest.mark.asyncio
    async def test_is_enabled_percentage(self, manager):
        """Test percentage-based rollout."""
        await manager.create_flag(
            name="percent-flag",
            flag_type=FeatureFlagType.PERCENTAGE,
            enabled=True,
            rollout_percentage=100,  # 100% rollout
        )
        
        is_enabled = await manager.is_enabled("percent-flag", user_id="user-1")
        assert is_enabled is True
    
    @pytest.mark.asyncio
    async def test_is_enabled_user_segment(self, manager):
        """Test user segment flag."""
        await manager.create_flag(
            name="segment-flag",
            flag_type=FeatureFlagType.USER_SEGMENT,
            enabled=True,
            allowed_user_ids={"user-1", "user-2"},
        )
        
        is_enabled = await manager.is_enabled("segment-flag", user_id="user-1")
        assert is_enabled is True
        
        is_enabled = await manager.is_enabled("segment-flag", user_id="user-3")
        assert is_enabled is False
    
    @pytest.mark.asyncio
    async def test_is_enabled_role_based(self, manager):
        """Test role-based flag."""
        await manager.create_flag(
            name="role-flag",
            flag_type=FeatureFlagType.USER_SEGMENT,
            enabled=True,
            allowed_roles={"admin", "beta"},
        )
        
        is_enabled = await manager.is_enabled("role-flag", user_roles=["admin"])
        assert is_enabled is True
        
        is_enabled = await manager.is_enabled("role-flag", user_roles=["user"])
        assert is_enabled is False
    
    @pytest.mark.asyncio
    async def test_get_variant_ab_test(self, manager):
        """Test A/B test variant assignment."""
        await manager.create_flag(
            name="ab-test",
            flag_type=FeatureFlagType.A_B_TEST,
            enabled=True,
            variants={"control": {"color": "blue"}, "variant-a": {"color": "red"}},
        )
        
        variant = await manager.get_variant("ab-test", "user-1")
        assert variant in ["control", "variant-a"]
        
        # Same user should get same variant
        variant2 = await manager.get_variant("ab-test", "user-1")
        assert variant == variant2
    
    @pytest.mark.asyncio
    async def test_update_flag(self, manager):
        """Test updating a flag."""
        await manager.create_flag(
            name="update-flag",
            flag_type=FeatureFlagType.BOOLEAN,
            enabled=False,
        )
        
        updated = await manager.update_flag("update-flag", enabled=True)
        
        assert updated is not None
        assert updated.enabled is True
    
    @pytest.mark.asyncio
    async def test_delete_flag(self, manager):
        """Test deleting a flag."""
        await manager.create_flag(
            name="delete-flag",
            flag_type=FeatureFlagType.BOOLEAN,
            enabled=True,
        )
        
        success = await manager.delete_flag("delete-flag")
        assert success is True


class TestFeatureDecorator:
    """Test feature_required decorator."""
    
    @pytest.mark.asyncio
    async def test_feature_required_enabled(self):
        """Test decorator with enabled feature."""
        await feature_flag_manager.create_flag(
            name="enabled-feature",
            flag_type=FeatureFlagType.BOOLEAN,
            enabled=True,
        )
        
        @feature_required("enabled-feature")
        async def my_feature():
            return "success"
        
        result = await my_feature()
        assert result == "success"
    
    @pytest.mark.asyncio
    async def test_feature_required_disabled(self):
        """Test decorator with disabled feature raises error."""
        await feature_flag_manager.create_flag(
            name="disabled-feature",
            flag_type=FeatureFlagType.BOOLEAN,
            enabled=False,
        )
        
        @feature_required("disabled-feature")
        async def my_feature():
            return "success"
        
        with pytest.raises(FeatureNotEnabledError):
            await my_feature()
    
    @pytest.mark.asyncio
    async def test_feature_required_with_fallback(self):
        """Test decorator with fallback function."""
        await feature_flag_manager.create_flag(
            name="fallback-feature",
            flag_type=FeatureFlagType.BOOLEAN,
            enabled=False,
        )
        
        async def fallback():
            return "fallback-result"
        
        @feature_required("fallback-feature", fallback=fallback)
        async def my_feature():
            return "success"
        
        result = await my_feature()
        assert result == "fallback-result"
