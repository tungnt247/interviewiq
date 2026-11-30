<script setup lang="ts">
import { ref } from 'vue'
import { IonContent, IonHeader, IonPage, IonTitle, IonToolbar, onIonViewWillEnter } from '@ionic/vue'
import { useI18n } from 'vue-i18n'
import PlanScreen from '@iq/core/screens/PlanScreen.vue'

const { t } = useI18n()
const key = ref(0)
onIonViewWillEnter(() => { key.value++ })
</script>

<template>
  <IonPage>
    <IonHeader><IonToolbar><IonTitle>{{ t('plan.title') }}</IonTitle></IonToolbar></IonHeader>
    <IonContent><PlanScreen :key="key" /></IonContent>
  </IonPage>
</template>
