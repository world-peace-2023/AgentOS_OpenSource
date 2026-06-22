<template>
  <RouterView />
</template>

<script setup>
import { RouterView } from "vue-router";
</script>

<style>
#app {
  min-height: 100vh;
  background: var(--app-bg);
  color: var(--app-text);
}
</style>
