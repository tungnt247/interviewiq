<script setup lang="ts">
import { IonContent, IonPage } from '@ionic/vue'
import InterviewScreen from '@iq/core/screens/InterviewScreen.vue'

defineProps<{ id: string }>()
</script>

<template>
  <!-- Full screen: no toolbar; the screen draws its own header incl. safe-area. -->
  <IonPage>
    <IonContent :scroll-y="false" class="dark"><InterviewScreen :id="id" class="full" /></IonContent>
  </IonPage>
</template>
