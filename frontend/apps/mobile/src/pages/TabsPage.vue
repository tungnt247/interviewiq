<script setup lang="ts">
import { IonIcon, IonLabel, IonPage, IonRouterOutlet, IonTabBar, IonTabButton, IonTabs } from '@ionic/vue'
import { addCircle, flash, home, map, person } from 'ionicons/icons'
import { useI18n } from 'vue-i18n'

const { t } = useI18n()
</script>

<template>
  <IonPage>
    <IonTabs>
      <IonRouterOutlet />
      <IonTabBar slot="bottom">
        <IonTabButton tab="home" href="/tabs/home"><IonIcon :icon="home" /><IonLabel>{{ t('nav.home') }}</IonLabel></IonTabButton>
        <IonTabButton tab="practice" href="/tabs/practice"><IonIcon :icon="addCircle" /><IonLabel>{{ t('nav.practice') }}</IonLabel></IonTabButton>
        <IonTabButton tab="daily" href="/tabs/daily"><IonIcon :icon="flash" /><IonLabel>{{ t('ai.nav.hub') }}</IonLabel></IonTabButton>
        <IonTabButton tab="plan" href="/tabs/plan"><IonIcon :icon="map" /><IonLabel>{{ t('nav.plan') }}</IonLabel></IonTabButton>
        <IonTabButton tab="profile" href="/tabs/profile"><IonIcon :icon="person" /><IonLabel>{{ t('nav.profile') }}</IonLabel></IonTabButton>
      </IonTabBar>
    </IonTabs>
  </IonPage>
</template>
