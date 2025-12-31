# design.mf — SKYolo (RSS → Paper → Voice Chat) v0.1
# Status date: 2025-12-31 (Asia/Kolkata)
#
# Purpose
# - A dead-simple learning tool that:
#   1) pulls an RSS feed of astronomy/astrophysics papers (Nature)
#   2) displays title-only list in a web UI
#   3) indicates whether FULL TEXT is accessible vs ABSTRACT-only
#   4) on click, starts a live voice conversation with ChatGPT about that paper
#   5) shows a text transcript on screen
#
# Key constraints
# - Usable from day 1 (minimal UX, minimal infra)
# - 2 services: frontend + backend
# - Shared-secret login (3 users), single password checked by backend against .env
# - API key never in frontend; backend reads OPENAI_API_KEY from .env
# - Deployable with Docker Compose
# - HTTPS termination with Caddy (simplest; no load balancing)

app:
  name: skyolo
  description: >
    RSS-driven paper browser + voice conversation companion for astronomy/astrophysics papers.
    Titles are listed from RSS; clicking a paper launches a voice conversation about that paper.
    If only abstract is accessible, use abstract as context. If full text is accessible, prefer full text.

architecture:
  components:
    frontend:
      tech: [Vue3, Vite]
      responsibilities:
        - Login screen (single password)
        - Feed list (title only)
        - Badge styling: FULL vs ABSTRACT
        - Paper view:
          - show abstract
          - start/stop voice session
          - show transcript panel
          - "Generate summary" button (on-demand; not during feed refresh)
      api_usage:
        - Uses cookie-based auth (httpOnly cookie set by backend)
        - Calls backend via /api/*
      voice_client:
        protocol: WebRTC in-browser
        flow:
          - Create RTCPeerConnection (with STUN servers configured)
          - Get microphone track and add to peer connection
          - Create data channel "oai-events" for receiving events/transcripts
          - Create SDP offer, wait for ICE gathering complete
          - Verify SDP contains candidates (a=candidate:)
          - POST SDP offer string to backend endpoint /api/realtime/call
          - Receive SDP answer string, setRemoteDescription(answer)
          - After DC open, send initial paper context as a message/event
      transcript_ui:
        - Shows rolling text messages from data channel
        - Expected to evolve once event schema is finalized

    backend:
      tech: [Python, FastAPI, Uvicorn]
      responsibilities:
        - Login validation against APP_PASSWORD in .env
        - Session cookie issuance (shared-secret gating)
        - RSS refresh job every 12 hours (configurable)
        - Paper HTML fetch + extraction:
          - Determine abstract and attempt full text extraction
          - Mark each paper as access=full if full text length passes threshold else abstract
        - Caching:
          - Writes feed_cache.json and per-paper JSON in shared volume (/shared)
        - Paper retrieval APIs for frontend
        - On-demand summarization endpoint (calls OpenAI via Responses API)
        - Realtime WebRTC call bridging:
          - Receives SDP offer from frontend
          - Calls OpenAI Realtime /v1/realtime/calls to obtain SDP answer
          - Returns SDP answer to browser
      storage:
        shared_dir: /shared
        files:
          - /shared/feed_cache.json
          - /shared/papers/{paper_id}.json

    reverse_proxy:
      tech: [Caddy 2]
      responsibilities:
        - HTTPS termination (Let’s Encrypt for real domains)
        - Reverse proxy routing:
          - /api/* → backend:8000
          - everything else → frontend:80
      current_caddyfile:
        - Minimal route-based config to avoid TLS matcher errors

deployment:
  mode: docker_compose
  services:
    - frontend
    - backend
    - caddy
  environment:
    .env:
      - APP_PASSWORD
      - OPENAI_API_KEY
      - DOMAIN
      - ACME_EMAIL
      - LOCAL_CERTS (optional, for localhost TLS; currently not used)
  config_file:
    path: config/app_config.yaml
    purpose: all user-editable params consolidated here; restart required after edits
    includes:
      - feed_url
      - refresh_hours
      - extraction thresholds
      - realtime model + voice + system prompt
      - summary model + prompt + max chars
      - storage root

data_flow:
  rss_refresh_cycle:
    schedule: every 12h
    steps:
      - fetch RSS feed URL
      - take top N entries (currently 50)
      - for each entry:
        - compute stable paper_id hash from URL
        - if cached exists: reuse access flag and metadata
        - else:
          - fetch HTML of entry URL
          - extract abstract via selectors/meta
          - attempt full-text extraction using readability-lxml
          - if fulltext length >= min_fulltext_chars => access=full
          - else access=abstract (store abstract if available)
        - write /shared/papers/{id}.json
      - write /shared/feed_cache.json (title-only list + access)
    summary_policy:
      - DO NOT compute summaries during refresh
      - Summaries computed only on user request (/api/paper/{id}/summary)

  user_session_flow:
    - User visits UI
    - User logs in with shared password
    - Backend checks against APP_PASSWORD in .env
    - Backend sets cookie "skyolo_session" (httpOnly)
    - Frontend uses credentials: include for all requests

  paper_voice_flow:
    - User opens paper page
    - Frontend fetches /api/paper/{id} and /api/paper/{id}/content
    - Frontend builds context snippet:
      - If fulltext exists: include FULL TEXT (preferred)
      - Else include ABSTRACT/SNIPPET
    - Frontend starts voice:
      - Creates WebRTC offer, waits for ICE completion
      - Confirms SDP contains candidates
      - POST SDP offer to backend /api/realtime/call
    - Backend forwards SDP to OpenAI Realtime /v1/realtime/calls
    - OpenAI returns SDP answer
    - Backend returns SDP answer to frontend
    - Frontend sets remote description, audio plays
    - Frontend sends paper context into conversation over data channel

ui_requirements:
  feed_list:
    - title-only rows
    - badge indicates:
      - FULL (green-ish)
      - ABSTRACT (yellow-ish)
    - no published date/journal section shown
  paper_view:
    - show abstract
    - start/stop voice buttons
    - transcript panel visible
    - generate summary button (on-demand)
    - link to paper URL

current_state:
  working:
    - Docker Compose builds and runs
    - Vue app builds after adding frontend/index.html
    - Caddy routing works with minimal config (no local TLS matcher)
    - Backend starts and serves /api/login /api/me /api/feed etc.
    - RSS caching logic writes to /shared
    - SDP generation in browser works and is non-empty
    - SDP includes ICE candidates after adding STUN servers
    - Debug endpoint confirms backend receives SDP correctly

  failing:
    - OpenAI Realtime call bridging is not yet successful.
    - The POST /api/realtime/call fails when backend attempts to call:
      - https://api.openai.com/v1/realtime/calls
    - Symptoms observed over iterations:
      - "Invalid multipart form, field \"sdp\" is required but not found"
      - "Failed to parse offer: EOF"
    - Current browser-side SDP debug (latest):
      sdp_debug:
        len: 3519
        head: "v=0\\r\\no=- ... \\r\\na=group:BUNDLE 0 1\\r\\na=extmap-allow-mixed\\r\\na=msid-semantic: "
        tail: "...\\r\\na=mid:1\\r\\na=sctp-port:5000\\r\\na=max-message-size:262144\\r\\n"
      console:
        - offer sdp length: 3519
        - has candidates: true

error_context:
  - The SDP offer is valid-looking and includes ICE candidates (a=candidate present).
  - The failure likely lies in how the backend encodes multipart/form-data
    for OpenAI's unified interface endpoint /v1/realtime/calls.
  - Desired fix direction:
    - Ensure outgoing request is multipart/form-data with correct boundary
    - Avoid manually setting Content-Type
    - Prefer httpx build_request + inspect Content-Type includes "boundary="
    - Disable proxy env vars during request (trust_env=False)
    - Match curl semantics: -F "sdp=<offer.sdp;type=application/sdp"
      and -F 'session=...;type=application/json'
  - Additional debug already implemented/used:
    - /api/debug/sdp endpoint returning {len, head, tail} for SDP payload
    - Frontend console logging length and candidate presence

config_notes:
  - All adjustable params live in config/app_config.yaml
  - After editing config/app_config.yaml, restart backend container
  - Secrets live in .env only (APP_PASSWORD, OPENAI_API_KEY)

known_fixes_applied:
  - Vite build fix: add frontend/index.html at frontend root
  - Caddy fix: removed incorrect tls matcher usage causing "@localcerts" file error
  - Backend fix: readability-lxml dependency required lxml_html_clean:
    - add lxml_html_clean to requirements
  - Auth routing fix: frontend API base set to "/api"
  - WebRTC fix: added STUN servers and ICE completion wait
  - Candidate check: confirm SDP contains "a=candidate:"

next_steps:
  - Stabilize OpenAI Realtime call:
    - Implement outbound request sanity:
      - verify Content-Type has multipart boundary before sending
      - log Content-Type and request size
    - Use trust_env=False to avoid proxy interference
    - Keep sdp and session as multipart fields in the exact expected form
  - Once realtime is working:
    - Tighten transcript parsing based on actual Realtime datachannel events
    - Add "Reset conversation" button
    - Add push-to-talk fallback if needed
    - Limit fulltext length sent as context (clip for performance)

