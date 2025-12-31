<script setup lang="ts">
import { onMounted, ref } from "vue";
import { api } from "../api";
import { useRouter } from "vue-router";

const router = useRouter();
const items = ref<any[]>([]);
const err = ref<string | null>(null);

async function load() {
  err.value = null;
  try {
    const data = await api.feed();
    items.value = data.items || [];
  } catch (e: any) {
    err.value = "Failed to load feed.";
  }
}

onMounted(load);
</script>

<template>
  <div class="card">
    <div class="row" style="margin-bottom: 12px;">
      <div style="font-weight: 600;">Astronomy & Astrophysics (Nature RSS)</div>
      <button class="btn" @click="load">Refresh</button>
    </div>

    <div v-if="err" style="color:#b00020;">{{ err }}</div>

    <div v-for="it in items" :key="it.id" class="card" style="margin-bottom: 10px; cursor: pointer;"
         @click="router.push(`/paper/${it.id}`)">
      <div class="row">
        <div style="font-weight: 600; line-height: 1.25;">{{ it.title }}</div>
        <div class="badge" :class="it.access === 'full' ? 'full' : 'abstract'">
          {{ it.access === 'full' ? 'FULL' : 'ABSTRACT' }}
        </div>
      </div>
    </div>
  </div>
</template>

