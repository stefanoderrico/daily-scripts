<script setup>
import { computed, ref } from 'vue'
import Esclusioni from './Esclusioni.vue'
import regoleDiOgniRicerca from './regole.json' // generato da "python -m monitor --regole"
import { supabase } from './supabase.js'

const props = defineProps({ ricerca: { type: Object, required: true } })
const regole = regoleDiOgniRicerca[props.ricerca.ricerca] ?? []

// Solo questi campi si possono cambiare: gli altri il database li rifiuta.
const CAMPI = ['attiva', 'prezzo_min', 'prezzo_max', 'prezzo_min_vinted', 'recensioni_vinted', 'stelle_vinted',
  'esclusioni', 'regole_spente']
const copia = (riga) => Object.fromEntries(CAMPI.map((campo) => [campo, riga[campo]]))

const salvati = ref(copia(props.ricerca))
const valori = ref(copia(props.ricerca)) // quelli nel modulo, finché non si salva
const modificata = computed(() => JSON.stringify(valori.value) !== JSON.stringify(salvati.value))
const aperta = ref(false)
const esito = ref('')
const errore = ref('')
const inCorso = ref(false)

const riassunto = computed(() => {
  if (!valori.value.attiva) return 'Spenta, nessun avviso'
  const { prezzo_min, prezzo_max, esclusioni } = valori.value
  const accese = regole.filter(({ id }) => !valori.value.regole_spente.includes(id)).length
  const filtri = accese === regole.length ? `${accese} filtri accesi` : `${accese} filtri accesi su ${regole.length}`
  const mie = esclusioni.length ? ` · ${esclusioni.length} tue` : ''
  return `${prezzo_min}–${prezzo_max} € · ${filtri}${mie}`
})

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

function annulla() {
  valori.value = { ...salvati.value }
  errore.value = ''
}

// Un campo numerico svuotato vale "": per il minimo di Vinted significa "come il minimo normale".
function cambiaMinimoVinted(evento) {
  valori.value.prezzo_min_vinted = evento.target.value === '' ? null : Number(evento.target.value)
}

// Si ricostruisce l'elenco nell'ordine delle regole: così spegnere e riaccendere non risulta una modifica.
function cambiaRegola(id, accesa) {
  valori.value.regole_spente = regole.map((regola) => regola.id)
    .filter((altra) => (altra === id ? !accesa : valori.value.regole_spente.includes(altra)))
}
</script>

<template>
  <!-- "invalid" scatta anche a scheda chiusa: la si apre per mostrare il campo da correggere -->
  <form class="scheda" @submit.prevent="salva" @invalid.capture="aperta = true">
    <div class="titolo">
      <button type="button" class="apri" :aria-expanded="aperta" @click="aperta = !aperta">
        <h2>{{ ricerca.ricerca }}</h2>
        <span class="nota">{{ riassunto }}</span>
      </button>
      <input v-model="valori.attiva" type="checkbox" role="switch" :aria-label="`Ricerca ${ricerca.ricerca} attiva`">
    </div>

    <div v-show="aperta" class="dettagli">
      <p v-if="!valori.attiva" class="nota">Quando la riaccendi, gli annunci già online non vengono segnalati.</p>

      <section>
        <h3>Prezzo</h3>
        <div class="coppia">
          <label>Minimo (€)
            <input v-model.number="valori.prezzo_min" type="number" inputmode="numeric" min="0"
                   :max="valori.prezzo_max" required>
          </label>
          <label>Massimo (€)
            <input v-model.number="valori.prezzo_max" type="number" inputmode="numeric" min="1" max="100000" required>
          </label>
        </div>
        <label>Minimo su Vinted (€)
          <input :value="valori.prezzo_min_vinted" type="number" inputmode="numeric" min="0" :max="valori.prezzo_max"
                 :placeholder="`${valori.prezzo_min}, come sopra`" @input="cambiaMinimoVinted">
        </label>
      </section>

      <section>
        <h3>Venditori su Vinted</h3>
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
      </section>

      <section>
        <h3>Filtri</h3>
        <ul class="elenco">
          <li v-for="regola in regole" :key="regola.id">
            <label class="riga">
              <span>
                <strong>{{ regola.nome }}</strong>
                <span class="nota">{{ regola.spiegazione }}</span>
                <span class="etichette">
                  <span v-for="campo in regola.dove" :key="campo" class="etichetta">{{ campo }}</span>
                </span>
              </span>
              <input type="checkbox" role="switch" :checked="!valori.regole_spente.includes(regola.id)"
                     :aria-label="regola.nome" @change="cambiaRegola(regola.id, $event.target.checked)">
            </label>
          </li>
        </ul>
      </section>

      <section>
        <h3>Le tue esclusioni</h3>
        <Esclusioni v-model="valori.esclusioni" />
      </section>
    </div>

    <p v-if="esito && !modificata" class="esito" role="status">{{ esito }}</p>
    <div v-if="modificata" class="azioni">
      <p v-if="errore" class="errore" role="alert">{{ errore }}</p>
      <button type="button" class="testuale" :disabled="inCorso" @click="annulla">Annulla</button>
      <button class="principale" :disabled="inCorso">Salva</button>
    </div>
  </form>
</template>
