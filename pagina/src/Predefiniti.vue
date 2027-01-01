<script setup>
import { computed, ref } from 'vue'
import Condizioni from './Condizioni.vue'
import { TIPI, aggiorna } from './condizioni.js'
import regole from './regole.json'
import { supabase } from './supabase.js'

// Il modello delle ricerche nuove. È una riga della tabella come le altre, di cui il monitor ignora i filtri: ogni
// ricerca ne ha una copia, così il monitor legge sempre e solo i filtri della ricerca.
const props = defineProps({ modello: { type: Object, required: true } })
const emit = defineEmits(['salvati'])

const copia = ({ requisiti, esclusioni, regole_eliminate }) =>
  JSON.parse(JSON.stringify({ requisiti, esclusioni, regole_eliminate }))

const salvati = ref(copia(props.modello))
const valori = ref(copia(props.modello)) // quelli nel modulo, finché non si salva
const modificata = computed(() => JSON.stringify(valori.value) !== JSON.stringify(salvati.value))
const quanti = computed(() => valori.value.requisiti.length + valori.value.esclusioni.length
  + regole['*'].length - valori.value.regole_eliminate.length)
const aperta = ref(false)
const esito = ref('')
const errore = ref('')
const inCorso = ref(false)

function cambiaRegola(id, presente) {
  valori.value.regole_eliminate = regole['*'].map((regola) => regola.id)
    .filter((altra) => (altra === id ? !presente : valori.value.regole_eliminate.includes(altra)))
}

function annulla() {
  valori.value = copia(salvati.value)
  errore.value = ''
  esito.value = ''
}

const scrivi = (ricerca, riga) => supabase.from('parametri').update(riga).eq('ricerca', ricerca).select().single()
  .throwOnError()

// Aggiorna anche le copie nelle ricerche. Il modello si salva per ultimo: se qualcosa va storto la modifica
// resta da salvare e si può riprovare.
async function salva() {
  inCorso.value = true
  errore.value = ''
  try {
    const { data: righe } = await supabase.from('parametri').select().throwOnError()
    for (const riga of righe.filter(({ ricerca }) => ricerca !== props.modello.ricerca)) {
      const nuova = Object.fromEntries(TIPI.map((tipo) => [tipo, aggiorna(riga[tipo], valori.value[tipo])]))
      if (TIPI.some((tipo) => JSON.stringify(nuova[tipo]) !== JSON.stringify(riga[tipo]))) {
        await scrivi(riga.ricerca, nuova)
      }
    }
    const { data } = await scrivi(props.modello.ricerca, valori.value)
    salvati.value = copia(data)
    valori.value = copia(data)
    esito.value = 'Salvato. Vale dal prossimo controllo, entro qualche minuto.'
    emit('salvati')
  } catch {
    errore.value = 'Modifiche non salvate. Controlla la connessione e riprova.'
  }
  inCorso.value = false
}
</script>

<template>
  <form class="scheda" @submit.prevent="salva">
    <div class="intestazione">
      <button type="button" class="apri" :aria-expanded="aperta" @click="aperta = !aperta">
        <h2>{{ modello.ricerca }}</h2>
        <span class="nota">{{ quanti }} filtri, in ogni ricerca nuova</span>
      </button>
    </div>

    <div v-show="aperta" class="dettagli">
      <p class="nota">
        Se ne modifichi uno cambia in tutte le ricerche che lo usano. Se lo elimini, resta nelle ricerche che lo hanno
        già.
      </p>

      <section>
        <h3>Filtri obbligatori</h3>
        <Condizioni v-model="valori.requisiti" tipo="requisiti" />
      </section>

      <section>
        <h3>Filtri di esclusione</h3>
        <Condizioni v-model="valori.esclusioni" tipo="esclusioni" />
      </section>

      <section>
        <h3>Filtri integrati</h3>
        <p class="nota">Troppo complessi per modificarli da qui: puoi solo scegliere se usarli nelle ricerche nuove.</p>
        <ul class="elenco">
          <li v-for="{ id, nome, spiegazione } in regole['*']" :key="id">
            <input type="checkbox" role="switch" :checked="!valori.regole_eliminate.includes(id)" :aria-label="nome"
                   @change="cambiaRegola(id, $event.target.checked)">
            <details>
              <summary>{{ nome }}</summary>
              <p>{{ spiegazione }}</p>
            </details>
          </li>
        </ul>
      </section>
    </div>

    <p v-if="errore" class="errore" role="alert">{{ errore }}</p>
    <div v-if="modificata" class="azioni">
      <button type="button" class="testuale" :disabled="inCorso" @click="annulla">Annulla</button>
      <button class="principale" :disabled="inCorso">Salva</button>
    </div>
    <p v-else-if="esito" class="esito" role="status">{{ esito }}</p>
  </form>
</template>
