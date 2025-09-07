# NextContact API Documentation

## Overview

NextContact is a minimalist web service for transcribing and analyzing manager-client audio conversations. It provides comprehensive audio processing through WhisperX transcription, LLM-powered analysis, and webhook notifications.

**Base URL:** `http://localhost:8000`  
**API Version:** 1.0.0  
**Content Type:** `application/json`

---

## Authentication

Currently, the API does not require authentication. For production deployment, implement appropriate authentication mechanisms.

---

## Response Format

All API responses follow a standardized JSON structure:

```json
{
  "success": boolean,
  "data": object | null,
  "error": string | null,
  "metadata": object | null
}
```

### HTTP Status Codes

- `200` - Success
- `400` - Bad Request (invalid input)
- `404` - Not Found
- `422` - Validation Error
- `500` - Internal Server Error

---

## Core Endpoints

### 1. Health Check

**GET** `/health`

Check service health and availability.

**Response:**
```json
{
  "success": true,
  "data": {
    "status": "healthy",
    "timestamp": "2025-09-07T12:00:00Z",
    "version": "1.0.0"
  }
}
```

### 2. Root Information

**GET** `/`

Get basic service information.

**Response:**
```json
{
  "message": "NextContact API",
  "version": "1.0.0", 
  "status": "running"
}
```

---

## Audio Processing Workflow

### 3. Upload Audio

**POST** `/api/upload`

Upload audio file for processing via URL.

**Request Body:**
```json
{
  "audio_url": "https://example.com/audio.wav",
  "webhook_url": "https://your-server.com/webhook" // optional
}
```

**Response:**
```json
{
  "success": true,
  "data": {
    "conversation_id": 123,
    "status": "uploaded",
    "audio_url": "https://example.com/audio.wav",
    "local_file_path": "/path/to/stored/file.wav",
    "webhook_url": "https://your-server.com/webhook"
  }
}
```

### 4. Start Transcription

**POST** `/api/transcribe/{conversation_id}`

Start WhisperX transcription with speaker diarization.

**Path Parameters:**
- `conversation_id` (integer) - ID of the uploaded conversation

**Response:**
```json
{
  "success": true,
  "data": {
    "conversation_id": 123,
    "status": "transcribing",
    "message": "Transcription started",
    "estimated_completion": "2025-09-07T12:05:00Z"
  }
}
```

### 5. Get Processing Status

**GET** `/api/status/{conversation_id}`

Get current processing status and progress.

**Path Parameters:**
- `conversation_id` (integer) - ID of the conversation

**Response:**
```json
{
  "success": true,
  "data": {
    "conversation_id": 123,
    "status": "analyzing",
    "stage": "analysis",
    "progress": 0.75,
    "upload_status": "completed",
    "transcription_status": "completed", 
    "analysis_status": "in_progress",
    "has_audio_file": true,
    "has_transcription": true,
    "has_analysis": false,
    "last_error": null,
    "error_stage": null,
    "created_at": "2025-09-07T12:00:00Z",
    "last_updated": "2025-09-07T12:04:30Z",
    "estimated_completion": "2025-09-07T12:05:00Z"
  },
  "metadata": {
    "last_check": "2025-09-07T12:04:35Z",
    "worker_statuses": {
      "transcription": "completed",
      "analysis": "running"
    }
  }
}
```

### 6. Get Detailed Status

**GET** `/api/status/{conversation_id}/detailed`

Get detailed status with diagnostic information.

**Response:** Extended version of status response with additional diagnostic data.

---

## Analysis Endpoints

### 7. Analyze Pauses

**POST** `/api/analyze-pauses/{conversation_id}`

Analyze conversation pauses and hold periods.

**Response:**
```json
{
  "success": true,
  "data": {
    "conversation_id": 123,
    "pause_analysis": {
      "total_pauses": 15,
      "long_pauses": [
        {
          "start_time": 45.2,
          "end_time": 58.7,
          "duration": 13.5,
          "context": "after pricing discussion"
        }
      ],
      "hold_periods": [
        {
          "start_time": 120.0,
          "end_time": 180.0,
          "duration": 60.0,
          "type": "music_hold"
        }
      ],
      "metadata": {
        "analysis_version": "1.0",
        "total_duration": 300.0
      }
    }
  }
}
```

### 8. Analyze Sentiment

**POST** `/api/analyze-sentiment/{conversation_id}`

Perform sentiment analysis and trigger phrase detection.

