<script setup lang="ts">
// Generic stacked page for the AI tools: Ionic chrome (header + back) around a shared core
// screen chosen by the route (meta.screen / meta.title), so each tool needs no page file.
import { computed, defineAsyncComponent, ref, type Component } from 'vue'
import { useRoute } from 'vue-router'
import { IonBackButton, IonButtons, IonContent, IonHeader, IonPage, IonTitle, IonToolbar, onIonViewWillEnter } from '@ionic/vue'
import { useI18n } from 'vue-i18n'

const props = defineProps<{ id?: string }>()
const route = useRoute()
const { t } = useI18n()
const screen = defineAsyncComponent(route.meta.screen as () => Promise<Component>)
const title = computed(() => t(String(route.meta.title)))
const key = ref(0)
onIonViewWillEnter(() => { if (route.meta.refresh) key.value++ })
</script>

<template>
  <IonPage>
    <IonHeader>
      <IonToolbar>
        <IonButtons slot="start"><IonBackButton default-href="/tabs/daily" :text="t('common.back')" /></IonButtons>
        <IonTitle>{{ title }}</IonTitle>
      </IonToolbar>
    </IonHeader>
    <IonContent><component :is="screen" :key="key" v-bind="props.id ? { id: props.id } : {}" /></IonContent>
  </IonPage>
</template>
