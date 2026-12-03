import { api as staticApi } from './api.static.js'

// Each browser gets a private workspace id; documents and history are scoped to it on the server.
function workspaceId() {
  let id = localStorage.getItem('askdocs_ws')
  if (!id) {
    id = crypto.randomUUID().replace(/-/g, '')
    localStorage.setItem('askdocs_ws', id)
  }
  return id
}

async function call(path, opts = {}) {
  const res = await fetch('/api' + path, {
    ...opts,
    headers: { 'X-Workspace': workspaceId(), ...(opts.headers || {}) },
  })
  if (res.status === 204) return null
  const data = await res.json().catch(() => ({}))
  if (!res.ok) throw new Error(data.detail || (res.status === 429 ? 'Too many requests, slow down.' : 'Something went wrong.'))
  return data
}

const serverApi = {
  health: () => call('/health'),
  docs: () => call('/documents'),
  upload: (file) => {
    const fd = new FormData()
    fd.append('file', file)
    return call('/documents', { method: 'POST', body: fd })
  },
  sample: () => call('/samples', { method: 'POST' }),
  remove: (id) => call('/documents/' + id, { method: 'DELETE' }),
  ask: (question, document_ids) =>
    call('/ask', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ question, document_ids }) }),
}

export const api = import.meta.env.VITE_STATIC ? staticApi : serverApi
export const isStatic = !!import.meta.env.VITE_STATIC
