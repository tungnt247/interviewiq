<script setup lang="ts">
import { IonContent, IonHeader, IonIcon, IonItem, IonLabel, IonList, IonListHeader, IonPage, IonSegment, IonSegmentButton, IonTitle, IonToolbar, useIonRouter } from '@ionic/vue'
import { businessOutline, gitNetworkOutline, colorPaletteOutline, documentTextOutline, handLeftOutline, language, libraryOutline, logOutOutline, mapOutline, peopleOutline } from 'ionicons/icons'
import { useI18n } from 'vue-i18n'
import { useSessionStore } from '@iq/core/stores/session'

const { t, locale } = useI18n()
const session = useSessionStore()
const router = useIonRouter()
async function logout() { await session.logout(); router.navigate('/login', 'root', 'replace') }
</script>

<template>
  <IonPage>
    <IonHeader><IonToolbar><IonTitle>{{ t('nav.profile') }}</IonTitle></IonToolbar></IonHeader>
    <IonContent>
      <div class="me">
        <span class="me-avatar">{{ (session.userId ?? '?').slice(0, 1).toUpperCase() }}</span>
        <strong>{{ session.userId }}</strong>
      </div>
      <IonList inset>
        <IonItem button detail @click="router.push('/appearance')"><IonIcon slot="start" :icon="colorPaletteOutline" /><IonLabel>{{ t('nav.appearance') }}</IonLabel></IonItem>
        <IonItem button detail @click="router.push('/tabs/plan')"><IonIcon slot="start" :icon="mapOutline" /><IonLabel>{{ t('nav.plan') }}</IonLabel></IonItem>
      </IonList>
      <IonList inset>
        <IonListHeader>{{ t('ai.nav.tools') }}</IonListHeader>
        <IonItem button detail @click="router.push('/sdlc')"><IonIcon slot="start" :icon="gitNetworkOutline" /><IonLabel>{{ t('ai.nav.sdlc') }}</IonLabel></IonItem>
        <IonItem button detail @click="router.push('/stories')"><IonIcon slot="start" :icon="libraryOutline" /><IonLabel>{{ t('ai.nav.stories') }}</IonLabel></IonItem>
        <IonItem button detail @click="router.push('/onsite')"><IonIcon slot="start" :icon="businessOutline" /><IonLabel>{{ t('ai.nav.onsite') }}</IonLabel></IonItem>
        <IonItem button detail @click="router.push('/interpretation')"><IonIcon slot="start" :icon="language" /><IonLabel>{{ t('ai.nav.interp') }}</IonLabel></IonItem>
        <IonItem button detail @click="router.push('/cv-doctor')"><IonIcon slot="start" :icon="documentTextOutline" /><IonLabel>{{ t('ai.nav.cvDoctor') }}</IonLabel></IonItem>
        <IonItem button detail @click="router.push('/self-intro')"><IonIcon slot="start" :icon="handLeftOutline" /><IonLabel>{{ t('ai.nav.selfIntro') }}</IonLabel></IonItem>
        <IonItem button detail @click="router.push('/org')"><IonIcon slot="start" :icon="peopleOutline" /><IonLabel>{{ t('ai.nav.org') }}</IonLabel></IonItem>
      </IonList>
      <IonList inset>
        <IonListHeader>{{ t('common.language') }}</IonListHeader>
        <IonItem>
          <IonSegment :value="locale" @ionChange="locale = String($event.detail.value)">
            <IonSegmentButton value="vi">Tiếng Việt</IonSegmentButton>
            <IonSegmentButton value="en">English</IonSegmentButton>
          </IonSegment>
        </IonItem>
      </IonList>
      <IonList inset>
        <IonItem button @click="logout"><IonIcon slot="start" color="danger" :icon="logOutOutline" /><IonLabel color="danger">{{ t('nav.logout') }}</IonLabel></IonItem>
      </IonList>
    </IonContent>
  </IonPage>
</template>

<style scoped>
.me { display: flex; flex-direction: column; align-items: center; gap: 10px; padding: 28px 16px 8px; }
.me-avatar { width: 72px; height: 72px; border-radius: 50%; display: grid; place-items: center; background: var(--iq-primary-50); color: var(--iq-primary-600); font-size: 28px; font-weight: 800; }
</style>