**Response:**
```json
{
  "success": true,
  "data": {
    "conversation_id": 123,
    "sentiment_analysis": {
      "overall_sentiment": "neutral",
      "detected_triggers": [
        {
          "phrase": "this is ridiculous",
          "timestamp": 67.5,
          "severity": "medium",
          "context": "client expressing frustration",
          "employee_response": "I understand your concern"
        }
      ],
      "critical_moments": [
        {
          "timestamp": 67.5,
          "type": "client_frustration",
          "description": "Client expressed strong dissatisfaction",
          "resolution_quality": "good"
        }
      ],
      "metadata": {
        "requires_attention": false,
        "confidence_score": 0.87
      }
    }
  }
}
```

---

## Data Retrieval

### 9. List Conversations

**GET** `/api/conversations`

Get list of all conversations.

**Query Parameters:**
- `limit` (integer, optional) - Maximum number of results (default: 50)
- `offset` (integer, optional) - Results offset (default: 0)
- `status` (string, optional) - Filter by status

**Response:**
```json
{
  "success": true,
  "data": {
    "conversations": [
      {
        "id": 123,
        "audio_url": "https://example.com/audio.wav",
        "status": "completed",
        "duration_seconds": 300.5,
        "created_at": "2025-09-07T12:00:00Z",
        "completed_at": "2025-09-07T12:05:00Z",
        "webhook_url": "https://your-server.com/webhook",
        "webhook_sent": true
      }
    ],
    "total_count": 1,
    "limit": 50,
    "offset": 0
  }
}
```

### 10. Get Conversation Details

**GET** `/api/conversation/{conversation_id}`

Get complete conversation details and analysis results.

**Response:**
```json
{
  "success": true,
  "data": {
    "conversation": {
      "id": 123,
      "audio_url": "https://example.com/audio.wav",
      "status": "completed",
      "duration_seconds": 300.5,
      "created_at": "2025-09-07T12:00:00Z",
      "completed_at": "2025-09-07T12:05:00Z"
    },
    "transcription": {
      "text": "Full conversation transcript...",
      "speakers": [
        {
          "speaker_id": "SPEAKER_00",
          "role": "operator",
          "segments": [
            {
              "start": 0.0,
              "end": 5.2,
              "text": "Hello, how can I help you today?"
            }
          ]
        }
      ]
    },
    "analysis_results": {
      "dialog_analysis": { /* ... */ },
      "pause_analysis": { /* ... */ },
      "sentiment_analysis": { /* ... */ }
    }
  }
}
```

### 11. Get Transcription Only

**GET** `/api/transcription/{conversation_id}`

Get only the transcription results.

**Response:**
```json
{
  "success": true,
  "data": {
    "conversation_id": 123,
    "transcription_text": "Full transcript text...",
    "whisperx_result": {
      "segments": [ /* detailed WhisperX segments */ ],
      "speakers": [ /* speaker diarization */ ]
    }
  }
}
```

---

## Webhook Integration

### 12. Test Webhook Endpoint

**POST** `/api/test-webhook`

Test if a webhook endpoint is reachable.

**Request Body:**
```json
{
  "webhook_url": "https://your-server.com/webhook"
}
```

**Response:**
```json
{
  "success": true,
  "data": {
    "message": "Webhook endpoint доступен и отвечает",
    "webhook_url": "https://your-server.com/webhook",
    "test_result": {
      "success": true,
      "status_code": 200,
      "response_body": "{\"success\": true}",
      "response_time_ms": 150
    }
  }
}
```

### 13. Setup Auto Webhook

**POST** `/api/auto-webhook/{conversation_id}`

Configure automatic webhook sending on completion.

**Request Body:**
```json
{
  "webhook_url": "https://your-server.com/webhook"
}
```

**Response:**
```json
{
  "success": true,
  "data": {
    "message": "Автоматический webhook настроен",
    "conversation_id": 123,
    "webhook_url": "https://your-server.com/webhook",
    "will_trigger_on_completion": true
  }
}
```

### 14. Manual Webhook Trigger

**POST** `/api/process-complete/{conversation_id}`

Manually trigger completion webhook.

**Request Body:**
```json
{
  "webhook_url": "https://your-server.com/webhook", // optional override
  "include_full_results": true
}
```

**Response:**
```json
{
  "success": true,
  "data": {
    "message": "Webhook отправляется",
    "conversation_id": 123,
    "webhook_url": "https://your-server.com/webhook",
    "status": "webhook_sending"
  },
  "metadata": {
    "estimated_delivery_time": "30 секунд",
    "max_retries": 3,
    "includes_full_results": true
  }
}
```

### 15. Get Webhook Status

**GET** `/api/webhook-status/{conversation_id}`

Check webhook configuration and delivery status.

**Response:**
```json
{
  "success": true,
  "data": {
    "conversation_id": 123,
    "webhook_configured": true,
    "webhook_url": "https://your-server.com/webhook",
    "webhook_sent": true,
    "processing_completed": true,
    "can_send_webhook": false
  }
}
```

