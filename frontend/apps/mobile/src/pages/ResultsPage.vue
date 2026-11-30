<script setup lang="ts">
import { IonBackButton, IonButtons, IonContent, IonHeader, IonPage, IonTitle, IonToolbar } from '@ionic/vue'
import { useI18n } from 'vue-i18n'
import ResultsScreen from '@iq/core/screens/ResultsScreen.vue'

defineProps<{ id: string }>()
const { t } = useI18n()
</script>

<template>
  <IonPage>
    <IonHeader>
      <IonToolbar>
        <IonButtons slot="start"><IonBackButton default-href="/tabs/home" :text="t('common.back')" /></IonButtons>
        <IonTitle>{{ t('results.title') }}</IonTitle>
      </IonToolbar>
    </IonHeader>
    <IonContent><ResultsScreen :id="id" /></IonContent>
  </IonPage>
</template>
