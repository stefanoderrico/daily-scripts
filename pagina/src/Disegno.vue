<script setup>
import { computed } from 'vue'

// Il disegno dell'oggetto cercato, scelto dal nome della ricerca. Per tutti gli altri c'è un cartellino.
const props = defineProps({ nome: { type: String, required: true } })
const oggetto = computed(() => props.nome.toLowerCase().match(/macbook|ipad|ps5/)?.[0])
</script>

<template>
  <svg class="disegno" viewBox="0 0 96 72" aria-hidden="true">
    <g v-if="oggetto === 'macbook'">
      <rect x="17" y="10" width="62" height="43" rx="4" fill="#33404f" />
      <rect x="20" y="13" width="56" height="37" rx="1.5" fill="#4f8df0" />
      <path d="M20 38c12-12 22 4 34-6s16-8 22-6v22.5a1.5 1.5 0 0 1-1.5 1.5h-53a1.5 1.5 0 0 1-1.5-1.5z"
            fill="#8fc0ff" />
      <path d="M20 45c14-7 26 3 38-2s14-4 18-3v8.5a1.5 1.5 0 0 1-1.5 1.5h-53a1.5 1.5 0 0 1-1.5-1.5z"
            fill="#fff" opacity=".75" />
      <path d="M43 13h10v1.5a1.5 1.5 0 0 1-1.5 1.5h-7a1.5 1.5 0 0 1-1.5-1.5z" fill="#33404f" />
      <path d="M9 53h78v2.5a4.5 4.5 0 0 1-4.5 4.5h-69A4.5 4.5 0 0 1 9 55.5z" fill="#c3ccd6" />
      <path d="M40 53h16a2.5 2.5 0 0 1-2.5 2.5h-11A2.5 2.5 0 0 1 40 53z" fill="#8c99a8" />
    </g>
    <g v-else-if="oggetto === 'ipad'">
      <rect x="25" y="7" width="40" height="57" rx="5" fill="#33404f" />
      <rect x="28" y="10" width="34" height="51" rx="2.5" fill="#ff8a5c" />
      <circle cx="51" cy="27" r="9" fill="#ffd25e" />
      <path d="M28 44c9-10 17 0 34-9v23.5a2.5 2.5 0 0 1-2.5 2.5h-29a2.5 2.5 0 0 1-2.5-2.5z" fill="#e25b4a" />
      <path d="M28 52c10-6 20 3 34-3v9.5a2.5 2.5 0 0 1-2.5 2.5h-29a2.5 2.5 0 0 1-2.5-2.5z" fill="#a93a4c" />
      <path d="M71 12.5a2.5 2.5 0 0 1 5 0V55l-2.5 7-2.5-7z" fill="#fff" />
      <path d="M71 55h5l-2.5 7z" fill="#8c99a8" />
    </g>
    <g v-else-if="oggetto === 'ps5'">
      <path d="M41 12h14v50H41z" fill="#20253a" />
      <path d="M44 15h1.2v45H44zm6.8 0H52v45h-1.2z" fill="#6f7bff" />
      <path d="M30 5c6 1 11 4 13 10v45c0 3-1 4-4 4h-5c-3 0-4-1-4-4 2-18 2-37 0-55z" fill="#fff" />
      <path d="M66 5c-6 1-11 4-13 10v45c0 3 1 4 4 4h5c3 0 4-1 4-4-2-18-2-37 0-55z" fill="#f4f5fc" />
      <path d="M32.5 33H43v1.8H32.5zm0 4H43v1.8H32.5zm0 4H43v1.8H32.5zM53 33h10.5v1.8H53z
               m0 4h10.5v1.8H53zm0 4h10.5v1.8H53z"
            fill="#20253a" />
      <rect x="35" y="64" width="26" height="3" rx="1.5" fill="#20253a" />
    </g>
    <g v-else>
      <path d="M30 20h36a5 5 0 0 1 5 5v22a5 5 0 0 1-5 5H30L17 39.5a5 5 0 0 1 0-7z" fill="#fff" />
      <circle cx="29" cy="36" r="4" fill="#33404f" />
      <path d="M40 31h22v3.5H40zm0 7.5h14V42H40z" fill="#f2a33a" />
    </g>
  </svg>
</template>
