#!/usr/bin/env python3
"""
Tether API Test Script
======================
Quick validation script for the video generation endpoint.

Usage:
    python test_api.py [--url BASE_URL]
"""

import argparse
import httpx
import json
import time
from datetime import datetime

# Test image URLs (publicly accessible stock photos)
TEST_IMAGES = {
    "subject_a": "https://images.unsplash.com/photo-1507003211169-0a1dd7228f2d?w=400&h=600&fit=crop",
    "subject_b": "https://images.unsplash.com/photo-1494790108377-be9c29b29330?w=400&h=600&fit=crop",
}

def test_health(base_url: str) -> bool:
    """Test the health endpoint."""
    print("\n🔍 Testing health endpoint...")
    
    try:
        response = httpx.get(f"{base_url}/health", timeout=10.0)
        data = response.json()
        
        print(f"   Status: {data.get('status')}")
        print(f"   Version: {data.get('version')}")
        print(f"   Fal.ai Configured: {data.get('fal_configured')}")
        
        if response.status_code == 200 and data.get("status") == "healthy":
            print("   ✅ Health check passed")
            return True
        else:
            print("   ❌ Health check failed")
            return False
            
    except Exception as e:
        print(f"   ❌ Error: {e}")
        return False


def test_video_generation(base_url: str, skip_generation: bool = False) -> bool:
    """Test the video generation endpoint."""
    print("\n🎬 Testing video generation endpoint...")
    
    if skip_generation:
        print("   ⏭️  Skipping actual generation (use --generate to run)")
        return True
    
    payload = {
        "image_url_a": TEST_IMAGES["subject_a"],
        "image_url_b": TEST_IMAGES["subject_b"],
        "prompt": "Two people meeting for coffee, warm smiles, natural conversation",
        "duration_seconds": 5.0,
    }
    
    print(f"   Sending request...")
    print(f"   Subject A: {payload['image_url_a'][:50]}...")
    print(f"   Subject B: {payload['image_url_b'][:50]}...")
    print(f"   Prompt: {payload['prompt']}")
    
    start_time = time.time()
    
    try:
        # Long timeout for video generation (up to 5 minutes)
        response = httpx.post(
            f"{base_url}/api/v1/generate-video",
            json=payload,
            timeout=300.0,
        )
        
        elapsed = time.time() - start_time
        data = response.json()
        
        print(f"\n   Response (took {elapsed:.1f}s):")
        print(f"   Status: {data.get('status')}")
        print(f"   Request ID: {data.get('request_id')}")
        
        if data.get("status") == "completed":
            print(f"   Video URL: {data.get('video_url')}")
            print(f"   Thumbnail: {data.get('thumbnail_url')}")
            print(f"   Duration: {data.get('duration_seconds')}s")
            print("   ✅ Video generation succeeded!")
            return True
        else:
            print(f"   Error: {data.get('error_message')}")
            print("   ❌ Video generation failed")
            return False
            
    except httpx.TimeoutException:
        print("   ❌ Request timed out (exceeded 5 minutes)")
        return False
    except Exception as e:
        print(f"   ❌ Error: {e}")
        return False


def test_validation(base_url: str) -> bool:
    """Test input validation."""
    print("\n🛡️  Testing input validation...")
    
    # Test with invalid URL
    payload = {
        "image_url_a": "not-a-valid-url",
        "image_url_b": TEST_IMAGES["subject_b"],
    }
    
    try:
        response = httpx.post(
            f"{base_url}/api/v1/generate-video",
            json=payload,
            timeout=10.0,
        )
        
        if response.status_code == 422:  # Validation error
            print("   ✅ Invalid URL correctly rejected")
            return True
        else:
            print(f"   ⚠️  Unexpected status: {response.status_code}")
            return False
            
    except Exception as e:
        print(f"   ❌ Error: {e}")
        return False


def main():
    parser = argparse.ArgumentParser(description="Test Tether API endpoints")
    parser.add_argument(
        "--url",
        default="http://localhost:8000",
        help="Base URL of the API (default: http://localhost:8000)",
    )
    parser.add_argument(
        "--generate",
        action="store_true",
        help="Actually run video generation (takes 1-3 minutes)",
    )
    
    args = parser.parse_args()
    
    print("=" * 60)
    print("🔗 TETHER API TEST SUITE")
    print("=" * 60)
    print(f"Target: {args.url}")
    print(f"Time: {datetime.now().isoformat()}")
    
    results = []
    
    # Run tests
    results.append(("Health Check", test_health(args.url)))
    results.append(("Input Validation", test_validation(args.url)))
    results.append(("Video Generation", test_video_generation(args.url, skip_generation=not args.generate)))
    
    # Summary
    print("\n" + "=" * 60)
    print("📊 TEST SUMMARY")
    print("=" * 60)
    
    passed = sum(1 for _, result in results if result)
    total = len(results)
    
    for name, result in results:
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"   {name}: {status}")
    
    print(f"\n   Total: {passed}/{total} passed")
    
    if passed == total:
        print("\n🎉 All tests passed!")
        return 0
    else:
        print("\n⚠️  Some tests failed")
        return 1


if __name__ == "__main__":
    exit(main())
