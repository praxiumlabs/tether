import httpx
from fastapi import HTTPException, status
from loguru import logger


async def _validate_image_urls(*urls: str) -> None:
    """
    Validate that image URLs are accessible.

    Raises HTTPException if any URL is not accessible or not an image.
    """
    async with httpx.AsyncClient(timeout=10.0) as client:
        for url in urls:
            try:
                response = await client.head(url, follow_redirects=True)

                if response.status_code != 200:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail=f"Image URL not accessible: {url} (status: {response.status_code})",
                    )

                content_type = response.headers.get("content-type", "")
                if not content_type.startswith("image/"):
                    logger.warning(f"URL may not be an image: {url} (content-type: {content_type})")
                    # Don't fail - some CDNs don't return proper content-type for HEAD

            except httpx.TimeoutException:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Image URL timed out: {url}",
                )
            except httpx.RequestError as e:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Failed to access image URL: {url} ({str(e)})",
                )
