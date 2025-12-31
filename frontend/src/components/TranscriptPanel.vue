<script setup lang="ts">
defineProps<{
  lines: string[];
}>();
</script>

<template>
  <div class="card" style="height: 260px; overflow: auto; white-space: pre-wrap;">
    <div style="font-weight: 600; margin-bottom: 8px;">Transcript</div>
    <div v-if="lines.length === 0" style="color:#666;">
      (Waiting for audio...)
    </div>
    <div v-for="(l, idx) in lines" :key="idx" style="margin-bottom: 8px;">
      {{ l }}
    </div>
  </div>
</template>

