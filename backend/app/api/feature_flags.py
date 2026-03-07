"""
Feature Flags API Endpoints

Admin endpoints for managing feature flags and public endpoint
for clients to check enabled features.
"""
from typing import Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from app.core.auth import get_current_user, require_admin
from app.core.feature_flags import (
    FeatureFlag,
    FeatureFlagType,
    feature_flag_manager,
    FeatureNotEnabledError,
)
from app.core.logging import get_logger

logger = get_logger(__name__)
router = APIRouter(prefix="/feature-flags", tags=["feature-flags"])


# ============================================================================
# Schemas
# ============================================================================

class FeatureFlagCreate(BaseModel):
    """Schema for creating a feature flag."""
    name: str = Field(..., min_length=1, max_length=100)
    flag_type: FeatureFlagType
    enabled: bool = False
    description: str = ""
    rollout_percentage: int = Field(default=0, ge=0, le=100)
    allowed_user_ids: List[str] = Field(default_factory=list)
    allowed_roles: List[str] = Field(default_factory=list)
    variants: Dict[str, dict] = Field(default_factory=dict)
    start_time: Optional[float] = None
    end_time: Optional[float] = None


class FeatureFlagUpdate(BaseModel):
    """Schema for updating a feature flag."""
    enabled: Optional[bool] = None
    description: Optional[str] = None
    rollout_percentage: Optional[int] = Field(default=None, ge=0, le=100)
    allowed_user_ids: Optional[List[str]] = None
    allowed_roles: Optional[List[str]] = None
    variants: Optional[Dict[str, dict]] = None
    start_time: Optional[float] = None
    end_time: Optional[float] = None


class FeatureFlagResponse(BaseModel):
    """Schema for feature flag response."""
    name: str
    flag_type: str
    enabled: bool
    description: str
    rollout_percentage: int
    created_at: float
    updated_at: float


class FeatureCheckRequest(BaseModel):
    """Schema for checking feature status."""
    user_id: Optional[str] = None
    user_roles: List[str] = Field(default_factory=list)


class FeatureCheckResponse(BaseModel):
    """Schema for feature check response."""
    enabled: bool
    variant: Optional[str] = None


class UserFeaturesResponse(BaseModel):
    """Schema for user features response."""
    features: Dict[str, any]
    user_id: Optional[str] = None


# ============================================================================
# Admin Endpoints
# ============================================================================

@router.post(
    "",
    response_model=FeatureFlagResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_admin)]
)
async def create_feature_flag(flag_data: FeatureFlagCreate) -> FeatureFlagResponse:
    """Create a new feature flag (admin only)."""
    try:
        flag = await feature_flag_manager.create_flag(
            name=flag_data.name,
            flag_type=flag_data.flag_type,
            enabled=flag_data.enabled,
            description=flag_data.description,
            rollout_percentage=flag_data.rollout_percentage,
            allowed_user_ids=set(flag_data.allowed_user_ids),
            allowed_roles=set(flag_data.allowed_roles),
            variants=flag_data.variants,
            start_time=flag_data.start_time,
            end_time=flag_data.end_time,
        )
        
        return FeatureFlagResponse(
            name=flag.name,
            flag_type=flag.flag_type.value,
            enabled=flag.enabled,
            description=flag.description,
            rollout_percentage=flag.rollout_percentage,
            created_at=flag.created_at,
            updated_at=flag.updated_at,
        )
    except Exception as e:
        logger.error("Failed to create feature flag", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to create feature flag"
        )


@router.get(
    "",
    response_model=List[FeatureFlagResponse],
    dependencies=[Depends(require_admin)]
)
async def list_feature_flags() -> List[FeatureFlagResponse]:
    """List all feature flags (admin only)."""
    flags = await feature_flag_manager.list_flags()
    
    return [
        FeatureFlagResponse(
            name=flag.name,
            flag_type=flag.flag_type.value,
            enabled=flag.enabled,
            description=flag.description,
            rollout_percentage=flag.rollout_percentage,
            created_at=flag.created_at,
            updated_at=flag.updated_at,
        )
        for flag in flags
    ]


