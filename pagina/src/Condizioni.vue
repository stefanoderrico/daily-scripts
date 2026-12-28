<script setup>
import { computed, ref } from 'vue'
import ModuloCondizione from './ModuloCondizione.vue'
import { LUOGHI, blocchiDi, descrivi, descriviBlocco, uguali } from './condizioni.js'

// I filtri obbligatori (tipo "requisiti") e quelli di esclusione (tipo "esclusioni") si scrivono allo stesso
// modo: cambia solo che cosa succede agli annunci in cui si trovano.
// "predefinite" sono quelle fra cui la ricerca può scegliere; manca se si sta scrivendo proprio quell'elenco.
const props = defineProps({ tipo: { type: String, required: true }, predefinite: { type: Array, default: null } })
const condizioni = defineModel({ type: Array, required: true })

const predefinita = ({ id }) => id && props.predefinite?.some((altra) => altra.id === id)
const nonUsate = computed(() =>
  props.predefinite?.filter(({ id }) => !condizioni.value.some((condizione) => condizione.id === id)) ?? [])

const staAggiungendo = ref(false)
const inModifica = ref(null) // la condizione aperta nel modulo, oppure null

// Solo le predefinite hanno un id: così una copia modificata dentro una ricerca si stacca dall'originale.
const conId = (condizione, id) => (props.predefinite ? condizione : { ...condizione, id })

function aggiungi(nuova) {
  if (!condizioni.value.some((altra) => uguali(altra, nuova))) {
    condizioni.value = [...condizioni.value, conId(nuova, crypto.randomUUID())]
  }
  staAggiungendo.value = false
}

function modifica(nuova) {
  const { id } = inModifica.value
  condizioni.value = condizioni.value.map((altra) => (altra === inModifica.value ? conId(nuova, id) : altra))
  inModifica.value = null
}
</script>

<template>
  <p class="nota">
    {{ tipo === 'esclusioni' ? 'Un annuncio viene scartato se corrisponde ad almeno uno di questi.'
      : 'Un annuncio viene segnalato solo se li rispetta tutti.' }}
  </p>
  <ul v-if="condizioni.length" class="elenco">
    <li v-for="(condizione, indice) in condizioni" :key="indice">
      <template v-if="condizione === inModifica">
        <p v-if="predefinita(condizione)" class="nota">
          Se lo modifichi qui cambia solo in questa ricerca. Per cambiarlo ovunque, apri “Filtri predefiniti”.
        </p>
        <ModuloCondizione :iniziale="condizione" class="in-elenco" @scritta="modifica" @annullata="inModifica = null" />
      </template>
      <template v-else>
        <div class="riga">
          <span>
            <strong v-if="condizione.nome">{{ condizione.nome }}</strong>
            <span v-for="(passi, blocco) in blocchiDi(condizione)" :key="blocco" :class="{ nota: condizione.nome }">
              {{ blocco ? 'e' : '' }} {{ descriviBlocco(passi) }}
            </span>
            <span class="etichette">
              <span class="etichetta">{{ LUOGHI[condizione.dove] }}</span>
              <span v-if="predefinita(condizione)" class="etichetta portale">Predefinito</span>
            </span>
          </span>
        </div>
        <button type="button" class="testuale" :aria-label="`Modifica ${condizione.nome || descrivi(condizione)}`"
                @click="inModifica = condizione">Modifica</button>
        <button type="button" class="testuale" :aria-label="`Elimina ${condizione.nome || descrivi(condizione)}`"
                @click="condizioni = condizioni.filter((altra) => altra !== condizione)">Elimina</button>
      </template>
    </li>
  </ul>
  <details v-if="nonUsate.length">
    <summary>Predefiniti non usati qui ({{ nonUsate.length }})</summary>
    <ul class="elenco">
      <li v-for="condizione in nonUsate" :key="condizione.id" class="riga">
        <span>{{ condizione.nome || descrivi(condizione) }}</span>
        <button type="button" class="testuale" :aria-label="`Usa ${condizione.nome || descrivi(condizione)}`"
                @click="condizioni = [...condizioni, condizione]">Usa</button>
      </li>
    </ul>
  </details>
  <ModuloCondizione v-if="staAggiungendo" @scritta="aggiungi" @annullata="staAggiungendo = false" />
  <button v-else type="button" class="testuale" @click="staAggiungendo = true">+ Aggiungi un filtro</button>
</template>
