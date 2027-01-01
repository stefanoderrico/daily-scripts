<script setup>
import { computed, ref, watch } from 'vue'
import Accesso from './Accesso.vue'
import Predefiniti from './Predefiniti.vue'
import SchedaRicerca from './SchedaRicerca.vue'
import StatoMonitor from './StatoMonitor.vue'
import { supabase } from './supabase.js'

const ESECUZIONI = 'https://github.com/stefanoderrico/monitor-annunci/actions/workflows/vinted.yml'
const MASSIMO_CREATE = 6 // ogni ricerca allunga il controllo, che deve finire in un paio di minuti

const utente = ref(undefined) // undefined: non si sa ancora; null: accesso non fatto
// La riga della tabella con i filtri delle ricerche nuove, la pausa del monitor e i portali accesi.
const MODELLO = 'Filtri predefiniti'
const ricerche = ref([])
const modello = ref(null)
const errore = ref('')
const esito = ref('')
const staCreando = ref(false)

// Solo le ricerche create da qui hanno i testi nella tabella.
const create = computed(() => ricerche.value.filter(({ testi }) => testi).length)

// Scatta all'apertura della pagina, all'accesso e all'uscita.
supabase?.auth.onAuthStateChange((_evento, sessione) => {
  utente.value = sessione?.user.id ?? null
})

async function carica() {
  errore.value = ''
  const { data, error } = await supabase.from('parametri').select().order('posizione').order('ricerca')
  if (error) errore.value = 'Non riesco a leggere i parametri. Controlla la connessione e riprova.'
  else {
    modello.value = data.find(({ ricerca }) => ricerca === MODELLO)
    ricerche.value = data.filter(({ ricerca }) => ricerca !== MODELLO)
  }
}

function aggiungi(ricerca) {
  ricerche.value.push(ricerca)
  staCreando.value = false
  esito.value = `“${ricerca.ricerca}” creata. Fra qualche minuto ricevi su Telegram i più economici già online, al `
    + 'massimo 20, poi un avviso per ogni annuncio nuovo.'
}

function togli(nome) {
  ricerche.value = ricerche.value.filter(({ ricerca }) => ricerca !== nome)
  esito.value = `“${nome}” eliminata.`
}

watch(utente, (id) => id && carica())
</script>

<template>
  <main :class="{ 'in-pausa': modello?.attiva === false }">
    <h1 v-if="!utente">Monitor annunci</h1>
    <p v-if="!supabase">Manca il collegamento a Supabase: compila <code>supabase.json</code>.</p>
    <Accesso v-else-if="utente === null" />
    <template v-else-if="utente">
      <StatoMonitor :generali="modello" @salvati="modello = $event" />
      <p v-if="errore" class="errore" role="alert">
        {{ errore }} <button class="testuale" @click="carica">Riprova</button>
      </p>
      <div v-if="ricerche.length" class="ricerche">
        <SchedaRicerca v-for="ricerca in ricerche" :key="ricerca.ricerca" :ricerca="ricerca" :modello="modello"
                       @eliminata="togli" />
        <SchedaRicerca v-if="staCreando" :modello="modello" @creata="aggiungi" @annullata="staCreando = false" />
        <button v-else-if="create < MASSIMO_CREATE" class="secondario" @click="staCreando = true; esito = ''">
          + Nuova ricerca
        </button>
      </div>
      <p v-if="esito" class="esito" role="status">{{ esito }}</p>
      <p v-if="create >= MASSIMO_CREATE" class="nota">
        Puoi creare al massimo {{ MASSIMO_CREATE }} ricerche: per farne un’altra eliminane una.
      </p>
      <Predefiniti v-if="modello" :modello="modello" @salvati="carica" />
      <footer>
        <a :href="ESECUZIONI" target="_blank" rel="noopener">Dettagli su GitHub</a>
        <button class="testuale" @click="supabase.auth.signOut({ scope: 'local' })">Esci</button>
      </footer>
    </template>
  </main>
</template>
