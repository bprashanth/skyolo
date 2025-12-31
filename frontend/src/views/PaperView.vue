<script setup lang="ts">
import { onMounted, ref } from "vue";
import { api } from "../api";
import TranscriptPanel from "../components/TranscriptPanel.vue";

const props = defineProps<{ id: string }>();

const paper = ref<any | null>(null);
const content = ref<any | null>(null);
const summary = ref<string>("");
const err = ref<string | null>(null);

const pc = ref<RTCPeerConnection | null>(null);
const transcript = ref<string[]>([]);
const connected = ref(false);

async function load() {
  err.value = null;
  paper.value = await api.paper(props.id);
  content.value = await api.paperContent(props.id);
}

async function createOfferWithIce(peer: RTCPeerConnection): Promise<string> {
  const offer = await peer.createOffer();
  await peer.setLocalDescription(offer);

  if (peer.iceGatheringState !== "complete") {
    await new Promise<void>((resolve) => {
      const check = () => {
        if (peer.iceGatheringState === "complete") {
          peer.removeEventListener("icegatheringstatechange", check);
          resolve();
        }
      };
      peer.addEventListener("icegatheringstatechange", check);
      check();
    });
  }

  const sdp = peer.localDescription?.sdp || "";

  // HARD REQUIREMENT for OpenAI unified interface: candidates must be in SDP
  // (no trickle ICE).
  if (!sdp.includes("a=candidate:")) {
    console.warn("SDP has no ICE candidates. len=", sdp.length);
    console.warn("SDP head:", sdp.slice(0, 200));
    console.warn("SDP tail:", sdp.slice(-200));
    throw new Error("No ICE candidates in SDP (cannot start realtime call).");
  }

  return sdp;
}


function buildContextSnippet(): string {
  if (!content.value) return "";
  const title = content.value.title;
  const url = content.value.url;
  const abs = (content.value.abstract || "").trim();
  const full = (content.value.fulltext || "").trim();

  // Keep context concise; the realtime model will have system instructions from backend.
  if (full) {
    return `PAPER TITLE: ${title}\nURL: ${url}\n\nFULL TEXT:\n${full}`;
  }
  return `PAPER TITLE: ${title}\nURL: ${url}\n\nABSTRACT/SNIPPET:\n${abs}`;
}

async function startVoice() {
  if (connected.value) return;
  err.value = null;

  try {
    const peer = new RTCPeerConnection({
      iceServers: [
        { urls: "stun:stun.l.google.com:19302" },
        { urls: "stun:global.stun.twilio.com:3478" }
      ],
    });

    pc.value = peer;

    // remote audio
    const audioEl = document.createElement("audio");
    audioEl.autoplay = true;
    peer.ontrack = (e) => {
      audioEl.srcObject = e.streams[0];
    };

    // mic
    const ms = await navigator.mediaDevices.getUserMedia({ audio: true });
    peer.addTrack(ms.getTracks()[0]);

    // data channel for events
    const dc = peer.createDataChannel("oai-events");
    dc.onmessage = (ev) => {
      try {
        const msg = JSON.parse(ev.data);

        // a few common server events include transcript or messages
        // We'll just show anything readable.
        if (msg?.type?.includes("transcript") && msg?.transcript) {
          transcript.value.push(`(transcript) ${msg.transcript}`);
        } else if (msg?.type && msg?.text) {
          transcript.value.push(`${msg.type}: ${msg.text}`);
        } else {
          // debug-ish but still useful
          if (msg?.type) transcript.value.push(`[${msg.type}]`);
        }
      } catch {
        // ignore
      }
    };
    const offerSdp = await createOfferWithIce(peer);
    if (!offerSdp.trim()) {
        throw new Error("Empty SDP offer");
    }
    const dbg = await api.debugSdp(offerSdp);
    console.log("SDP debug:", dbg);

    console.log("offer sdp length", offerSdp.length);
    console.log("has candidates", offerSdp.includes("a=candidate:"));

    const answerSdp = await api.realtimeCall(offerSdp);

    await peer.setRemoteDescription({ type: "answer", sdp: answerSdp });

    // Send paper context as an initial message event via data channel
    dc.onopen = () => {
      const ctx = buildContextSnippet();

      // Realtime event schema can evolve; this "input_text" pattern is commonly used.
      // If you want deeper tool/function calling later, we’ll tighten this.
      dc.send(
        JSON.stringify({
          type: "input_text",
          text: `Here is the paper context. Use it for the conversation:\n\n${ctx}`,
        })
      );

      transcript.value.push("(system) Sent paper context to voice session.");
    };

    connected.value = true;
  } catch (e: any) {
    err.value = "Failed to start voice session (mic permission / WebRTC / server error).";
  }
}

async function stopVoice() {
  if (pc.value) {
    pc.value.close();
    pc.value = null;
  }
  connected.value = false;
}

async function genSummary() {
  err.value = null;
  summary.value = "";
  try {
    const r = await api.paperSummary(props.id);
    summary.value = r.summary || "";
  } catch {
    err.value = "Failed to generate summary.";
  }
}

onMounted(load);
</script>

<template>
  <div v-if="paper" class="card">
    <div class="row" style="gap: 16px; align-items: flex-start;">
      <div style="flex: 1;">
        <div style="font-weight: 700; font-size: 18px; line-height: 1.25;">
          {{ paper.title }}
        </div>
        <div style="margin-top: 6px; color: #666;">
          Access: <b>{{ paper.access === "full" ? "FULL TEXT" : "ABSTRACT ONLY" }}</b>
        </div>
        <div style="margin-top: 6px;">
          <a :href="paper.url" target="_blank" rel="noreferrer" style="text-decoration: underline;">
            Open source page
          </a>
        </div>

        <div style="height: 12px;"></div>

        <div class="row">
          <button class="btn primary" @click="startVoice" :disabled="connected">
            {{ connected ? "Voice running" : "Start voice chat" }}
          </button>
          <button class="btn" @click="stopVoice" :disabled="!connected">Stop</button>
          <button class="btn" @click="genSummary">Generate summary</button>
        </div>

        <div v-if="err" style="margin-top: 10px; color:#b00020;">{{ err }}</div>

        <div v-if="summary" class="card" style="margin-top: 12px; white-space: pre-wrap;">
          <div style="font-weight: 600; margin-bottom: 8px;">Summary</div>
          {{ summary }}
        </div>
      </div>

      <div style="width: 360px;">
        <TranscriptPanel :lines="transcript" />
      </div>
    </div>

    <div class="card" style="margin-top: 12px; white-space: pre-wrap;">
      <div style="font-weight: 600; margin-bottom: 8px;">
        {{ paper.access === "full" ? "Abstract (plus full text used for context)" : "Abstract/snippet" }}
      </div>
      {{ paper.abstract }}
    </div>
  </div>

  <div v-else class="card">Loading...</div>
</template>

