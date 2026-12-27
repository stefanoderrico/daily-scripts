<script setup>
import { ref } from 'vue'
import { supabase } from './supabase.js'

const email = ref('')
const password = ref('')
const errore = ref('')
const inCorso = ref(false)

async function accedi() {
  inCorso.value = true
  errore.value = ''
  const { error } = await supabase.auth.signInWithPassword({ email: email.value, password: password.value })
  if (error) {
    errore.value = error.code === 'invalid_credentials'
      ? 'Email o password non corrette.'
      : 'Accesso non riuscito. Controlla la connessione e riprova.'
  }
  inCorso.value = false
}
</script>

<template>
  <form class="scheda" @submit.prevent="accedi">
    <label>Email <input v-model="email" type="email" autocomplete="username" required></label>
    <label>Password <input v-model="password" type="password" autocomplete="current-password" required></label>
    <p v-if="errore" class="errore" role="alert">{{ errore }}</p>
    <button class="principale" :disabled="inCorso">Accedi</button>
  </form>
</template>
