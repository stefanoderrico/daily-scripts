<script setup>
import { computed, ref, watch } from 'vue'
import categorie from './categorie.json'
import Condizioni from './Condizioni.vue'
import Disegno from './Disegno.vue'
import ModuloCondizione from './ModuloCondizione.vue'
import { TIPI, aggiorna } from './condizioni.js'
import { FONTI } from './portali.js'
import regoleDiOgniRicerca from './regole.json' // generato da "python -m monitor --regole"
import { supabase } from './supabase.js'

// Senza "ricerca" la scheda serve a crearne una nuova. "modello" contiene i filtri predefiniti.
const props = defineProps({ ricerca: { type: Object, default: null }, modello: { type: Object, required: true } })
const emit = defineEmits(['creata', 'annullata', 'eliminata'])

const MASSIMO_TESTI = 3

// I minimi per i venditori: ogni portale ha i suoi, perché dà informazioni diverse.
const VENDITORI = [
  { fonte: 'Vinted', recensioni: 'recensioni_vinted', voto: 'stelle_vinted', unita: 'stelle', massimo: 5 },
  { fonte: 'Subito', recensioni: 'recensioni_subito', voto: 'stelle_subito', unita: 'stelle', massimo: 5 },
  { fonte: 'eBay', recensioni: 'recensioni_ebay', voto: 'positivi_ebay', unita: '% positivi', massimo: 100 },
]
// Nelle ricerche create da qui questi campi possono restare vuoti: nessun limite. Nella tabella il vuoto è 0,
// tranne per il prezzo massimo, dove è null.
const LIMITI = ['prezzo_min', 'prezzo_max', ...VENDITORI.flatMap(({ recensioni, voto }) => [recensioni, voto])]

// Valori di partenza di una ricerca nuova. Sono anche i soli campi che si possono cambiare: gli altri il
// database li rifiuta.
const INIZIALI = {
  attiva: true, fonti: FONTI, testi: [''], categoria_subito: 'usato', categoria_vinted: null,
  ...Object.fromEntries(LIMITI.map((campo) => [campo, ''])), prezzo_min_vinted: null,
  requisiti: [], esclusioni: [], traduzione: false, traduzione_requisiti: false,
  regole_spente: [], regole_eliminate: [],
}
// Copia anche gli elenchi, che altrimenti sarebbero in comune fra i valori salvati e quelli nel modulo.
function copia(riga) {
  const valore = (campo) => (riga.testi && LIMITI.includes(campo) ? riga[campo] || '' : riga[campo])
  return JSON.parse(JSON.stringify(Object.fromEntries(Object.keys(INIZIALI).map((campo) => [campo, valore(campo)]))))
}

const nuova = !props.ricerca
const nome = ref(props.ricerca?.ricerca ?? '')
const regole = regoleDiOgniRicerca[nome.value] ?? regoleDiOgniRicerca['*']

const { requisiti, esclusioni, regole_eliminate } = props.modello
const salvati = ref(copia(props.ricerca ?? { ...INIZIALI, requisiti, esclusioni, regole_eliminate }))
const valori = ref(copia(salvati.value)) // quelli nel modulo, finché non si salva
const modificata = computed(() => JSON.stringify(valori.value) !== JSON.stringify(salvati.value))
const aperta = ref(nuova)
const inModifica = ref('') // l'id della regola aperta nel modulo
const daConfermare = ref(false) // l'eliminazione della ricerca
const esito = ref('')
const errore = ref('')
const inCorso = ref(false)

// Un filtro predefinito appena modificato cambia anche qui, senza perdere le altre modifiche non salvate.
watch(() => props.modello, (modello) => {
  for (const riga of [salvati.value, valori.value]) {
    for (const tipo of TIPI) riga[tipo] = aggiorna(riga[tipo], modello[tipo])
  }
})

const suVinted = computed(() => valori.value.fonti.includes('Vinted'))
const regoleVisibili = computed(() => regole.filter(({ id }) => !valori.value.regole_eliminate.includes(id)))
const regoleEliminate = computed(() => regole.filter(({ id }) => valori.value.regole_eliminate.includes(id)))

const condizioni = computed(() => valori.value.requisiti.length + valori.value.esclusioni.length)

// L'intestazione mostra i valori del modulo: cambia mentre si scrive.
const prezzo = computed(() => {
  const { prezzo_min, prezzo_max } = valori.value
  if (prezzo_max) return `${prezzo_min || 0}–${prezzo_max}\u00a0€`
  return prezzo_min ? `da ${prezzo_min}\u00a0€` : 'Ogni prezzo'
})

