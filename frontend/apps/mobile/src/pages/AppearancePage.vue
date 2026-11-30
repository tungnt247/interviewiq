<script setup lang="ts">
import { IonBackButton, IonButtons, IonContent, IonHeader, IonPage, IonTitle, IonToolbar } from '@ionic/vue'
import { useI18n } from 'vue-i18n'
import AppearanceScreen from '@iq/core/screens/AppearanceScreen.vue'

const { t } = useI18n()
</script>

<template>
  <IonPage>
    <IonHeader>
      <IonToolbar>
        <IonButtons slot="start"><IonBackButton default-href="/tabs/profile" :text="t('common.back')" /></IonButtons>
        <IonTitle>{{ t('appearance.title') }}</IonTitle>
      </IonToolbar>
    </IonHeader>
    <IonContent><AppearanceScreen /></IonContent>
  </IonPage>
</template>
