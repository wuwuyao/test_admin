<template>
  <router-link h-60 f-c-c to="/">
    <img src="/logo.svg" alt="logo" width="100" height="70" />
  </router-link>
</template>

<script setup>
import { useAppStore } from '@/store'
const title = import.meta.env.VITE_TITLE

const appStore = useAppStore()
</script>
