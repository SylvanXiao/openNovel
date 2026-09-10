---
name: "agnes-image"
description: "Generate and edit images via Agnes Image 2.5 Flash API. Invoke when the user wants to create images from text, transform existing images, or compose multiple images into one."
---

# Agnes Image 2.5 Flash

Generate and edit images through the Agnes AI API gateway using `agnes-image-2.5-flash`. Supports text-to-image, image-to-image, and multi-image composition.

## Configuration

| Setting | Value |
|---|---|
| Base URL | `https://apihub.agnes-ai.com/v1` |
| Endpoint | `POST /v1/images/generations` |
| Model | `agnes-image-2.5-flash` |
| API Key | Environment variable `AGNES_API_KEY` |
| Auth header | `Authorization: Bearer $AGNES_API_KEY` |

## Prerequisites

- Register at https://platform.agnes-ai.com/ and create an API key
- Export `AGNES_API_KEY` to your environment

## Request Parameters

| Parameter | Type | Required | Description |
|---|---|---|---|
| `model` | string | Yes | Use `agnes-image-2.5-flash` for text-to-image. Use `agnes-image-2.1-flash` for multi-image composition (≥2 input images) if 2.5 returns 403 `team_model_access_denied` on the multi-image path |
| `prompt` | string | Yes | Text instruction for generation or editing |
| `size` | string | Yes | Size tier: `1K`, `2K`, `3K`, `4K` (recommended). Legacy values like `1024x768` are also accepted |
| `ratio` | string | No | Aspect ratio: `1:1`, `3:4`, `4:3`, `16:9`, `9:16`, `2:3`, `3:2`, `21:9`. Default `1:1` |
| `image` | string[] | For img2img / multi-image | Input images as public URLs or Data URI Base64 strings. Pass multiple for composition |
| `return_base64` | boolean | No | Return image as Base64 instead of URL |
| `extra_body.response_format` | string | No | `url` or `b64_json` (alternative to `return_base64`) |

## Size and Ratio Reference

Use `size` with `ratio` for predictable output dimensions.

| Ratio | 1K | 2K | 3K | 4K |
|---|---|---|---|---|
| 1:1 | 1024x1024 | 2048x2048 | 3072x3072 | 4096x4096 |
| 3:4 | 864x1152 | 1728x2304 | 2592x3456 | 3456x4608 |
| 4:3 | 1152x864 | 2304x1728 | 3456x2592 | 4608x3456 |
| 16:9 | 1312x736 | 2624x1472 | 3936x2208 | 5248x2944 |
| 9:16 | 736x1312 | 1472x2624 | 2208x3936 | 2944x5248 |
| 2:3 | 832x1248 | 1664x2496 | 2496x3744 | 3328x4992 |
| 3:2 | 1248x832 | 2496x1664 | 3744x2496 | 4992x3328 |
| 21:9 | 1568x672 | 3136x1344 | 4704x2016 | 6272x2688 |

For common 16:9 display assets like 1920x1080, use `size: "2K"` + `ratio: "16:9"` (2624x1472), then crop/resize downstream if needed.

## Usage Examples

### Text-to-Image (URL output)

```bash
curl -X POST https://apihub.agnes-ai.com/v1/images/generations \
  -H "Authorization: Bearer $AGNES_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "model": "agnes-image-2.5-flash",
    "prompt": "A watercolor painting of a cat sitting on a windowsill watching rain",
    "size": "2K",
    "ratio": "3:4"
  }'
```

Response path: `data[0].url`

### Text-to-Image (Base64 output)

```bash
curl -X POST https://apihub.agnes-ai.com/v1/images/generations \
  -H "Authorization: Bearer $AGNES_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "model": "agnes-image-2.5-flash",
    "prompt": "A neon cyberpunk city at night with flying cars",
    "size": "4K",
    "ratio": "16:9",
    "return_base64": true
  }'
```

Response path: `data[0].b64_json`

### Image-to-Image (style transfer)

```bash
curl -X POST https://apihub.agnes-ai.com/v1/images/generations \
  -H "Authorization: Bearer $AGNES_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "model": "agnes-image-2.5-flash",
    "prompt": "Transform this photo into an anime-style illustration",
    "size": "2K",
    "ratio": "1:1",
    "image": ["https://example.com/photo.jpg"]
  }'
```

### Multi-Image Composition

```bash
curl -X POST https://apihub.agnes-ai.com/v1/images/generations \
  -H "Authorization: Bearer $AGNES_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "model": "agnes-image-2.5-flash",
    "prompt": "Combine these two characters into a single scene where they meet at a cafe",
    "size": "2K",
    "ratio": "16:9",
    "image": [
      "https://example.com/character_a.png",
      "https://example.com/character_b.png"
    ]
  }'
```

### Data URI Input (Base64)

```bash
curl -X POST https://apihub.agnes-ai.com/v1/images/generations \
  -H "Authorization: Bearer $AGNES_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "model": "agnes-image-2.5-flash",
    "prompt": "Make this image look like a Renaissance painting",
    "size": "1K",
    "ratio": "1:1",
    "image": ["data:image/png;base64,iVBORw0KGgoAAA..."]
  }'
```

## Response Format

| Field | Type | Description |
|---|---|---|
| `created` | integer | Request timestamp |
| `data[].url` | string / null | Generated image URL (null when using Base64 output) |
| `data[].b64_json` | string / null | Base64 image data (null when using URL output) |
| `data[].revised_prompt` | string / null | Revised prompt if available |

## Prompting Guide

- **Text-to-image**: Be specific about subject, style, lighting, mood, and composition. Include a clear scene description.
- **Image-to-image**: State the transformation explicitly ("convert this photo to watercolor", "add a sunset background to this image").
- **Multi-image**: Describe how the images should relate ("combine these characters", "place this object in that environment").

## Error Handling

| HTTP Status | Meaning |
|---|---|
| 400 | Bad request — check parameter values, image URLs, and size/ratio combinations |
| 401 | Invalid or missing API key |
| 403 | Account or model access denied |
| 429 | Rate limit exceeded — back off and retry |
| 500 | Internal server error — retry with backoff |

## Security Notes

- Never expose `AGNES_API_KEY` in client code, logs, or public repositories
- All input image URLs must be publicly accessible
- Use HTTPS for all requests

## Pricing

Currently all size tiers and input reference images are **free** ($0). Pricing subject to change; refer to the latest Agnes AI platform announcement.
