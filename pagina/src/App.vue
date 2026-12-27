<script setup>
import { ref, watch } from 'vue'
import Accesso from './Accesso.vue'
import SchedaRicerca from './SchedaRicerca.vue'
import { supabase } from './supabase.js'

const utente = ref(undefined) // undefined: non si sa ancora; null: accesso non fatto
const ricerche = ref([])
const errore = ref('')

// Scatta all'apertura della pagina, all'accesso e all'uscita.
supabase?.auth.onAuthStateChange((_evento, sessione) => {
  utente.value = sessione?.user.id ?? null
})

async function carica() {
  errore.value = ''
  const { data, error } = await supabase.from('parametri').select().order('posizione')
  if (error) errore.value = 'Non riesco a leggere i parametri. Controlla la connessione e riprova.'
  else ricerche.value = data
}

watch(utente, (id) => id && carica())
</script>

<template>
  <header>
    <h1>Monitor annunci</h1>
    <button v-if="utente" class="testuale" @click="supabase.auth.signOut({ scope: 'local' })">Esci</button>
  </header>

  <main>
    <p v-if="!supabase">Manca il collegamento a Supabase: compila <code>supabase.json</code>.</p>
    <Accesso v-else-if="utente === null" />
    <template v-else-if="utente">
      <p v-if="errore" class="errore" role="alert">
        {{ errore }} <button class="testuale" @click="carica">Riprova</button>
      </p>
      <SchedaRicerca v-for="ricerca in ricerche" :key="ricerca.ricerca" :ricerca="ricerca" />
    </template>
  </main>
</template>
