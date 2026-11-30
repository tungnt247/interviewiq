<script setup lang="ts">
import { useRoute, useRouter } from 'vue-router'
import LoginScreen from '@iq/core/screens/LoginScreen.vue'

const route = useRoute()
const router = useRouter()
const done = () => router.replace(typeof route.query.next === 'string' ? route.query.next : '/')
</script>

<template><LoginScreen @done="done" /></template>
