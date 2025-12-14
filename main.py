"""
Tether Backend - Phase 1: AI Video Generation Pipeline
========================================================
FastAPI backend that merges two photos into a "Living Video" using Fal.ai/Kling.

Author: Tether Engineering Team
Version: 0.1.0 (Proof of Concept)
"""

import os
import asyncio
import sys
from datetime import datetime
from enum import Enum
from typing import Optional
from contextlib import asynccontextmanager

import fal_client
import httpx
from fastapi import FastAPI, HTTPException, BackgroundTasks, status
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field, HttpUrl
from pydantic_settings import BaseSettings
from loguru import logger

from Exceptions import VideoGenerationError
from FalVideoGenerator import FalVideoGenerator
from Utils import _validate_image_urls


# ============================================================================
# CONFIGURATION
# ============================================================================

class Settings(BaseSettings):
    """Application settings loaded from environment variables."""
    
    # Fal.ai Configuration
    fal_key: str = Field(..., description="Fal.ai API Key")
    
    # Server Configuration
    host: str = "0.0.0.0"
    port: int = 8000
    debug: bool = False
    
    # Video Generation Settings
    video_duration_seconds: float = 5.0
    video_aspect_ratio: str = "9:16"  # Vertical for mobile
    default_prompt: str = "Two people meeting and sharing a warm, loving embrace. Cinematic lighting, emotional moment, high quality, 4K"
    
    # Timeouts
    generation_timeout_seconds: int = 300  # 5 minutes max for video gen
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


# Initialize settings (will fail fast if FAL_KEY is missing)
try:
    settings = Settings()
except Exception as e:
    logger.warning(f"Settings not fully loaded: {e}. Using defaults for development.")
    settings = None


# ============================================================================
# PYDANTIC MODELS
# ============================================================================

class VideoGenerationStatus(str, Enum):
    """Status of a video generation job."""
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


class VideoGenerationRequest(BaseModel):
    """Request model for video generation."""
    
    image_url_a: HttpUrl = Field(
        ...,
        description="URL of the first subject's photo",
        examples=["https://example.com/photo_a.jpg"]
    )
    image_url_b: HttpUrl = Field(
        ...,
        description="URL of the second subject's photo",
        examples=["https://example.com/photo_b.jpg"]
    )
    prompt: Optional[str] = Field(
        default=None,
        description="Custom prompt for video generation. If not provided, uses default romantic reunion prompt.",
        max_length=500
    )
    duration_seconds: Optional[float] = Field(
        default=5.0,
        ge=2.0,
        le=10.0,
        description="Video duration in seconds (2-10)"
    )
    
    class Config:
        json_schema_extra = {
            "example": {
                "image_url_a": "https://storage.example.com/user1/photo.jpg",
                "image_url_b": "https://storage.example.com/user2/photo.jpg",
                "prompt": "Two people walking hand in hand on a beach at sunset",
                "duration_seconds": 5.0
            }
        }


class VideoGenerationResponse(BaseModel):
    """Response model for video generation."""
    
    status: VideoGenerationStatus
    request_id: str = Field(..., description="Unique ID for tracking this request")
    video_url: Optional[str] = Field(None, description="URL of the generated video (when completed)")
    thumbnail_url: Optional[str] = Field(None, description="URL of the video thumbnail")
    duration_seconds: Optional[float] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    error_message: Optional[str] = None
    
    class Config:
        json_schema_extra = {
            "example": {
                "status": "completed",
                "request_id": "req_abc123",
                "video_url": "https://fal.media/files/video_output.mp4",
                "thumbnail_url": "https://fal.media/files/thumbnail.jpg",
                "duration_seconds": 5.0,
                "created_at": "2024-01-15T10:30:00Z",
                "error_message": None
            }
        }


class HealthResponse(BaseModel):
    """Health check response."""
    status: str
    version: str
    timestamp: datetime
    fal_configured: bool


# ============================================================================
# FAL.AI VIDEO GENERATION SERVICE
# ============================================================================