const riassunto = computed(() => {
  const { attiva, fonti, prezzo_min_vinted, regole_spente } = valori.value
  if (!attiva) return 'Spenta, nessun avviso'
  if (!fonti.length) return 'Nessun portale, nessun avviso'
  const totale = regoleVisibili.value.length + condizioni.value
  const accesi = totale - regoleVisibili.value.filter(({ id }) => regole_spente.includes(id)).length
  return [
    suVinted.value && prezzo_min_vinted && `da ${prezzo_min_vinted} € su Vinted`,
    fonti.length < FONTI.length && `solo ${fonti.join(' e ')}`,
    accesi === totale ? `${accesi} filtri` : `${accesi} filtri su ${totale}`,
  ].filter(Boolean).join(', ')
})

async function salva() {
  inCorso.value = true
  errore.value = ''
  const testi = valori.value.testi?.map((testo) => testo.trim()).filter(Boolean) ?? null
  const riga = { ...valori.value, testi }
  for (const campo of LIMITI) if (riga[campo] === '') riga[campo] = campo === 'prezzo_max' ? null : 0
  const tabella = supabase.from('parametri')
  const richiesta = nuova ? tabella.insert({ ...riga, ricerca: nome.value.trim() })
    : tabella.update(riga).eq('ricerca', nome.value)
  const { data, error } = await richiesta.select().single()
  inCorso.value = false
  if (error) {
    errore.value = error.code === '23505' ? 'Esiste già una ricerca con questo nome.'
      : 'Modifiche non salvate. Controlla la connessione e riprova.'
  } else if (nuova) {
    emit('creata', data)
  } else {
    salvati.value = copia(data)
    valori.value = copia(data)
    esito.value = 'Salvato. Vale dal prossimo controllo, entro qualche minuto.'
  }
}

// Come gli interruttori in cima alla pagina si salva subito, senza toccare le altre modifiche ancora da salvare.
async function accendi(interruttore) {
  const attiva = interruttore.checked
  inCorso.value = true
  errore.value = ''
  const { error } = await supabase.from('parametri').update({ attiva }).eq('ricerca', nome.value).select().single()
  inCorso.value = false
  if (error) {
    interruttore.checked = !attiva
    errore.value = 'Modifica non salvata. Controlla la connessione e riprova.'
  } else {
    salvati.value.attiva = valori.value.attiva = attiva
  }
}

function annulla() {
  if (nuova) return emit('annullata')
  valori.value = copia(salvati.value)
  inModifica.value = ''
  errore.value = ''
  esito.value = ''
}

async function elimina() {
  inCorso.value = true
  errore.value = ''
  const { error } = await supabase.from('parametri').delete().eq('ricerca', nome.value).select().single()
  inCorso.value = false
  if (error) errore.value = 'Ricerca non eliminata. Controlla la connessione e riprova.'
  else emit('eliminata', nome.value)
}

// Un campo numerico svuotato vale "": per il minimo di Vinted significa "come il minimo normale".
function cambiaMinimoVinted(evento) {
  valori.value.prezzo_min_vinted = evento.target.value === '' ? null : Number(evento.target.value)
}

// Aggiunge o toglie una voce da un elenco, ricostruendolo sempre nello stesso ordine: così spegnere e
// riaccendere qualcosa non risulta una modifica.
function cambia(campo, tutte, voce, presente) {
  valori.value[campo] = tutte.filter((altra) => (altra === voce ? presente : valori.value[campo].includes(altra)))
}
const cambiaRegola = (campo, id, presente) => cambia(campo, regole.map((regola) => regola.id), id, presente)

// Le regole stanno nel codice del monitor: quella modificata si aggiunge ai filtri dell'utente e l'originale
// passa fra quelle eliminate, da cui si può ripristinare.
function modificaRegola(id, condizione) {
  valori.value.esclusioni.push(condizione)
  cambiaRegola('regole_eliminate', id, true)
  inModifica.value = ''
}

function ripristina(id) {
  cambiaRegola('regole_eliminate', id, false)
  cambiaRegola('regole_spente', id, false)
}
</script>

