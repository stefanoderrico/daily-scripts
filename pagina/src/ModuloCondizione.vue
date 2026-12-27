<script setup>
import { computed, nextTick, onMounted, ref, useId } from 'vue'
import { LUOGHI, blocchiDi, uguali } from './condizioni.js'

// Il modulo per scrivere una condizione nuova o, se riceve "iniziale", per modificarne una.
const props = defineProps({ iniziale: { type: Object, default: null } })
const emit = defineEmits(['scritta', 'annullata'])

const id = useId() // distingue i campi dei vari moduli

// Ogni passo è un campo, con le alternative già confermate (le etichette) e il testo che si sta ancora
// scrivendo; di solito ce n'è uno solo.
const campoCon = (parole) => ({ parole: [...parole], testo: '' })
const nome = ref(props.iniziale?.nome ?? '')
const dove = ref(props.iniziale?.dove ?? 'titolo')
const blocchi = ref(props.iniziale ? blocchiDi(props.iniziale).map((passi) => passi.map(campoCon)) : [[campoCon([])]])

const campi = computed(() => blocchi.value.flat())
const niente = computed(() => campi.value.every(({ parole, testo }) => !parole.length && !testo.trim()))
const inSequenza = computed(() => blocchi.value.some((passi) => passi.length > 1))
const senzaVuoti = (elenco) => elenco.filter((voce) => voce.length)

// Il testo scritto in un campo diventa un'etichetta.
function conferma(campo) {
  const parola = campo.testo.trim().replace(/\s+/g, ' ').toLowerCase()
  if (parola && !campo.parole.includes(parola)) campo.parole.push(parola)
  campo.testo = ''
}

// Invio conferma la parola. Se il campo è vuoto conclude la condizione, come negli altri campi.
function invio(evento, campo) {
  if (!campo.testo.trim()) return
  evento.preventDefault()
  evento.stopPropagation()
  conferma(campo)
}

function fine() {
  if (niente.value) return
  campi.value.forEach(conferma) // così l'ultima parola non si perde, anche senza Invio
  const scritti = senzaVuoti(blocchi.value.map((passi) => senzaVuoti(passi.map(({ parole }) => parole))))
  const scritta = { nome: nome.value.trim(), dove: dove.value, blocchi: scritti }
  const { iniziale } = props
  if (iniziale && uguali(iniziale, scritta) && (iniziale.nome ?? '') === scritta.nome) return emit('annullata')
  emit('scritta', scritta)
}

const vaiAl = (blocco, passo) => document.getElementById(`${id}-${blocco}-${passo}`).focus()
onMounted(() => props.iniziale || vaiAl(0, 0))

async function aggiungiPasso(blocco) {
  campi.value.forEach(conferma)
  blocchi.value[blocco].push(campoCon([]))
  await nextTick()
  vaiAl(blocco, blocchi.value[blocco].length - 1)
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
  <!-- Invio conclude la condizione invece di salvare la scheda -->
  <div class="nuova" @keydown.enter.prevent="$event.target.matches('button') ? $event.target.click() : fine()">
    <template v-for="(passi, blocco) in blocchi" :key="blocco">
      <span v-if="blocco" class="nota">e anche</span>
      <div class="blocco" :class="{ unito: blocchi.length > 1 }">
        <template v-for="(campo, passo) in passi" :key="passo">
          <span v-if="passo" class="nota">seguito da</span>
          <div class="campo">
            <div class="parole">
              <button v-for="(parola, indice) in campo.parole" :key="parola" type="button"
                      :aria-label="`Togli la parola ${parola}`" @click="campo.parole.splice(indice, 1)">
                {{ parola }} <span aria-hidden="true">✕</span>
              </button>
              <input :id="`${id}-${blocco}-${passo}`" v-model="campo.testo" type="text" enterkeyhint="enter"
                     autocapitalize="none" maxlength="60" aria-label="Parola o frase"
                     :placeholder="campo.parole.length ? 'oppure…' : 'Parola o frase'"
                     @keydown.enter="invio($event, campo)">
            </div>
            <button v-if="campi.length > 1" type="button" class="testuale"
                    :aria-label="`Togli il campo ${campo.parole.join(', ') || campo.testo || 'vuoto'}`"
                    @click="togliPasso(blocco, passo)">Togli</button>
          </div>
        </template>
        <button type="button" class="testuale" @click="aggiungiPasso(blocco)">+ Seguito da…</button>
      </div>
    </template>
    <button type="button" class="testuale" @click="aggiungiBlocco">+ E anche, in un punto qualsiasi…</button>
    <p class="nota">
      Per dare più alternative premi Invio dopo ogni parola: basta che ne compaia una.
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
    <div class="conclusione">
      <button type="button" class="testuale" @click="emit('annullata')">Annulla</button>
      <button type="button" class="secondario" :disabled="niente" @click="fine">
        {{ iniziale ? 'Conferma' : 'Aggiungi' }}
      </button>
    </div>
  </div>
</template>