# ============================================================================
# FASTAPI APPLICATION
# ============================================================================

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager for startup/shutdown."""
    # Startup
    logger.info("🚀 Tether Backend starting up...")
    
    if settings and settings.fal_key:
        app.state.video_generator = FalVideoGenerator(settings.fal_key)
        logger.info("✅ Fal.ai client initialized")
    else:
        logger.warning("⚠️ FAL_KEY not configured - video generation disabled")
        app.state.video_generator = None
    
    yield
    
    # Shutdown
    logger.info("👋 Tether Backend shutting down...")


app = FastAPI(
    title="Tether API",
    description="AI-powered video generation to bridge physical gaps between loved ones",
    version="0.1.0",
    lifespan=lifespan,
)

# CORS middleware for Flutter app
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Restrict in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ============================================================================
# API ENDPOINTS
# ============================================================================

@app.get("/", response_model=HealthResponse)
async def health_check():
    """Health check endpoint."""
    return HealthResponse(
        status="healthy",
        version="0.1.0",
        timestamp=datetime.utcnow(),
        fal_configured=app.state.video_generator is not None,
    )


@app.get("/health", response_model=HealthResponse)
async def health():
    """Alias for health check."""
    return await health_check()


@app.post(
    "/api/v1/generate-video",
    response_model=VideoGenerationResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Generate a Living Video",
    description="Merge two photos into a living video using AI",
)
async def generate_video(request: VideoGenerationRequest):
    """
    Generate a "Living Video" from two subject photos.
    
    This endpoint accepts two image URLs and uses Fal.ai/Kling to generate
    a video showing the subjects interacting (e.g., embracing, walking together).
    
    **Process:**
    1. Validate image URLs are accessible
    2. Submit generation request to Fal.ai
    3. Wait for completion (can take 1-3 minutes)
    4. Return video URL
    
    **Note:** This is a synchronous endpoint for POC. Production will use
    async webhooks for better UX.
    """
    # Check if video generator is configured
    if app.state.video_generator is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Video generation service not configured. Set FAL_KEY environment variable.",
        )
    
    request_id = f"req_{datetime.utcnow().strftime('%Y%m%d%H%M%S%f')}"
    logger.info(f"[{request_id}] New video generation request received")
    
    # Use custom prompt or default
    prompt = request.prompt or settings.default_prompt
    
    try:
        # Validate image URLs are accessible
        await _validate_image_urls(str(request.image_url_a), str(request.image_url_b))
        
        # Generate video
        result = await app.state.video_generator.generate_video(
            image_url_a=str(request.image_url_a),
            image_url_b=str(request.image_url_b),
            prompt=prompt,
            duration_seconds=request.duration_seconds or 5.0,
        )
        
        logger.info(f"[{request_id}] Video generation completed successfully")
        
        return VideoGenerationResponse(
            status=VideoGenerationStatus.COMPLETED,
            request_id=request_id,
            video_url=result["video_url"],
            thumbnail_url=result.get("thumbnail_url"),
            duration_seconds=result.get("duration_seconds", 5.0),
        )
        
    except VideoGenerationError as e:
        logger.error(f"[{request_id}] Video generation failed: {e}")
        return VideoGenerationResponse(
            status=VideoGenerationStatus.FAILED,
            request_id=request_id,
            error_message=str(e),
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.exception(f"[{request_id}] Unexpected error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Internal server error: {str(e)}",
        )


@app.post(
    "/api/v1/generate-video/async",
    response_model=VideoGenerationResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Generate Video (Async)",
    description="Submit a video generation job for async processing",
)
async def generate_video_async(
    request: VideoGenerationRequest,
    background_tasks: BackgroundTasks,
):
    """
    Submit an async video generation request.
    
    Returns immediately with a request_id. The client should poll
    `/api/v1/status/{request_id}` or wait for a webhook callback.
    
    **Note:** This is a placeholder for Phase 2. Currently just returns pending status.
    """
    request_id = f"req_{datetime.utcnow().strftime('%Y%m%d%H%M%S%f')}"
    
    # TODO: In Phase 2, add to job queue (Redis/Celery) and process in background
    logger.info(f"[{request_id}] Async video generation request received (not yet implemented)")
    
    return VideoGenerationResponse(
        status=VideoGenerationStatus.PENDING,
        request_id=request_id,
        error_message="Async processing will be implemented in Phase 2",
    )


# ============================================================================
# MAIN ENTRY POINT
# ============================================================================

if __name__ == "__main__":
    import uvicorn
    print(sys.version)
    # For local development
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info",
    )