@router.get(
    "/{flag_name}",
    response_model=FeatureFlagResponse,
    dependencies=[Depends(require_admin)]
)
async def get_feature_flag(flag_name: str) -> FeatureFlagResponse:
    """Get a specific feature flag (admin only)."""
    flag = await feature_flag_manager.get_flag(flag_name)
    
    if not flag:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Feature flag '{flag_name}' not found"
        )
    
    return FeatureFlagResponse(
        name=flag.name,
        flag_type=flag.flag_type.value,
        enabled=flag.enabled,
        description=flag.description,
        rollout_percentage=flag.rollout_percentage,
        created_at=flag.created_at,
        updated_at=flag.updated_at,
    )


@router.patch(
    "/{flag_name}",
    response_model=FeatureFlagResponse,
    dependencies=[Depends(require_admin)]
)
async def update_feature_flag(
    flag_name: str,
    updates: FeatureFlagUpdate
) -> FeatureFlagResponse:
    """Update a feature flag (admin only)."""
    update_dict = updates.model_dump(exclude_unset=True)
    
    # Convert lists to sets for allowed fields
    if "allowed_user_ids" in update_dict:
        update_dict["allowed_user_ids"] = set(update_dict["allowed_user_ids"])
    if "allowed_roles" in update_dict:
        update_dict["allowed_roles"] = set(update_dict["allowed_roles"])
    
    flag = await feature_flag_manager.update_flag(flag_name, **update_dict)
    
    if not flag:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Feature flag '{flag_name}' not found"
        )
    
    return FeatureFlagResponse(
        name=flag.name,
        flag_type=flag.flag_type.value,
        enabled=flag.enabled,
        description=flag.description,
        rollout_percentage=flag.rollout_percentage,
        created_at=flag.created_at,
        updated_at=flag.updated_at,
    )


@router.delete(
    "/{flag_name}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_admin)]
)
async def delete_feature_flag(flag_name: str) -> None:
    """Delete a feature flag (admin only)."""
    success = await feature_flag_manager.delete_flag(flag_name)
    
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Feature flag '{flag_name}' not found"
        )


# ============================================================================
# Public Endpoints
# ============================================================================

@router.post("/check/{flag_name}", response_model=FeatureCheckResponse)
async def check_feature(
    flag_name: str,
    check_data: FeatureCheckRequest
) -> FeatureCheckResponse:
    """Check if a feature is enabled for a user."""
    is_enabled = await feature_flag_manager.is_enabled(
        flag_name,
        user_id=check_data.user_id,
        user_roles=check_data.user_roles,
    )
    
    variant = None
    if is_enabled:
        variant = await feature_flag_manager.get_variant(
            flag_name,
            check_data.user_id or "anonymous"
        )
    
    return FeatureCheckResponse(enabled=is_enabled, variant=variant)


@router.post("/my-features", response_model=UserFeaturesResponse)
async def get_my_features(
    check_data: FeatureCheckRequest,
    current_user: Optional[Dict] = Depends(get_current_user)
) -> UserFeaturesResponse:
    """Get all enabled features for the current user."""
    user_id = check_data.user_id
    user_roles = check_data.user_roles
    
    # If authenticated user provided, use their info
    if current_user:
        user_id = current_user.get("sub")
        user_roles = current_user.get("roles", [])
    
    features = await feature_flag_manager.get_enabled_features(
        user_id=user_id,
        user_roles=user_roles,
    )
    
    return UserFeaturesResponse(
        features=features,
        user_id=user_id,
    )


@router.get("/public/enabled-features")
async def get_public_enabled_features() -> Dict[str, bool]:
    """Get publicly visible enabled features (no auth required)."""
    # Only return boolean flags that are globally enabled
    flags = await feature_flag_manager.list_flags()
    
    public_features = {}
    for flag in flags:
        if flag.flag_type == FeatureFlagType.BOOLEAN and flag.enabled:
            public_features[flag.name] = True
    
    return public_features
