<script setup>
import { computed, ref } from 'vue'
import ParoleEscluse from './ParoleEscluse.vue'
import { supabase } from './supabase.js'

const props = defineProps({ ricerca: { type: Object, required: true } })

// Solo questi campi si possono cambiare: gli altri il database li rifiuta.
const CAMPI = ['attiva', 'prezzo_min', 'prezzo_max', 'prezzo_min_vinted', 'recensioni_vinted', 'stelle_vinted',
  'parole_escluse']
const copia = (riga) => Object.fromEntries(CAMPI.map((campo) => [campo, riga[campo]]))

const salvati = ref(copia(props.ricerca))
const valori = ref(copia(props.ricerca)) // quelli nel modulo, finché non si salva
const modificata = computed(() => JSON.stringify(valori.value) !== JSON.stringify(salvati.value))
const esito = ref('')
const errore = ref('')
const inCorso = ref(false)

async function salva() {
  inCorso.value = true
  errore.value = ''
  const { data, error } = await supabase.from('parametri').update(valori.value)
    .eq('ricerca', props.ricerca.ricerca).select().single()
  if (error) {
    errore.value = 'Modifiche non salvate. Controlla la connessione e riprova.'
  } else {
    salvati.value = copia(data)
    valori.value = copia(data)
    esito.value = 'Salvato. Vale dal prossimo controllo, entro qualche minuto.'
  }
  inCorso.value = false
}

// Un campo numerico svuotato vale "": per il minimo di Vinted significa "come il minimo normale".
function cambiaMinimoVinted(evento) {
  valori.value.prezzo_min_vinted = evento.target.value === '' ? null : Number(evento.target.value)
}
</script>

<template>
  <form class="scheda" @submit.prevent="salva" @input="esito = ''">
    <label class="titolo">
      <h2>{{ ricerca.ricerca }}</h2>
      <input v-model="valori.attiva" type="checkbox" role="switch" :aria-label="`Ricerca ${ricerca.ricerca} attiva`">
    </label>

    <p v-if="!valori.attiva" class="nota">
      Spenta: nessun avviso. Quando la riaccendi, gli annunci già online non vengono segnalati.
    </p>
    <fieldset>
      <div class="coppia">
        <label>Prezzo minimo (€)
          <input v-model.number="valori.prezzo_min" type="number" inputmode="numeric" min="0"
                 :max="valori.prezzo_max" required>
        </label>
        <label>Prezzo massimo (€)
          <input v-model.number="valori.prezzo_max" type="number" inputmode="numeric" min="1" max="100000" required>
        </label>
      </div>

      <h3>Solo su Vinted</h3>
      <label>Prezzo minimo (€)
        <input :value="valori.prezzo_min_vinted" type="number" inputmode="numeric" min="0" :max="valori.prezzo_max"
               :placeholder="`${valori.prezzo_min}, come sopra`" @input="cambiaMinimoVinted">
      </label>
      <div class="coppia">
        <label>Recensioni minime
          <input v-model.number="valori.recensioni_vinted" type="number" inputmode="numeric" min="0" max="100000"
                 required>
        </label>
        <label>Stelle minime
          <input v-model.number="valori.stelle_vinted" type="number" inputmode="decimal" min="0" max="5" step="0.1"
                 required>
        </label>
      </div>
      <p class="nota">Con 0 il venditore non viene controllato.</p>

      <h3>Parole da escludere</h3>
      <ParoleEscluse v-model="valori.parole_escluse" @update:model-value="esito = ''" />
    </fieldset>

    <p v-if="errore" class="errore" role="alert">{{ errore }}</p>
    <p v-else-if="esito && !modificata" class="esito" role="status">{{ esito }}</p>
    <button v-if="modificata" class="principale" :disabled="inCorso">Salva</button>
  </form>
</template>
