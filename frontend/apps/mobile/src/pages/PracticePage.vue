<script setup lang="ts">
import { ref } from 'vue'
import { IonContent, IonHeader, IonPage, IonTitle, IonToolbar, onIonViewWillEnter } from '@ionic/vue'
import { useI18n } from 'vue-i18n'
import PrepWizardScreen from '@iq/core/screens/PrepWizardScreen.vue'

const { t } = useI18n()
// Re-mount the wizard each time the tab is entered → a fresh session every time.
const key = ref(0)
onIonViewWillEnter(() => { key.value++ })
</script>

<template>
  <IonPage>
    <IonHeader><IonToolbar><IonTitle>{{ t('prep.title') }}</IonTitle></IonToolbar></IonHeader>
    <IonContent><PrepWizardScreen :key="key" /></IonContent>
  </IonPage>
</template>
