<script setup lang="ts">
import { IonContent, IonPage, useIonRouter } from '@ionic/vue'
import LoginScreen from '@iq/core/screens/LoginScreen.vue'

const router = useIonRouter()
</script>

<template>
  <IonPage>
    <IonContent><LoginScreen @done="router.navigate('/tabs/home', 'root', 'replace')" /></IonContent>
  </IonPage>
</template>
