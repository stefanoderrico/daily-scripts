<script setup>
import { computed, onMounted, ref } from 'vue'

// Il monitor lo riscrive a ogni giro nel ramo "dati", che è pubblico.
const INDIRIZZO = 'https://raw.githubusercontent.com/stefanoderrico/daily-scripts/dati/salute.json'
const ESECUZIONI = 'https://github.com/stefanoderrico/daily-scripts/actions/workflows/vinted.yml'
const MASSIMO_RITARDO = 20 // minuti: i giri sono ogni 2, ma GitHub può servire una copia vecchia di 5

const salute = ref(null)
const errore = ref(false)

const minuti = computed(() => Math.max(0, Math.round((Date.now() - new Date(salute.value.ultimo_controllo)) / 60000)))
const fermo = computed(() => minuti.value > MASSIMO_RITARDO)
const siti = computed(() => Object.entries(salute.value.siti).map(([nome, guasto]) => ({ nome, guasto })))

function quando(data) {
  const giorno = new Date(data).toDateString() === new Date().toDateString() ? {} : { day: 'numeric', month: 'long' }
  return new Date(data).toLocaleString('it-IT', { ...giorno, hour: '2-digit', minute: '2-digit' })
}

async function carica() {
  errore.value = false
  try {
    const risposta = await fetch(INDIRIZZO, { cache: 'no-store' })
    if (!risposta.ok) throw new Error(risposta.status)
    salute.value = await risposta.json()
  } catch {
    errore.value = true
  }
}

onMounted(carica)
// Dalla schermata Home del telefono la pagina resta aperta anche per giorni: si aggiorna quando ci si torna.
document.addEventListener('visibilitychange', () => document.visibilityState === 'visible' && carica())
</script>

<template>
  <section class="scheda stato" aria-label="Stato del monitor">
    <p v-if="errore" class="nota">
      Stato del monitor non disponibile. <button class="testuale" @click="carica">Riprova</button>
    </p>
    <template v-else-if="salute">
      <p v-if="fermo" class="errore" role="alert">
        <strong>Il monitor è fermo.</strong> Ultimo controllo: {{ quando(salute.ultimo_controllo) }}.
      </p>
      <p v-else>Ultimo controllo {{ minuti < 1 ? 'adesso' : minuti === 1 ? '1 minuto fa' : `${minuti} minuti fa` }}</p>
      <ul v-if="!fermo">
        <li v-for="{ nome, guasto } in siti" :key="nome" :class="{ errore: guasto }">
          {{ guasto ? `✗ ${nome} non risponde da: ${quando(guasto.dal)}` : `✓ ${nome}` }}
        </li>
      </ul>
      <a :href="ESECUZIONI" target="_blank" rel="noopener">Dettagli su GitHub</a>
    </template>
    <p v-else class="nota">Controllo lo stato del monitor…</p>
  </section>
</template>
