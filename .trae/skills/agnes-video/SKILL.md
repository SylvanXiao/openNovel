---
name: "agnes-video"
description: "Generate videos via Agnes Video 2.5 Flash API with text-to-video, keyframe control, and reference generation. Invoke when the user wants to create videos, animate images, or produce short video clips."
---

# Agnes Video 2.5 Flash

Generate videos through the Agnes AI API gateway using `agnes-video-2.5-flash`. Supports text-to-video, keyframe control, and image/audio reference generation. Uses an OpenAI Videos-compatible API with an asynchronous task model.

## Configuration

| Setting | Value |
|---|---|
| Base URL | `https://apihub.agnes-ai.com/v1` |
| Create task | `POST /v1/videos` |
| Query task | `GET /agnesapi?video_id=<VIDEO_ID>&model_name=agnes-video-2.5-flash` |
| Model | `agnes-video-2.5-flash` |
| API Key | Environment variable `AGNES_API_KEY` |
| Auth header | `Authorization: Bearer $AGNES_API_KEY` |

## Prerequisites

- Register at https://platform.agnes-ai.com/ and create an API key
- Export `AGNES_API_KEY` to your environment

## Request Parameters

### Common Parameters

| Parameter | Type | Required | Description |
|---|---|---|---|
| `model` | string | Yes | Fixed value `agnes-video-2.5-flash` |
| `prompt` | string | Yes | Video description. In `reference` mode, use `<Picture N>` and `<Audio N>` to refer to input media |
| `mode` | string | Yes | `text`, `keyframe`, or `reference` |
| `seconds` | string | No | Duration as string `"4"` to `"12"`, default `"5"` |
| `size` | string | No | Fixed `"720P"` for Flash. Any other value returns HTTP 400 |
| `aspect_ratio` | string | No | Default `16:9` |
| `seed` | integer | No | Random seed for reproducibility |
| `n` | integer | No | Only `1` supported, default `1` |

### Mode-Specific Parameters

| Parameter | Type | Mode | Description |
|---|---|---|---|
| `first_frame` | string | `keyframe` | First-frame image URL. At least one of `first_frame` or `last_frame` required |
| `last_frame` | string | `keyframe` | Last-frame image URL. At least one of `first_frame` or `last_frame` required |
| `images` | string[] | `reference` | Reference image URLs. Max **5** images |
| `audios` | string[] | `reference` | Reference audio URLs. Max **3** clips |
| `videos` | object[] | `reference` | **Not supported** — any non-empty value returns HTTP 400 |

### Mode Rules

| Mode | Use Case | Required Media | Disallowed Fields |
|---|---|---|---|
| `text` | Text-to-video | None | `first_frame`, `last_frame`, `images`, `audios`, `videos` |
| `keyframe` | Frame control | At least one of `first_frame` / `last_frame` | `images`, `audios`, `videos` |
| `reference` | Media reference | At least one non-empty `images` or `audios` | `first_frame`, `last_frame`, `videos` |

In `reference` mode, `images` and `audios` can be used separately or together. All media URLs must be publicly accessible to Agnes AI and remain valid until the task completes.

## Video Size and Aspect Ratio

`size` is fixed to `"720P"`. Select output dimensions via `aspect_ratio`:

| aspect_ratio | Output Pixels |
|---|---|
| `21:9` | 1680x720 |
| `16:9` | 1280x704 |
| `4:3` | 960x720 |
| `1:1` | 720x720 |
| `3:4` | 720x960 |
| `9:16` | 720x1280 |

## Async Workflow

Video generation is asynchronous:

1. **Create task** — `POST /v1/videos` returns a task with `video_id`
2. **Poll** — `GET /agnesapi?video_id=<VIDEO_ID>&model_name=agnes-video-2.5-flash` every 1–2 seconds
3. **Complete** — When `status` becomes `completed`, the video URL is available; when `failed`, check the error

Use `video_id` + `model_name` for all modes (`text`, `keyframe`, `reference`). Querying by `video_id` alone is only valid for `mode: "text"`.

## Usage Examples

### Text-to-Video

```bash
# Step 1: Create task
curl -X POST https://apihub.agnes-ai.com/v1/videos \
  -H "Authorization: Bearer $AGNES_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "model": "agnes-video-2.5-flash",
    "prompt": "A cinematic drone shot flying over a misty mountain range at sunrise",
    "mode": "text",
    "seconds": "8",
    "size": "720P",
    "aspect_ratio": "16:9"
  }'
# Response contains video_id

# Step 2: Poll for result
curl -X GET "https://apihub.agnes-ai.com/agnesapi?video_id=<VIDEO_ID>&model_name=agnes-video-2.5-flash" \
  -H "Authorization: Bearer $AGNES_API_KEY"
```

### Keyframe Control (first + last frame)

```bash
curl -X POST https://apihub.agnes-ai.com/v1/videos \
  -H "Authorization: Bearer $AGNES_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "model": "agnes-video-2.5-flash",
    "prompt": "Smooth transition from day to night over a city skyline",
    "mode": "keyframe",
    "first_frame": "https://example.com/day_skyline.jpg",
    "last_frame": "https://example.com/night_skyline.jpg",
    "seconds": "5",
    "size": "720P",
    "aspect_ratio": "16:9"
  }'
```

### Image Reference (up to 5 images)

```bash
curl -X POST https://apihub.agnes-ai.com/v1/videos \
  -H "Authorization: Bearer $AGNES_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "model": "agnes-video-2.5-flash",
    "prompt": "A character from <Picture 1> walks through the environment shown in <Picture 2>",
    "mode": "reference",
    "images": [
      "https://example.com/character.png",
      "https://example.com/environment.jpg"
    ],
    "seconds": "6",
    "size": "720P",
    "aspect_ratio": "9:16"
  }'
```

### Audio Reference (up to 3 clips)

```bash
curl -X POST https://apihub.agnes-ai.com/v1/videos \
  -H "Authorization: Bearer $AGNES_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "model": "agnes-video-2.5-flash",
    "prompt": "A visualizer that reacts to the music in <Audio 1>",
    "mode": "reference",
    "audios": [
      "https://example.com/track.mp3"
    ],
    "seconds": "10",
    "size": "720P",
    "aspect_ratio": "16:9"
  }'
```

## Flash-Specific Constraints

| Validation | Rule | Failure Response |
|---|---|---|
| `size` | Only `"720P"` supported | HTTP 400: `size must be 720P` |
| `images` count | Max 5 images | HTTP 400: `images length must not exceed 5` |
| `audios` count | Max 3 clips | HTTP 400: `audios length must not exceed 3` |
| `videos` input | Not supported | HTTP 400: `videos is not supported` |

When multiple validation errors exist in one request, the API returns the first detected error in this order: `size` → `images` → `audios` → `videos`.

## Error Handling

| HTTP Status | Meaning |
|---|---|
| 400 | Bad request — check size, media counts, mode-specific fields |
| 401 | Invalid or missing API key |
| 403 | Account or model access denied |
| 429 | Rate limit exceeded — back off and retry |
| 500 | Internal server error — retry with backoff |

## Security Notes

- Never expose `AGNES_API_KEY` in client code, logs, or public repositories
- All media URLs must be publicly accessible to Agnes AI
- Use HTTPS for all requests

## Pricing

Currently **free** ($0/second). Pricing subject to change; refer to the latest Agnes AI platform announcement.
