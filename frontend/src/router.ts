import { createRouter, createWebHistory } from "vue-router";
import LoginView from "./views/LoginView.vue";
import FeedView from "./views/FeedView.vue";
import PaperView from "./views/PaperView.vue";
import { api } from "./api";

export const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: "/login", component: LoginView },
    { path: "/", component: FeedView },
    { path: "/paper/:id", component: PaperView, props: true },
  ],
});

router.beforeEach(async (to) => {
  if (to.path === "/login") return true;
  try {
    await api.me();
    return true;
  } catch {
    return "/login";
  }
});

