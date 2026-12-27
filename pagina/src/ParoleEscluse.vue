<script setup>
import { ref } from 'vue'

const parole = defineModel({ type: Array, required: true })
const nuova = ref('')

function aggiungi() {
  const parola = nuova.value.trim().replace(/\s+/g, ' ').toLowerCase()
  if (parola && !parole.value.includes(parola)) parole.value = [...parole.value, parola]
  nuova.value = ''
}
</script>

<template>
  <ul v-if="parole.length" class="parole">
    <li v-for="parola in parole" :key="parola">
      <button type="button" :aria-label="`Togli ${parola}`" @click="parole = parole.filter((p) => p !== parola)">
        {{ parola }} <span aria-hidden="true">×</span>
      </button>
    </li>
  </ul>
  <!-- Invio aggiunge la parola invece di salvare; "change" la aggiunge anche se si passa oltre -->
  <input v-model="nuova" type="text" enterkeyhint="done" autocapitalize="none" maxlength="60"
         aria-label="Parola da escludere" placeholder="Scrivi una parola e premi Invio"
         @keydown.enter.prevent="aggiungi" @change="aggiungi">
  <p class="nota">Scarta gli annunci che le hanno nel titolo, oltre ai filtri già presenti nel codice.</p>
</template>