---

## Web Interface

### 16. Main Interface

**GET** `/`

Serves the main web interface for conversation processing.

### 17. Conversation View

**GET** `/conversation/{conversation_id}`

View detailed conversation results in web interface.

---

## Webhook Payload Format

When webhooks are triggered, NextContact sends a POST request with this payload:

```json
{
  "event_type": "conversation_completed",
  "timestamp": "2025-09-07T12:05:00Z",
  "conversation": {
    "id": 123,
    "audio_url": "https://example.com/audio.wav",
    "status": "completed",
    "created_at": "2025-09-07T12:00:00Z",
    "completed_at": "2025-09-07T12:05:00Z"
  },
  "processing_summary": {
    "transcription_available": true,
    "analysis_available": true,
    "total_duration_seconds": 300.5,
    "processing_completed_at": "2025-09-07T12:05:00Z"
  },
  "analysis_results": {
    "dialog": {
      "available": true,
      "summary": { /* brief summary */ },
      "roles_identified": 2
    },
    "pauses": {
      "available": true,
      "total_pauses": 15,
      "long_pauses_count": 3,
      "hold_periods_count": 1
    },
    "sentiment": {
      "available": true,
      "overall_sentiment": "neutral",
      "triggers_detected": 2,
      "critical_moments": 1,
      "requires_attention": false
    }
  },
  "api_endpoints": {
    "conversation_details": "/api/conversation/123",
    "conversation_status": "/api/status/123",
    "full_results_web": "/conversation/123"
  },
  "service_info": {
    "service_name": "NextContact",
    "version": "1.0.0",
    "webhook_version": "1.0"
  },
  "full_analysis_results": { /* complete analysis data */ },
  "transcription_text": "Full conversation transcript..."
}
```

### Webhook Headers

NextContact includes these headers with webhook requests:

```
Content-Type: application/json
User-Agent: NextContact-Webhook/1.0
X-NextContact-Event: conversation_completed
X-NextContact-Conversation-Id: 123
X-NextContact-Timestamp: 2025-09-07T12:05:00Z
```

---

## Error Handling

### Common Error Responses

**400 Bad Request:**
```json
{
  "success": false,
  "error": "Invalid audio URL provided"
}
```

**404 Not Found:**
```json
{
  "success": false,
  "error": "Conversation not found"
}
```

**422 Validation Error:**
```json
{
  "success": false,
  "error": "Validation error",
  "details": [
    {
      "field": "audio_url",
      "message": "Invalid URL format"
    }
  ]
}
```

**500 Internal Server Error:**
```json
{
  "success": false,
  "error": "Internal processing error",
  "metadata": {
    "error_id": "uuid-error-id",
    "timestamp": "2025-09-07T12:00:00Z"
  }
}
```

---

## Rate Limits

Current implementation does not enforce rate limits. For production:
- Recommended: 100 requests/minute per IP
- File uploads: 10 uploads/hour per IP
- Webhook delivery: 3 retries with exponential backoff

---

## External Dependencies

### WhisperX Integration
- **Endpoint:** `http://127.0.0.1:7700/transcribe`
- **Timeout:** 1000 seconds
- **Format:** Multipart form upload

### LLM Integration  
- **Endpoint:** `http://mr-gpu00.market.local:7870/api/v1/generate`
- **Timeout:** 10000 seconds
- **Format:** JSON with dialog array

---

## Development and Testing

### Test Audio URLs
For testing, use these sample audio files:
- `https://www.soundjay.com/misc/sounds/bell-ringing-05.wav`
- `https://www2.cs.uic.edu/~i101/SoundFiles/BabyElephantWalk60.wav`

### Testing Tools
- **Integration Tests:** `python test_integration.py`
- **Webhook Tests:** `python test_webhook.py`
- **Performance Monitoring:** Available via `/api/metrics` (when monitoring enabled)

---

## Configuration

Key configuration parameters (environment variables):

```bash
# Database
DATABASE_URL="postgresql+asyncpg://user:pass@localhost/nextcontact"

# External Services  
WHISPERX_API_URL="http://127.0.0.1:7700"
LLM_API_URL="http://mr-gpu00.market.local:7870"

# Application
APP_NAME="NextContact"
DEBUG=false
LOG_LEVEL="INFO"

# File Storage
UPLOAD_DIR="/path/to/uploads"
MAX_FILE_SIZE_MB=100
```

---

## Support

For technical support and issues:
- Check logs for detailed error information
- Use integration tests to verify functionality
- Monitor system resources during processing
- Ensure external services (WhisperX, LLM) are accessible

---

**Last Updated:** September 7, 2025  
**API Version:** 1.0.0