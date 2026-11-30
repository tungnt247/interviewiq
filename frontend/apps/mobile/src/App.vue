<script setup lang="ts">
import { watch } from 'vue'
import { IonApp, IonRouterOutlet } from '@ionic/vue'
import { useI18n } from 'vue-i18n'
import { platform } from '@iq/core/platform'

const { locale } = useI18n()
watch(locale, (l) => void platform().storage.set('iq.locale', l))
</script>

<template>
  <IonApp class="iq">
    <IonRouterOutlet />
  </IonApp>
</template>