<template>
  <!-- "invalid" scatta anche a scheda chiusa: la si apre per mostrare il campo da correggere -->
  <form class="scheda" @submit.prevent="salva" @invalid.capture="aperta = true">
    <div v-if="nuova" class="titolo con-nome">
      <h2>Nuova ricerca</h2>
      <label>Nome ricerca
        <input v-model="nome" type="text" maxlength="60" pattern="\s*[^:#\s][^:]*" required
               title="Non può contenere i due punti né iniziare con #" placeholder="es. PS5 Pro">
        <span>Compare negli avvisi e diventa il titolo della sezione su Telegram. Poi non si cambia.</span>
      </label>
    </div>
    <div v-else class="intestazione" :class="{ spenta: !valori.attiva }">
      <button type="button" class="apri" :aria-expanded="aperta" @click="aperta = !aperta">
        <Disegno :nome="nome" />
        <h2>{{ nome }}</h2>
        <span class="prezzo">{{ prezzo }}</span>
        <span class="nota">{{ riassunto }}</span>
      </button>
      <input type="checkbox" role="switch" :checked="valori.attiva" :disabled="inCorso"
             :aria-label="`Ricerca ${nome} attiva`" @change="accendi($event.target)">
    </div>

    <div v-show="aperta" class="dettagli">
      <p v-if="!valori.attiva" class="nota">
        {{ valori.testi ? 'Quando la riaccendi ricevi di nuovo i più economici già online, al massimo 20.'
          : 'Quando la riaccendi, gli annunci già online non vengono segnalati.' }}
      </p>

      <section v-if="valori.testi">
        <h3>Che cosa cercare</h3>
        <div v-for="(_, indice) in valori.testi" :key="indice" class="campo">
          <label>
            {{ indice ? 'Oppure' : 'Parole da cercare' }}
            <input v-model="valori.testi[indice]" type="text" autocapitalize="none" maxlength="80" :required="!indice"
                   pattern=".*\S.*" title="Scrivi almeno una parola" placeholder="es. ps5 pro">
          </label>
          <button v-if="valori.testi.length > 1" type="button" class="testuale"
                  :aria-label="`Togli l’alternativa ${indice + 1}`"
                  @click="valori.testi.splice(indice, 1)">Togli</button>
        </div>
        <button v-if="valori.testi.length < MASSIMO_TESTI" type="button" class="testuale"
                @click="valori.testi.push('')">
          + Aggiungi un’alternativa
        </button>
        <label v-if="suVinted">Categoria su Vinted
          <select v-model="valori.categoria_vinted">
            <option :value="null">Tutte le categorie</option>
            <optgroup v-for="gruppo in categorie.vinted" :key="gruppo.nome" :label="gruppo.nome">
              <option v-for="{ id, nome: categoria } in gruppo.voci" :key="id" :value="id">{{ categoria }}</option>
            </optgroup>
          </select>
        </label>
        <label v-if="valori.fonti.includes('Subito')">Categoria su Subito
          <select v-model="valori.categoria_subito">
            <option v-for="{ id, nome: categoria } in categorie.subito" :key="id" :value="id">{{ categoria }}</option>
          </select>
        </label>
        <p v-if="!nuova" class="nota">
          Se cambi parole o categoria ricevi i più economici già online, al massimo 20.
        </p>
      </section>

      <section>
        <h3>Prezzo</h3>
        <div class="coppia">
          <label>Minimo (€)
            <input v-model.number="valori.prezzo_min" type="number" inputmode="numeric" min="0"
                   :max="valori.prezzo_max" :required="!valori.testi" placeholder="Nessun limite">
          </label>
          <label>Massimo (€)
            <input v-model.number="valori.prezzo_max" type="number" inputmode="numeric" min="1" max="100000"
                   :required="!valori.testi" placeholder="Nessun limite">
          </label>
        </div>
        <label v-if="suVinted && !valori.testi">Minimo su Vinted (€)
          <input :value="valori.prezzo_min_vinted" type="number" inputmode="numeric" min="0" :max="valori.prezzo_max"
                 :placeholder="`${valori.prezzo_min}, come sopra`" @input="cambiaMinimoVinted">
        </label>
      </section>

      <section>
        <h3>Portali</h3>
        <div class="scelte">
          <label v-for="fonte in FONTI" :key="fonte">
            <input type="checkbox" :checked="valori.fonti.includes(fonte)"
                   @change="cambia('fonti', FONTI, fonte, $event.target.checked)"> {{ fonte }}
          </label>
        </div>
        <p v-if="!valori.fonti.length" class="nota">Senza portali questa ricerca non manda avvisi.</p>
        <p v-if="valori.testi && valori.fonti.includes('eBay')" class="nota">
          Su eBay le ricerche create da qui si alternano, una per controllo: se sono molte gli avvisi tardano di
          qualche minuto.
        </p>
      </section>

      <section v-if="valori.testi && valori.fonti.length">
        <h3>Venditori</h3>
        <p class="nota">Valori minimi. Dove lasci vuoto, il venditore non viene controllato.</p>
        <template v-for="{ fonte, recensioni, voto, unita, massimo } in VENDITORI" :key="fonte">
          <div v-if="valori.fonti.includes(fonte)" class="coppia">
            <label>{{ fonte }}: recensioni
              <input v-model.number="valori[recensioni]" type="number" inputmode="numeric" min="0" max="100000"
                     placeholder="Nessun limite">
            </label>
            <label>{{ fonte }}: {{ unita }}
              <input v-model.number="valori[voto]" type="number" inputmode="decimal" min="0" :max="massimo" step="0.1"
                     placeholder="Nessun limite">
            </label>
          </div>
        </template>
      </section>
      <section v-else-if="suVinted">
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
        <h3>Filtri integrati</h3>
        <ul class="elenco">
          <li v-for="regola in regoleVisibili" :key="regola.id">
            <input type="checkbox" role="switch" :checked="!valori.regole_spente.includes(regola.id)"
                   :aria-label="regola.nome" @change="cambiaRegola('regole_spente', regola.id, !$event.target.checked)">
            <template v-if="regola.id === inModifica">
              <p class="nota">Dopo la conferma lo trovi tra i filtri di esclusione.</p>
              <ModuloCondizione :iniziale="regola.condizione" class="in-elenco"
                                @scritta="modificaRegola(regola.id, $event)" @annullata="inModifica = ''" />
            </template>
            <details v-else>
              <summary>{{ regola.nome }}</summary>
              <p>{{ regola.spiegazione }}</p>
              <p class="nota">
                Controlla: {{ regola.dove.join(', ').toLowerCase().replace('vinted', 'Vinted') }}.
                <template v-if="regola.fonti.length < FONTI.length">Solo su {{ regola.fonti.join(' e ') }}.</template>
              </p>
              <button v-if="regola.condizione" type="button" class="testuale"
                      :aria-label="`Modifica il filtro ${regola.nome}`"
                      @click="inModifica = regola.id">Modifica</button>
              <button type="button" class="testuale pericolo" :aria-label="`Elimina il filtro ${regola.nome}`"
                      @click="cambiaRegola('regole_eliminate', regola.id, true)">Elimina</button>
            </details>
          </li>
        </ul>
        <details v-if="regoleEliminate.length">
          <summary>Filtri eliminati o modificati ({{ regoleEliminate.length }})</summary>
          <ul class="elenco">
            <li v-for="regola in regoleEliminate" :key="regola.id" class="riga">
              <span>{{ regola.nome }}</span>
              <button type="button" class="testuale" :aria-label="`Ripristina il filtro ${regola.nome}`"
                      @click="ripristina(regola.id)">Ripristina</button>
            </li>
          </ul>
        </details>
      </section>

      <section>
        <h3>Filtri obbligatori</h3>
        <Condizioni v-model="valori.requisiti" tipo="requisiti" :predefinite="modello.requisiti" />
      </section>

      <section>
        <h3>Filtri di esclusione</h3>
        <Condizioni v-model="valori.esclusioni" tipo="esclusioni" :predefinite="modello.esclusioni" />
      </section>

      <section>
        <label class="riga">
          <span>
            <strong>Applica i filtri anche alla traduzione</strong>
            <span class="nota">
              {{ condizioni ? 'Cerca le parole anche nell’annuncio tradotto in italiano.'
                : 'Vale per i filtri obbligatori e di esclusione: aggiungine uno per accenderlo.' }}
            </span>
          </span>
          <input v-model="valori.traduzione" type="checkbox" role="switch" :disabled="!condizioni">
        </label>
        <div v-if="condizioni && valori.traduzione" class="scelte">
          <label v-for="(testo, tutti) in { false: 'Solo di esclusione', true: 'Tutti i filtri' }" :key="tutti">
            <input v-model="valori.traduzione_requisiti" type="radio" :name="`traduzione-${nome}`"
                   :value="tutti === 'true'"> {{ testo }}
          </label>
        </div>
      </section>

      <template v-if="valori.testi && !nuova">
        <button v-if="!daConfermare" type="button" class="testuale pericolo" @click="daConfermare = true">
          Elimina questa ricerca
        </button>
        <div v-else class="nuova">
          <p>Eliminare “{{ nome }}” con tutti i suoi filtri? Non si può annullare.</p>
          <div class="coppia">
            <button type="button" class="secondario" :disabled="inCorso"
                    @click="daConfermare = false">No, tienila</button>
            <button type="button" class="principale pericolo" :disabled="inCorso" @click="elimina">Elimina</button>
          </div>
        </div>
      </template>
    </div>

    <div v-if="modificata || nuova" class="azioni">
      <p v-if="errore" class="errore" role="alert">{{ errore }}</p>
      <button type="button" class="testuale" :disabled="inCorso" @click="annulla">Annulla</button>
      <button class="principale" :disabled="inCorso">{{ nuova ? 'Crea la ricerca' : 'Salva' }}</button>
    </div>
    <p v-else-if="errore" class="errore" role="alert">{{ errore }}</p>
    <p v-else-if="esito" class="esito" role="status">{{ esito }}</p>
  </form>
</template>
