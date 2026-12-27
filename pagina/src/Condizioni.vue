<script setup>
import { ref } from 'vue'
import ModuloCondizione from './ModuloCondizione.vue'
import { LUOGHI, blocchiDi, descrivi, descriviBlocco, uguali } from './condizioni.js'

// Le parole obbligatorie (tipo "requisiti") e quelle da escludere (tipo "esclusioni") si scrivono allo stesso
// modo: cambia solo che cosa succede agli annunci in cui si trovano.
defineProps({ tipo: { type: String, required: true } })
const condizioni = defineModel({ type: Array, required: true })

const staAggiungendo = ref(false)
const inModifica = ref(null) // la condizione aperta nel modulo, oppure null

function aggiungi(nuova) {
  if (!condizioni.value.some((altra) => uguali(altra, nuova))) condizioni.value = [...condizioni.value, nuova]
  staAggiungendo.value = false
}

function modifica(nuova) {
  condizioni.value = condizioni.value.map((altra) => (altra === inModifica.value ? nuova : altra))
  inModifica.value = null
}
</script>

<template>
  <p class="nota">
    {{ tipo === 'esclusioni' ? 'Un annuncio viene scartato se corrisponde ad almeno una di queste.'
      : 'Un annuncio viene segnalato solo se le rispetta tutte.' }}
  </p>
  <ul v-if="condizioni.length" class="elenco">
    <li v-for="(condizione, indice) in condizioni" :key="indice">
      <ModuloCondizione v-if="condizione === inModifica" :iniziale="condizione" class="in-elenco"
                        @scritta="modifica" @annullata="inModifica = null" />
      <template v-else>
        <div class="riga">
          <span>
            <strong v-if="condizione.nome">{{ condizione.nome }}</strong>
            <span v-for="(passi, blocco) in blocchiDi(condizione)" :key="blocco" :class="{ nota: condizione.nome }">
              {{ blocco ? 'e' : '' }} {{ descriviBlocco(passi) }}
            </span>
            <span class="etichetta">{{ LUOGHI[condizione.dove] }}</span>
          </span>
        </div>
        <button type="button" class="testuale" :aria-label="`Modifica ${condizione.nome || descrivi(condizione)}`"
                @click="inModifica = condizione">Modifica</button>
        <button type="button" class="testuale" :aria-label="`Elimina ${condizione.nome || descrivi(condizione)}`"
                @click="condizioni = condizioni.filter((altra) => altra !== condizione)">Elimina</button>
      </template>
    </li>
  </ul>
  <ModuloCondizione v-if="staAggiungendo" @scritta="aggiungi" @annullata="staAggiungendo = false" />
  <button v-else type="button" class="testuale" @click="staAggiungendo = true">+ Aggiungi un filtro</button>
</template>
