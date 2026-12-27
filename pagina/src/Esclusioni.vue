<script setup>
import { computed, nextTick, ref, useId } from 'vue'

const esclusioni = defineModel({ type: Array, required: true })

const LUOGHI = { titolo: 'Titolo', descrizione: 'Descrizione', ovunque: 'Entrambi' }
const id = useId() // distingue i pulsanti di opzione delle varie schede

// L'esclusione che si sta scrivendo: di solito una parola sola, ma se ne possono aggiungere altre.
const parole = ref([''])
const dove = ref('titolo')
const inOrdine = ref(false)
const campi = ref([])

const pulite = computed(() => parole.value.map((p) => p.trim().replace(/\s+/g, ' ').toLowerCase()).filter(Boolean))

const descrivi = ({ parole, in_ordine }) =>
  parole.map((parola) => `“${parola}”`).join(in_ordine ? ' seguita da ' : ' insieme a ')

function aggiungi() {
  if (!pulite.value.length) return
  const nuova = { dove: dove.value, parole: pulite.value, in_ordine: inOrdine.value && pulite.value.length > 1 }
  const uguale = (altra) => altra.dove === nuova.dove && descrivi(altra) === descrivi(nuova)
  if (!esclusioni.value.some(uguale)) esclusioni.value = [...esclusioni.value, nuova]
  parole.value = ['']
  inOrdine.value = false
}

async function altraParola() {
  parole.value.push('')
  await nextTick()
  campi.value.at(-1).focus()
}
</script>

<template>
  <p class="nota">Un annuncio viene scartato se corrisponde ad almeno una di queste.</p>
  <ul v-if="esclusioni.length" class="elenco">
    <li v-for="(esclusione, indice) in esclusioni" :key="indice" class="riga">
      <span>{{ descrivi(esclusione) }} <span class="etichetta">{{ LUOGHI[esclusione.dove] }}</span></span>
      <button type="button" class="testuale" :aria-label="`Togli ${descrivi(esclusione)}`"
              @click="esclusioni = esclusioni.filter((_, i) => i !== indice)">Togli</button>
    </li>
  </ul>

  <!-- Invio aggiunge l'esclusione invece di salvare la scheda -->
  <div class="nuova" @keydown.enter.prevent="$event.target.matches('button') ? $event.target.click() : aggiungi()">
    <template v-for="(_, indice) in parole" :key="indice">
      <span v-if="indice" class="nota">{{ inOrdine ? 'seguita da' : 'insieme a' }}</span>
      <input ref="campi" v-model="parole[indice]" type="text" enterkeyhint="done" autocapitalize="none" maxlength="60"
             :aria-label="`Parola o frase ${indice + 1}`" placeholder="Parola o frase">
    </template>
    <button type="button" class="testuale" @click="altraParola">+ Combina con un’altra parola</button>

    <fieldset v-if="parole.length > 1">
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
    <button type="button" class="secondario" :disabled="!pulite.length" @click="aggiungi">Aggiungi</button>
  </div>
</template>
