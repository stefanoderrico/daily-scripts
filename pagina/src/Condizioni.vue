<script setup>
import { computed, nextTick, ref, useId } from 'vue'

// Le parole obbligatorie (tipo "requisiti") e quelle da escludere (tipo "esclusioni") si scrivono allo stesso
// modo: cambia solo che cosa succede agli annunci in cui si trovano.
//
// Una condizione è fatta di blocchi, tutti da trovare. Un blocco è una sequenza di passi vicini fra loro e un
// passo è un elenco di alternative: [[["senza"], ["cavi", "caricatore"]], [["ritiro"]]].
const props = defineProps({ tipo: { type: String, required: true } })
const condizioni = defineModel({ type: Array, required: true })

const LUOGHI = { titolo: 'Titolo', descrizione: 'Descrizione', ovunque: 'Entrambi' }
const id = useId() // distingue i campi delle varie schede

const daRinominare = ref(null) // la posizione nell'elenco, oppure null

// La condizione che si sta scrivendo. Ogni passo è un campo di testo, con le alternative separate da virgole;
// di solito ce n'è uno solo.
const nome = ref('')
const blocchi = ref([['']])
const dove = ref('titolo')
const unCampoSolo = computed(() => blocchi.value.flat().length === 1)
const inSequenza = computed(() => blocchi.value.some((passi) => passi.length > 1))

// La virgola fra due cifre non separa: "16,2" è una parola sola.
const alternative = (testo) =>
  testo.split(/(?<!\d),|,(?!\d)/).map((p) => p.trim().replace(/\s+/g, ' ').toLowerCase()).filter(Boolean)
const senzaVuoti = (elenco) => elenco.filter((voce) => voce.length)
const scritti = computed(() => senzaVuoti(blocchi.value.map((passi) => senzaVuoti(passi.map(alternative)))))

// I filtri salvati prima che esistessero i blocchi hanno un solo elenco di parole (vedi monitor/parametri.py).
function blocchiDi({ blocchi, parole, in_ordine }) {
  if (blocchi) return blocchi
  if (in_ordine === undefined) return [[parole]]
  return in_ordine ? [parole.map((parola) => [parola])] : parole.map((parola) => [[parola]])
}

const descriviBlocco = (passi) =>
  passi.map((parole) => parole.map((parola) => `“${parola}”`).join(' o ')).join(' seguito da ')
const descrivi = (condizione) => blocchiDi(condizione).map(descriviBlocco).join(' e ')

function aggiungi() {
  if (!scritti.value.length) return
  const nuova = { nome: nome.value.trim(), dove: dove.value, blocchi: scritti.value }
  const uguale = (altra) => altra.dove === nuova.dove && descrivi(altra) === descrivi(nuova)
  if (!condizioni.value.some(uguale)) condizioni.value = [...condizioni.value, nuova]
  nome.value = ''
  blocchi.value = [['']]
}

function rinomina(indice, nuovoNome) {
  condizioni.value = condizioni.value.map((altra, i) => (i === indice ? { ...altra, nome: nuovoNome.trim() } : altra))
  daRinominare.value = null
}

async function aggiungiPasso(blocco) {
  blocchi.value[blocco].push('')
  await nextTick()
  document.getElementById(`${id}-${blocco}-${blocchi.value[blocco].length - 1}`).focus()
}

function aggiungiBlocco() {
  blocchi.value.push([])
  return aggiungiPasso(blocchi.value.length - 1)
}

function togliPasso(blocco, passo) {
  blocchi.value[blocco].splice(passo, 1)
  blocchi.value = senzaVuoti(blocchi.value)
}
</script>

<template>
  <p class="nota">
    {{ tipo === 'esclusioni' ? 'Un annuncio viene scartato se corrisponde ad almeno una di queste.'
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
          <span v-for="(passi, blocco) in blocchiDi(condizione)" :key="blocco" :class="{ nota: condizione.nome }">
            {{ blocco ? 'e' : '' }} {{ descriviBlocco(passi) }}
          </span>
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
    <template v-for="(passi, blocco) in blocchi" :key="blocco">
      <span v-if="blocco" class="nota">e anche</span>
      <div class="blocco">
        <template v-for="(_, passo) in passi" :key="passo">
          <span v-if="passo" class="nota">seguito da</span>
          <div class="campo">
            <input :id="`${id}-${blocco}-${passo}`" v-model="passi[passo]" type="text" enterkeyhint="done"
                   autocapitalize="none" maxlength="200" aria-label="Parola o frase" placeholder="Parola o frase">
            <button v-if="!unCampoSolo" type="button" class="testuale" :aria-label="`Togli ${passi[passo] || 'il campo vuoto'}`"
                    @click="togliPasso(blocco, passo)">Togli</button>
          </div>
        </template>
        <button type="button" class="testuale" @click="aggiungiPasso(blocco)">+ Seguito da…</button>
      </div>
    </template>
    <button type="button" class="testuale" @click="aggiungiBlocco">+ E anche, in un punto qualsiasi…</button>
    <p class="nota">
      Separa con una virgola le alternative: “rotto, guasto” trova l’uno o l’altro.
      <template v-if="inSequenza">“Seguito da” vale nella stessa frase, con al massimo 3 parole in mezzo.</template>
    </p>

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
    <button type="button" class="secondario" :disabled="!scritti.length" @click="aggiungi">Aggiungi</button>
  </div>
</template>
