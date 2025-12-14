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


class FalVideoGenerator:
    """
    Service class for generating videos using Fal.ai API.

    Supports multiple video models:
    - Kling: Best for realistic human motion
    - Runway Gen-3: Good for artistic styles
    - Luma Dream Machine: Fast generation
    """

    # Fal.ai model endpoints
    KLING_MODEL = "fal-ai/kling-video/v1.5/pro/image-to-video"
    KLING_STANDARD = "fal-ai/kling-video/v1/standard/image-to-video"
    LUMA_MODEL = "fal-ai/luma-dream-machine"

    def __init__(self, api_key: str):
        """Initialize the Fal.ai client."""
        self.api_key = api_key
        os.environ["FAL_KEY"] = api_key
        logger.info("FalVideoGenerator initialized")

    async def generate_video(
            self,
            image_url_a: str,
            image_url_b: str,
            prompt: str,
            duration_seconds: float = 5.0,
    ) -> dict:
        """
        Generate a video merging two subjects.

        For dual-subject consistency, we use a composite approach:
        1. Create a reference composite image (side-by-side or overlay)
        2. Use that as the source for image-to-video generation
        3. Apply motion prompts for the reunion/interaction

        Args:
            image_url_a: URL of the first subject's photo
            image_url_b: URL of the second subject's photo
            prompt: Text prompt describing the desired video
            duration_seconds: Length of the output video

        Returns:
            Dict containing video_url, thumbnail_url, and metadata
        """
        logger.info(f"Starting video generation with prompt: {prompt[:50]}...")

        try:
            # Build the enhanced prompt for dual-subject interaction
            enhanced_prompt = self._build_dual_subject_prompt(prompt)

            # For POC, we'll use image_url_a as the primary reference
            # In production, we'd create a composite image first
            #
            # NOTE: Kling's image-to-video works best with a single reference image.
            # For true dual-subject merging, we have two approaches:
            #
            # Approach A (Current POC): Use subject A as reference, describe B in prompt
            # Approach B (Production): Pre-process images into a composite, then animate

            logger.info(f"Calling Fal.ai Kling model: {self.KLING_STANDARD}")

            # Use fal_client.subscribe for real-time progress tracking
            result = await asyncio.to_thread(
                fal_client.subscribe,
                self.KLING_STANDARD,
                arguments={
                    "prompt": enhanced_prompt,
                    "image_url": str(image_url_a),  # Primary reference
                    "duration": "5",  # Kling uses string: "5" or "10"
                    "aspect_ratio": "9:16",  # Vertical for mobile
                },
                with_logs=True,
                on_queue_update=self._log_queue_update,
            )

            logger.info(f"Fal.ai response received: {result}")

            # Extract video URL from result
            video_url = self._extract_video_url(result)
            thumbnail_url = self._extract_thumbnail_url(result)

            return {
                "video_url": video_url,
                "thumbnail_url": thumbnail_url,
                "duration_seconds": duration_seconds,
                "model_used": self.KLING_STANDARD,
                "raw_response": result,
            }

        except fal_client.FalClientError as e:
            logger.error(f"Fal.ai client error: {e}")
            raise VideoGenerationError(f"Fal.ai API error: {str(e)}")
        except Exception as e:
            logger.error(f"Unexpected error during video generation: {e}")
            raise VideoGenerationError(f"Video generation failed: {str(e)}")

    def _build_dual_subject_prompt(self, base_prompt: str) -> str:
        """
        Enhance the prompt for better dual-subject consistency.

        Adds specific instructions for the model to maintain identity
        and create natural interactions.
        """
        enhancement = (
            "Maintain consistent facial features and identity throughout. "
            "Natural, fluid motion. Cinematic quality. "
            "Emotionally authentic interaction. "
        )
        return f"{enhancement}{base_prompt}"

    def _log_queue_update(self, update):
        """Log Fal.ai queue updates for debugging."""
        if hasattr(update, 'status'):
            logger.debug(f"Fal.ai queue status: {update.status}")
        if hasattr(update, 'logs'):
            for log in update.logs:
                logger.debug(f"Fal.ai log: {log.get('message', log)}")

    def _extract_video_url(self, result: dict) -> str:
        """Extract video URL from Fal.ai response."""
        # Kling response structure
        if "video" in result:
            if isinstance(result["video"], dict):
                return result["video"].get("url", "")
            return result["video"]

        # Alternative response structures
        if "output" in result:
            output = result["output"]
            if isinstance(output, dict) and "video" in output:
                return output["video"].get("url", output["video"])
            if isinstance(output, str):
                return output

        # Fallback
        if "url" in result:
            return result["url"]

        logger.warning(f"Could not extract video URL from result: {result}")
        return ""

    def _extract_thumbnail_url(self, result: dict) -> Optional[str]:
        """Extract thumbnail URL from Fal.ai response if available."""
        if "thumbnail" in result:
            if isinstance(result["thumbnail"], dict):
                return result["thumbnail"].get("url")
            return result["thumbnail"]

        if "video" in result and isinstance(result["video"], dict):
            return result["video"].get("thumbnail_url")

        return None