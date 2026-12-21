# Together AI: Audio

Text-to-speech (REST, streaming, realtime WebSocket, browser WebRTC) and
speech-to-text (transcription, translation, diarization, timestamps, realtime
WebSocket or WebRTC). Serverless TTS includes `hexgrad/Kokoro-82M`,
`cartesia/sonic-3`, and `canopylabs/orpheus-3b-0.1-ft`; STT includes
`openai/whisper-large-v3` and `nvidia/parakeet-tdt-0.6b-v3`.

## Workflow

1. Decide TTS or STT, then the transport: REST for files, streaming HTTP for
   low latency, WebSocket for server/file/telephony streams, WebRTC for
   browser or mobile mic/playback.
2. Pick the model and response format.
3. Start from the matching script (WebSocket) or the WebRTC sections in the
   references (browser).
4. For Python STT uploads, open the file in binary mode and pass the handle, not a path string.

## Rules

- TTS: `client.audio.speech.create()` returns a `BinaryAPIResponse`; save it with
  `response.write_to_file(path)` (that object has no `stream_to_file`). The docs' alternative,
  `with client.audio.speech.with_streaming_response.create(...) as r: r.stream_to_file(path)`,
  also works.
- Streaming TTS needs `stream=True` and `response_format="raw"` (with a `response_encoding` such
  as `"pcm_s16le"`). It yields `AudioSpeechStreamChunk` objects of type
  `conversation.item.audio_output.delta`; decode audio with `base64.b64decode(chunk.delta)`.
- STT: `client.audio.transcriptions.create()` and `client.audio.translations.create()`. Limits:
  80 MB direct upload, 1 GB by URL, 4 hours of audio per request. Pass a public HTTPS URL as
  `file=` for big files; split audio longer than 4 hours.
- Realtime WebSocket endpoints expect a specific PCM format; confirm sample rate and encoding
  before streaming bytes.
- **WebRTC is browser-only signaling over HTTP, not the SDK.** Mint a short-lived client secret
  on your server with `POST /v1/realtime/client_secrets` (`session.model` required; secret lasts
  65 seconds). The browser posts an SDP offer to `POST /v1/realtime/calls` with
  `Authorization: Bearer <CLIENT_SECRET>`, `Content-Type: application/sdp`, and
  `X-Together-Model`. TTS also requires `X-Together-Intent: tts` and `X-Together-Voice`. Prefer
  `WebRTC-Trickle: 1` with `Accept: application/x-ndjson`.
- **WebRTC connection hard rules:** configure a STUN server; create the `oai-events` data channel
  before the offer; wait for a public IPv4 `srflx`/`relay` ICE candidate (or 3s) before sending
  the offer. TTS also needs a `recvonly` audio transceiver and a user-gesture start (handle
  blocked `audio.play()`). One call is transcription-only or TTS-only; a voice agent opens two.
- Diarization and word timestamps change the response shape; parse the verbose output explicitly.
- For a voice agent, test the configuration you ship end to end (STT, model, TTS) with its real
  defaults, not with a test-only override.

## Open next

| File | Lines | Contains | Open when |
|---|---|---|---|
| [scripts/audio/tts_generate.py](scripts/audio/tts_generate.py) (.ts) | 267 | REST and streaming TTS, voices, formats | generating speech |
| [scripts/audio/tts_websocket.py](scripts/audio/tts_websocket.py) | 137 | realtime TTS over WebSocket | live or conversational speech from a server |
| [scripts/audio/stt_transcribe.py](scripts/audio/stt_transcribe.py) (.ts) | 221 | transcription, translation, diarization, timestamps | transcribing files |
| [scripts/audio/stt_realtime.py](scripts/audio/stt_realtime.py) | 125 | realtime STT over WebSocket | live captions or voice input from a server |
| [references/audio/tts-models.md](references/audio/tts-models.md) | 295 | TTS models, REST/streaming/WebSocket, WebRTC protocol, voice lists | choosing a voice, TTS parameter, or browser WebRTC TTS |
| [references/audio/stt-models.md](references/audio/stt-models.md) | 372 | STT models, input formats, limits, WebSocket and WebRTC realtime, errors | an STT parameter, limit, error, or browser WebRTC transcription |

## Docs

- [Text-to-Speech](https://docs.together.ai/docs/inference/text-to-speech/overview)
- [Speech-to-Text](https://docs.together.ai/docs/inference/transcription/overview)
- [Transcribe over WebRTC](https://docs.together.ai/docs/inference/transcription/webrtc)
- [TTS over WebRTC](https://docs.together.ai/docs/inference/text-to-speech/webrtc)
- [TTS REST API](https://docs.together.ai/reference/audio-speech)
- [TTS WebSocket API](https://docs.together.ai/reference/audio-speech-websocket)
- [Audio Transcriptions API](https://docs.together.ai/reference/audio-transcriptions)
- [Audio Translations API](https://docs.together.ai/reference/audio-translations)
- [Realtime Audio Transcriptions API](https://docs.together.ai/reference/audio-transcriptions-realtime)
