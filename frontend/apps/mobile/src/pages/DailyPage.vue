<script setup lang="ts">
import { ref } from 'vue'
import { IonContent, IonHeader, IonPage, IonTitle, IonToolbar, onIonViewWillEnter } from '@ionic/vue'
import { useI18n } from 'vue-i18n'
import PracticeHubScreen from '@iq/core/screens/ai/PracticeHubScreen.vue'

const { t } = useI18n()
const key = ref(0)
onIonViewWillEnter(() => { key.value++ }) // streak / reviews due change after a drill
</script>

<template>
  <IonPage>
    <IonHeader><IonToolbar><IonTitle>{{ t('ai.nav.hub') }}</IonTitle></IonToolbar></IonHeader>
    <IonContent><PracticeHubScreen :key="key" /></IonContent>
  </IonPage>
</template>
