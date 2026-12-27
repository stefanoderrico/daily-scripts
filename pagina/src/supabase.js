import { createClient } from '@supabase/supabase-js'
import configurazione from '../../supabase.json'

// null finché non si compila supabase.json
export const supabase = configurazione.url
  ? createClient(configurazione.url, configurazione.chiave_pubblica)
  : null
