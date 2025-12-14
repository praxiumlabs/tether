# Tether Backend - Phase 1: AI Pipeline POC

> **AI-powered video generation to bridge physical gaps between loved ones.**

This is the backend proof-of-concept for the Tether mobile application. It validates the AI video generation pipeline using Fal.ai/Kling before building the Flutter frontend.

## 🎯 What This Does

Accepts two photos (Subject A and Subject B) and uses generative AI to create a "Living Video" showing them together — embracing, walking, or sharing a moment they couldn't have in real life.

## 🏗️ Architecture

```
┌─────────────────┐     ┌─────────────────┐     ┌─────────────────┐
│   Flutter App   │────▶│   FastAPI       │────▶│   Fal.ai/Kling  │
│   (Phase 2)     │     │   Backend       │     │   Video Model   │
└─────────────────┘     └─────────────────┘     └─────────────────┘
                               │
                               ▼
                        ┌─────────────────┐
                        │   Supabase      │
                        │   (Phase 2)     │
                        └─────────────────┘
```

## 🚀 Quick Start

### Prerequisites

- Python 3.11+
- Fal.ai API key ([Get one here](https://fal.ai/dashboard/keys))

### Installation

```bash
# Clone and enter directory
cd tether-backend

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Configure environment
cp .env.example .env
# Edit .env and add your FAL_KEY
```

### Run the Server

```bash
# Development mode with auto-reload
python main.py

# Or using uvicorn directly
uvicorn main:app --reload --port 8000
```

The API will be available at `http://localhost:8000`

## 📡 API Endpoints

### Health Check

```bash
GET /
GET /health
```

Returns server status and configuration.

### Generate Video (Synchronous)

```bash
POST /api/v1/generate-video
Content-Type: application/json

{
  "image_url_a": "https://example.com/photo_a.jpg",
  "image_url_b": "https://example.com/photo_b.jpg",
  "prompt": "Two people embracing warmly at an airport reunion",
  "duration_seconds": 5.0
}
```

**Response:**
```json
{
  "status": "completed",
  "request_id": "req_20240115103000123456",
  "video_url": "https://fal.media/files/output_video.mp4",
  "thumbnail_url": "https://fal.media/files/thumbnail.jpg",
  "duration_seconds": 5.0,
  "created_at": "2024-01-15T10:30:00Z",
  "error_message": null
}
```

## 🧪 Testing the API

### Using cURL

```bash
# Health check
curl http://localhost:8000/health

# Generate video
curl -X POST http://localhost:8000/api/v1/generate-video \
  -H "Content-Type: application/json" \
  -d '{
    "image_url_a": "https://images.unsplash.com/photo-1507003211169-0a1dd7228f2d?w=400",
    "image_url_b": "https://images.unsplash.com/photo-1494790108377-be9c29b29330?w=400",
    "prompt": "Two people walking hand in hand on a beach at sunset"
  }'
```

### Using HTTPie

```bash
# Health check
http GET localhost:8000/health

# Generate video
http POST localhost:8000/api/v1/generate-video \
  image_url_a="https://example.com/photo_a.jpg" \
  image_url_b="https://example.com/photo_b.jpg" \
  prompt="A warm embrace between two loved ones"
```

### Interactive API Docs

Visit `http://localhost:8000/docs` for Swagger UI.

## ⚙️ Configuration

| Variable | Description | Default |
|----------|-------------|---------|
| `FAL_KEY` | Fal.ai API key (required) | - |
| `HOST` | Server host | `0.0.0.0` |
| `PORT` | Server port | `8000` |
| `DEBUG` | Enable debug mode | `false` |
| `VIDEO_DURATION_SECONDS` | Default video length | `5.0` |
| `VIDEO_ASPECT_RATIO` | Output aspect ratio | `9:16` |
| `DEFAULT_PROMPT` | Fallback prompt | See .env.example |

## 🎬 Video Generation Notes

### Current Limitations (POC)

1. **Single Reference Image**: Kling's image-to-video uses one primary reference. We use Subject A as the base and describe Subject B in the prompt.

2. **Synchronous Processing**: Video generation takes 1-3 minutes. The current endpoint blocks until complete. Phase 2 will implement webhooks.

3. **No Face Blending**: True dual-subject compositing requires pre-processing (Phase 2).

### Dual-Subject Strategy (Phase 2)

For production, we'll implement a two-stage pipeline:

```
Stage 1: Face Composite
├── Extract face embeddings from both photos
├── Create side-by-side or overlay composite
└── Use as reference image

Stage 2: Video Generation
├── Submit composite to Kling
├── Use enhanced prompt for interaction
└── Post-process for consistency
```

## 📁 Project Structure

```
tether-backend/
├── main.py              # FastAPI application
├── requirements.txt     # Python dependencies
├── .env.example         # Environment template
├── .env                 # Your local config (git-ignored)
└── README.md            # This file
```

## 🚧 Phase 2 Roadmap

- [ ] Supabase integration (auth, storage, database)
- [ ] Async video generation with webhooks
- [ ] Video storage and CDN delivery
- [ ] Dual-subject face compositing
- [ ] Rate limiting and API keys
- [ ] WebSocket progress updates

## 🔧 Deployment (Render/Railway)

### Render

1. Connect your GitHub repo
2. Set environment variables in dashboard
3. Use start command: `uvicorn main:app --host 0.0.0.0 --port $PORT`

### Railway

1. Connect your GitHub repo
2. Add environment variables
3. Railway auto-detects Python and uses `requirements.txt`

## 📝 License

Proprietary - Tether Inc.
