<script setup lang="ts">
import { ref } from "vue";
import { useRouter } from "vue-router";
import { api } from "../api";

const router = useRouter();
const password = ref("");
const err = ref<string | null>(null);
const loading = ref(false);

async function onLogin() {
  err.value = null;
  loading.value = true;
  try {
    await api.login(password.value);
    router.push("/");
  } catch (e: any) {
    err.value = "Wrong password or server error.";
  } finally {
    loading.value = false;
  }
}
</script>

<template>
  <div class="card" style="max-width: 420px;">
    <div style="margin-bottom: 10px; font-weight: 600;">Login</div>
    <input class="input" type="password" v-model="password" placeholder="Shared password" />
    <div style="height: 10px;"></div>
    <button class="btn primary" :disabled="loading" @click="onLogin">
      {{ loading ? "Logging in..." : "Login" }}
    </button>
    <div v-if="err" style="margin-top: 10px; color: #b00020;">{{ err }}</div>
  </div>
</template>

