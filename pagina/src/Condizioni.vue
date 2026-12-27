<script setup>
import { computed, nextTick, ref, useId } from 'vue'

// Le parole obbligatorie (tipo "requisiti") e quelle da escludere (tipo "esclusioni") si scrivono allo stesso
// modo. Cambia il significato di più parole insieme: nelle prime ne basta una, nelle altre servono tutte.
const props = defineProps({ tipo: { type: String, required: true } })
const condizioni = defineModel({ type: Array, required: true })

const LUOGHI = { titolo: 'Titolo', descrizione: 'Descrizione', ovunque: 'Entrambi' }
const esclusioni = props.tipo === 'esclusioni'
const id = useId() // distingue i pulsanti di opzione delle varie schede

const daRinominare = ref(null) // la posizione nell'elenco, oppure null

// La condizione che si sta scrivendo: di solito una parola sola, ma se ne possono aggiungere altre.
const nome = ref('')
const parole = ref([''])
const dove = ref('titolo')
const inOrdine = ref(false)
const campi = ref([])

const pulite = computed(() => parole.value.map((p) => p.trim().replace(/\s+/g, ' ').toLowerCase()).filter(Boolean))

const unione = (inOrdine) => (!esclusioni ? 'oppure' : inOrdine ? 'seguita da' : 'insieme a')
const descrivi = ({ parole, in_ordine }) =>
  parole.map((parola) => `“${parola}”`).join(` ${unione(in_ordine)} `)

function aggiungi() {
  if (!pulite.value.length) return
  const nuova = { nome: nome.value.trim(), dove: dove.value, parole: pulite.value }
  if (esclusioni) nuova.in_ordine = inOrdine.value && pulite.value.length > 1
  const uguale = (altra) => altra.dove === nuova.dove && descrivi(altra) === descrivi(nuova)
  if (!condizioni.value.some(uguale)) condizioni.value = [...condizioni.value, nuova]
  nome.value = ''
  parole.value = ['']
  inOrdine.value = false
}

function rinomina(indice, nuovoNome) {
  condizioni.value = condizioni.value.map((altra, i) => (i === indice ? { ...altra, nome: nuovoNome.trim() } : altra))
  daRinominare.value = null
}

async function altraParola() {
  parole.value.push('')
  await nextTick()
  campi.value.at(-1).focus()
}
</script>

<template>
  <p class="nota">
    {{ esclusioni ? 'Un annuncio viene scartato se corrisponde ad almeno una di queste.'
      : 'Un annuncio viene segnalato solo se le rispetta tutte.' }}
  </p>
  <ul v-if="condizioni.length" class="elenco">
    <li v-for="(condizione, indice) in condizioni" :key="indice">
      <!-- "change" scatta con Invio o uscendo dal campo, se il nome è cambiato; "blur" chiude in ogni caso -->
      <input v-if="daRinominare === indice" type="text" maxlength="60" enterkeyhint="done" aria-label="Nome del filtro"
             :value="condizione.nome" placeholder="Nome del filtro" @vue:mounted="({ el }) => el.focus()"
             @keydown.enter.prevent="$event.target.blur()" @change="rinomina(indice, $event.target.value)"
             @blur="daRinominare = null">
      <div class="riga">
        <span>
          <strong v-if="condizione.nome">{{ condizione.nome }}</strong>
          <span :class="{ nota: condizione.nome }">{{ descrivi(condizione) }}</span>
          <span class="etichetta">{{ LUOGHI[condizione.dove] }}</span>
        </span>
      </div>
      <button type="button" class="testuale" :aria-label="`Rinomina ${condizione.nome || descrivi(condizione)}`"
              @click="daRinominare = indice">{{ condizione.nome ? 'Rinomina' : 'Dai un nome' }}</button>
      <button type="button" class="testuale" :aria-label="`Elimina ${condizione.nome || descrivi(condizione)}`"
              @click="condizioni = condizioni.filter((_, i) => i !== indice)">Elimina</button>
    </li>
  </ul>

  <!-- Invio aggiunge la condizione invece di salvare la scheda -->
  <div class="nuova" @keydown.enter.prevent="$event.target.matches('button') ? $event.target.click() : aggiungi()">
    <template v-for="(_, indice) in parole" :key="indice">
      <span v-if="indice" class="nota">{{ unione(inOrdine) }}</span>
      <div class="campo">
        <input ref="campi" v-model="parole[indice]" type="text" enterkeyhint="done" autocapitalize="none" maxlength="60"
               :aria-label="`Parola o frase ${indice + 1}`" placeholder="Parola o frase">
        <button v-if="parole.length > 1" type="button" class="testuale" :aria-label="`Togli il campo ${indice + 1}`"
                @click="parole.splice(indice, 1)">Togli</button>
      </div>
    </template>
    <button type="button" class="testuale" @click="altraParola">
      {{ esclusioni ? '+ Combina con un’altra parola' : '+ Aggiungi un’alternativa' }}
    </button>

    <fieldset v-if="esclusioni && parole.length > 1">
      <legend>Come devono comparire</legend>
      <div class="scelte">
        <label><input v-model="inOrdine" type="radio" :name="`${id}-ordine`" :value="false"> Insieme</label>
        <label><input v-model="inOrdine" type="radio" :name="`${id}-ordine`" :value="true"> Una dopo l’altra</label>
      </div>
      <p class="nota">
        {{ inOrdine ? 'In quest’ordine, nella stessa frase e con al massimo 3 parole in mezzo.'
          : 'Tutte presenti, in qualsiasi punto e ordine.' }}
      </p>
    </fieldset>

    <fieldset>
      <legend>Dove cercare</legend>
      <div class="scelte">
        <label v-for="(nome, luogo) in LUOGHI" :key="luogo">
          <input v-model="dove" type="radio" :name="`${id}-dove`" :value="luogo"> {{ nome }}
        </label>
      </div>
      <p v-if="dove !== 'descrizione'" class="nota">Su Vinted il titolo comprende anche il modello scelto dal venditore.</p>
    </fieldset>
    <label>Nome (facoltativo)
      <input v-model="nome" type="text" enterkeyhint="done" maxlength="60" placeholder="Per riconoscerlo nell’elenco">
    </label>
    <button type="button" class="secondario" :disabled="!pulite.length" @click="aggiungi">Aggiungi</button>
  </div>
</template>
