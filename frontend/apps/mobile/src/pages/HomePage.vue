<script setup lang="ts">
import { IonContent, IonHeader, IonPage, IonRefresher, IonRefresherContent, IonTitle, IonToolbar, onIonViewWillEnter } from '@ionic/vue'
import { useI18n } from 'vue-i18n'
import DashboardScreen from '@iq/core/screens/DashboardScreen.vue'
import { useHistoryStore } from '@iq/core/stores/history'

const { t } = useI18n()
const history = useHistoryStore()
// Tabs stay mounted: refresh when coming back (e.g. after finishing an interview).
onIonViewWillEnter(() => void history.refresh())
async function refresh(e: CustomEvent) { await history.refresh(); (e.target as HTMLIonRefresherElement).complete() }
</script>

<template>
  <IonPage>
    <IonHeader><IonToolbar><IonTitle>{{ t('app.name') }}</IonTitle></IonToolbar></IonHeader>
    <IonContent>
      <IonRefresher slot="fixed" @ionRefresh="refresh"><IonRefresherContent /></IonRefresher>
      <DashboardScreen />
    </IonContent>
  </IonPage>
</template>
