<script setup>
import { computed, onMounted, ref } from 'vue'
import { FONTI } from './portali.js'
import { supabase } from './supabase.js'

// La riga della tabella che vale per tutto il monitor; null finché non è stata letta.
const props = defineProps({ generali: { type: Object, default: null } })
const emit = defineEmits(['salvati'])

// Il monitor lo riscrive a ogni giro nel ramo "dati", che è pubblico.
const INDIRIZZO = 'https://raw.githubusercontent.com/stefanoderrico/monitor-annunci/dati/salute.json'
const MASSIMO_RITARDO = 20 // minuti: i giri sono ogni 2, ma GitHub può servire una copia vecchia di 5

const salute = ref(null)
const errore = ref(false)
const nonSalvato = ref(false)
const inCorso = ref(false)
const riacceso = ref(false) // da poco, da questa pagina: il primo controllo deve ancora partire

const minuti = computed(() => Math.max(0, Math.round((Date.now() - new Date(salute.value.ultimo_controllo)) / 60000)))
const fermo = computed(() => minuti.value > MASSIMO_RITARDO)
const inPausa = computed(() => props.generali?.attiva === false)
const titolo = computed(() => {
  if (!props.generali) return 'Monitor annunci'
  if (inPausa.value) return 'Monitor in pausa'
  return salute.value && fermo.value && !riacceso.value ? 'Monitor fermo' : 'Monitor attivo'
})
const acceso = (nome) => props.generali?.fonti.includes(nome) ?? true
const guasti = computed(() => Object.entries(salute.value.siti).filter(([nome, guasto]) => guasto && acceso(nome)))
const spenti = computed(() => FONTI.filter((nome) => !acceso(nome)))

function quando(data) {
  const giorno = new Date(data).toDateString() === new Date().toDateString() ? {} : { day: 'numeric', month: 'long' }
  return new Date(data).toLocaleString('it-IT', { ...giorno, hour: '2-digit', minute: '2-digit' })
}

async function carica() {
  errore.value = false
  try {
    const risposta = await fetch(INDIRIZZO, { cache: 'no-store' })
    if (!risposta.ok) throw new Error(risposta.status)
    salute.value = await risposta.json()
  } catch {
    errore.value = true
  }
}

// Si salva subito, senza un pulsante: se non riesce, l'interruttore torna com'era.
async function cambia(riga, interruttore) {
  inCorso.value = true
  const { data, error } = await supabase.from('parametri').update(riga).eq('ricerca', props.generali.ricerca)
    .select().single()
  inCorso.value = false
  nonSalvato.value = Boolean(error)
  if (error) interruttore.checked = !interruttore.checked
  else {
    if ('attiva' in riga) riacceso.value = riga.attiva
    emit('salvati', data)
  }
}

const cambiaFonte = (fonte, interruttore) => cambia({
  fonti: FONTI.filter((altra) => (altra === fonte ? interruttore.checked : acceso(altra))),
}, interruttore)

onMounted(carica)
// Dalla schermata Home del telefono la pagina resta aperta anche per giorni: si aggiorna quando ci si torna.
document.addEventListener('visibilitychange', () => document.visibilityState === 'visible' && carica())
</script>

<template>
  <header class="stato" aria-label="Stato del monitor">
    <div class="testata">
      <h1>{{ titolo }}</h1>
      <input v-if="generali" type="checkbox" role="switch" aria-label="Monitor attivo" :checked="generali.attiva"
             :disabled="inCorso" @change="cambia({ attiva: $event.target.checked }, $event.target)">
    </div>

    <p v-if="inPausa">
      Nessun avviso finché non lo riaccendi. Poi ricevi gli annunci usciti nel frattempo, se sono ancora fra i primi
      risultati.
    </p>
    <template v-else>
      <p v-if="errore">
        Stato del monitor non disponibile. <button class="testuale" @click="carica">Riprova</button>
      </p>
      <p v-else-if="!salute">Controllo lo stato del monitor…</p>
      <p v-else-if="fermo && riacceso">Riacceso: il primo controllo parte entro un paio di minuti.</p>
      <p v-else-if="fermo" class="errore" role="alert">
        Ultimo controllo: {{ quando(salute.ultimo_controllo) }}. Guarda “Dettagli su GitHub”, in fondo.
      </p>
      <p v-else>
        Ultimo controllo {{ minuti < 1 ? 'adesso' : minuti === 1 ? '1 minuto fa' : `${minuti} minuti fa` }}
      </p>
      <template v-if="salute && !fermo">
        <p v-for="[nome, guasto] in guasti" :key="nome" class="errore">
          {{ nome }} non risponde. Primo errore: {{ quando(guasto.dal) }}
        </p>
      </template>

      <div v-if="generali" class="scelte">
        <label v-for="fonte in FONTI" :key="fonte">
          <input type="checkbox" :checked="acceso(fonte)" :disabled="inCorso"
                 @change="cambiaFonte(fonte, $event.target)"> {{ fonte }}
        </label>
      </div>
      <p v-if="spenti.length" class="nota">
        {{ spenti.length === FONTI.length ? 'Tutti i portali sono spenti: nessun avviso.'
          : `Per tutte le ricerche, spento: ${spenti.join(' e ')}.` }}
      </p>
    </template>
    <p v-if="nonSalvato" class="errore" role="alert">Modifica non salvata. Controlla la connessione e riprova.</p>
  </header>
</template>
