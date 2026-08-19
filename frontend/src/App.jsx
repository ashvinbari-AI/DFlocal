import { useCallback, useEffect, useState } from 'react'
import ReactMarkdown from 'react-markdown'
import './App.css'

const PROMPT_PLACEHOLDER = `तुम्ही एक वरिष्ठ राजकीय मीडिया विश्लेषक आहात.

फक्त खाली दिलेल्या दस्तऐवजातील माहितीचा वापर करा.
"{query}" संदर्भातील बातम्यांचा दैनिक ब्रीफिंग अहवाल तयार करा.

=========================
DATA
=========================

{context}`

// Attaches the site password (once unlocked, cached in localStorage) to
// every API call so the backend's own check — not just this UI — is what
// actually keeps the app private once it's deployed somewhere public.
function apiFetch(path, options = {}) {
  const sitePassword = localStorage.getItem('sitePassword') || ''
  return fetch(path, {
    ...options,
    headers: {
      ...(options.headers || {}),
      'X-Site-Password': sitePassword,
    },
  })
}

export default function App() {
  // Site-wide gate — shown before anything else in the app
  const [siteChecking, setSiteChecking] = useState(true)
  const [siteUnlocked, setSiteUnlocked] = useState(false)
  const [siteLoginPassword, setSiteLoginPassword] = useState('')
  const [siteLoginError, setSiteLoginError] = useState('')
  const [siteLoggingIn, setSiteLoggingIn] = useState(false)

  const [clients, setClients] = useState([])
  const [clientId, setClientId] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [result, setResult] = useState(null)
  const [showChunks, setShowChunks] = useState(false)
  const [pdfDownloading, setPdfDownloading] = useState(false)
  const [pdfError, setPdfError] = useState('')

  // Admin — password popup, then full-screen settings
  const [adminOpen, setAdminOpen] = useState(false)
  const [password, setPassword] = useState('')
  const [settingsOpen, setSettingsOpen] = useState(false)
  const [section, setSection] = useState('dashboard')

  // Delete-all (Pinecone data)
  const [confirmDelete, setConfirmDelete] = useState(false)
  const [deleteStatus, setDeleteStatus] = useState(null)
  const [deleting, setDeleting] = useState(false)

  // Add-client
  const [newName, setNewName] = useState('')
  const [newQuery, setNewQuery] = useState('')
  const [newPrompt, setNewPrompt] = useState('')
  const [addStatus, setAddStatus] = useState(null)
  const [adding, setAdding] = useState(false)

  // Manage / delete individual clients
  const [deletingClientId, setDeletingClientId] = useState(null)
  const [clientActionStatus, setClientActionStatus] = useState(null)

  // Edit client
  const [editingClientId, setEditingClientId] = useState(null)
  const [editLoading, setEditLoading] = useState(false)
  const [editName, setEditName] = useState('')
  const [editQuery, setEditQuery] = useState('')
  const [editPrompt, setEditPrompt] = useState('')
  const [editStatus, setEditStatus] = useState(null)
  const [saving, setSaving] = useState(false)

  const fetchClients = useCallback(() => {
    return apiFetch('/api/clients')
      .then((r) => r.json())
      .then((data) => {
        setClients(data)
        setClientId((current) => (data.some((c) => c.id === current) ? current : data[0]?.id || ''))
        return data
      })
      .catch(() => setError('क्लायंट यादी लोड करता आली नाही.'))
  }, [])

  // On first load, if a site password is already cached, re-validate it
  // against the server rather than trusting it blindly (it may have been
  // rotated or the cached value corrupted).
  useEffect(() => {
    const stored = localStorage.getItem('sitePassword')

    if (!stored) {
      setSiteChecking(false)
      return
    }

    fetch('/api/site/verify', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ password: stored }),
    })
      .then((r) => {
        if (r.ok) {
          setSiteUnlocked(true)
        } else {
          localStorage.removeItem('sitePassword')
        }
      })
      .catch(() => {})
      .finally(() => setSiteChecking(false))
  }, [])

  useEffect(() => {
    if (siteUnlocked) fetchClients()
  }, [siteUnlocked, fetchClients])

  async function handleSiteLogin(e) {
    e.preventDefault()
    setSiteLoggingIn(true)
    setSiteLoginError('')

    try {
      const res = await fetch('/api/site/verify', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ password: siteLoginPassword }),
      })

      if (res.ok) {
        localStorage.setItem('sitePassword', siteLoginPassword)
        setSiteUnlocked(true)
      } else {
        setSiteLoginError('चुकीचा पासवर्ड.')
      }
    } catch {
      setSiteLoginError('सर्व्हरशी संपर्क होऊ शकला नाही.')
    } finally {
      setSiteLoggingIn(false)
    }
  }

  async function handleSearch() {
    if (!clientId) return

    setLoading(true)
    setError('')
    setResult(null)

    try {
      const res = await apiFetch('/api/search', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ client_id: clientId }),
      })

      if (!res.ok) {
        throw new Error('शोध अयशस्वी झाला.')
      }

      const data = await res.json()
      setResult(data)
    } catch (err) {
      setError(err.message || 'काहीतरी चूक झाली.')
    } finally {
      setLoading(false)
    }
  }

  async function handleDownloadPdf() {
    if (!result) return

    setPdfDownloading(true)
    setPdfError('')

    try {
      const res = await apiFetch('/api/pdf', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          client_name: result.client_name,
          query: result.query,
          answer: result.answer,
        }),
      })

      if (!res.ok) {
        throw new Error('PDF तयार करता आला नाही.')
      }

      const blob = await res.blob()
      const url = URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      a.download = `${result.client_name} - Media Briefing.pdf`
      document.body.appendChild(a)
      a.click()
      a.remove()
      URL.revokeObjectURL(url)
    } catch (err) {
      setPdfError(err.message || 'PDF डाउनलोड करताना त्रुटी आली.')
    } finally {
      setPdfDownloading(false)
    }
  }

  async function handleDeleteAllData() {
    setDeleting(true)
    setDeleteStatus(null)

    try {
      const res = await apiFetch('/api/admin/delete', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ password }),
      })

      const data = await res.json()

      if (!res.ok) {
        setDeleteStatus({ ok: false, message: data.detail || 'चुकीचा पासवर्ड.' })
      } else {
        setDeleteStatus({ ok: true, message: data.message })
        setConfirmDelete(false)
      }
    } catch {
      setDeleteStatus({ ok: false, message: 'सर्व्हरशी संपर्क होऊ शकला नाही.' })
    } finally {
      setDeleting(false)
    }
  }

  async function handleAddClient() {
    setAdding(true)
    setAddStatus(null)

    try {
      const res = await apiFetch('/api/clients', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          password,
          name: newName,
          query: newQuery,
          prompt_template: newPrompt,
        }),
      })

      const data = await res.json()

      if (!res.ok) {
        setAddStatus({ ok: false, message: data.detail || 'क्लायंट जोडता आला नाही.' })
      } else {
        setAddStatus({ ok: true, message: `"${data.name}" क्लायंट यशस्वीरित्या जोडला गेला.` })
        setNewName('')
        setNewQuery('')
        setNewPrompt('')
        await fetchClients()
      }
    } catch {
      setAddStatus({ ok: false, message: 'सर्व्हरशी संपर्क होऊ शकला नाही.' })
    } finally {
      setAdding(false)
    }
  }

  async function handleDeleteClient(id, name) {
    if (!window.confirm(`"${name}" हा क्लायंट कायमचा हटवायचा आहे का?`)) return

    setDeletingClientId(id)
    setClientActionStatus(null)

    try {
      const res = await apiFetch(`/api/clients/${id}/delete`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ password }),
      })

      const data = await res.json()

      if (!res.ok) {
        setClientActionStatus({ ok: false, message: data.detail || 'क्लायंट हटवता आला नाही.' })
      } else {
        setClientActionStatus({ ok: true, message: `"${name}" हटवला गेला.` })
        await fetchClients()
      }
    } catch {
      setClientActionStatus({ ok: false, message: 'सर्व्हरशी संपर्क होऊ शकला नाही.' })
    } finally {
      setDeletingClientId(null)
    }
  }

  async function handleStartEdit(id) {
    setEditingClientId(id)
    setEditLoading(true)
    setEditStatus(null)
    setSection('edit')

    try {
      const res = await apiFetch(`/api/clients/${id}/get`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ password }),
      })

      const data = await res.json()

      if (!res.ok) {
        setEditStatus({ ok: false, message: data.detail || 'क्लायंट लोड करता आला नाही.' })
      } else {
        setEditName(data.name)
        setEditQuery(data.query)
        setEditPrompt(data.prompt_template)
      }
    } catch {
      setEditStatus({ ok: false, message: 'सर्व्हरशी संपर्क होऊ शकला नाही.' })
    } finally {
      setEditLoading(false)
    }
  }

  async function handleUpdateClient() {
    if (!editingClientId) return

    setSaving(true)
    setEditStatus(null)

    try {
      const res = await apiFetch(`/api/clients/${editingClientId}/update`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          password,
          name: editName,
          query: editQuery,
          prompt_template: editPrompt,
        }),
      })

      const data = await res.json()

      if (!res.ok) {
        setEditStatus({ ok: false, message: data.detail || 'क्लायंट अपडेट करता आला नाही.' })
      } else {
        await fetchClients()
        setSection('manage')
        setClientActionStatus({ ok: true, message: `"${data.name}" यशस्वीरित्या अपडेट केला गेला.` })
      }
    } catch {
      setEditStatus({ ok: false, message: 'सर्व्हरशी संपर्क होऊ शकला नाही.' })
    } finally {
      setSaving(false)
    }
  }

  function closeAdmin() {
    setAdminOpen(false)
    setPassword('')
  }

  function closeSettings() {
    setSettingsOpen(false)
    setSection('dashboard')
    setPassword('')
    setDeleteStatus(null)
    setAddStatus(null)
    setClientActionStatus(null)
    setConfirmDelete(false)
    setEditingClientId(null)
    setEditStatus(null)
  }

  function handlePasswordChange(e) {
    const value = e.target.value
    setPassword(value)

    if (value === '1234') {
      setAdminOpen(false)
      setSettingsOpen(true)
    }
  }

  const passwordCorrect = password === '1234'
  const canAddClient = newName.trim() && newPrompt.includes('{query}') && newPrompt.includes('{context}')

  // Nothing renders until we know whether a cached site password is
  // still valid — avoids a flash of the login form on every reload.
  if (siteChecking) {
    return <div className="admin-login-screen" />
  }

  if (!siteUnlocked) {
    return (
      <div className="admin-login-screen">
        <form className="admin-login-card" onSubmit={handleSiteLogin}>
          <div className="admin-login-icon">🔒</div>
          <h1>मराठी न्यूज शोध सहाय्यक</h1>
          <p className="admin-login-subtitle">प्रवेश करण्यासाठी पासवर्ड टाका</p>

          <input
            type="password"
            className="select"
            autoFocus
            value={siteLoginPassword}
            onChange={(e) => {
              setSiteLoginPassword(e.target.value)
              setSiteLoginError('')
            }}
            placeholder="••••"
          />

          {siteLoginError && <p className="error">{siteLoginError}</p>}

          <button type="submit" className="btn-primary" disabled={siteLoggingIn}>
            {siteLoggingIn ? 'तपासत आहे...' : 'प्रवेश करा'}
          </button>
        </form>
      </div>
    )
  }

  return (
    <div className="page">
      <header className="hero">
        <button className="admin-trigger" onClick={() => setAdminOpen(true)}>
          ⚙️ Admin
        </button>
        <div className="hero-inner">
          <span className="hero-badge">📰 Media Intelligence</span>
          <h1>मराठी न्यूज शोध सहाय्यक</h1>
          <p className="subtitle">Pinecone + Gemini आधारित दैनिक राजकीय मीडिया ब्रीफिंग प्रणाली</p>
        </div>
      </header>

      <main className="container">
        <section className="card">
          <div className="card-head">
            <h2>🔍 शोध सुरू करा</h2>
          </div>

          <label className="label" htmlFor="client-select">
            क्लायंट निवडा
          </label>
          <select
            id="client-select"
            className="select"
            value={clientId}
            onChange={(e) => setClientId(e.target.value)}
          >
            {clients.length === 0 && <option value="">लोड होत आहे...</option>}
            {clients.map((c) => (
              <option key={c.id} value={c.id}>
                {c.name}
              </option>
            ))}
          </select>

          <button className="btn-primary" onClick={handleSearch} disabled={loading || !clientId}>
            {loading ? (
              <>
                <span className="spinner" /> शोध सुरू आहे...
              </>
            ) : (
              '▶️ Start'
            )}
          </button>

          {error && <p className="error">{error}</p>}
        </section>

        {result && (
          <section className="card">
            <div className="card-head">
              <h2>📄 {result.client_name} — उत्तर</h2>
              <span className="pill">{result.chunk_count} chunks</span>
            </div>

            <div className="markdown">
              <ReactMarkdown>{result.answer}</ReactMarkdown>
            </div>

            <div className="result-actions">
              <button className="btn-secondary" onClick={() => setShowChunks((v) => !v)}>
                {showChunks ? '▲ Retrieved Chunks लपवा' : '▼ Retrieved Chunks दाखवा'}
              </button>

              <button
                className="btn-pdf"
                onClick={handleDownloadPdf}
                disabled={pdfDownloading}
              >
                {pdfDownloading ? (
                  <>
                    <span className="spinner" /> तयार होत आहे...
                  </>
                ) : (
                  '📄 PDF Download'
                )}
              </button>
            </div>

            {pdfError && <p className="error">{pdfError}</p>}

            {showChunks && (
              <div className="chunks">
                {result.documents.map((doc, i) => (
                  <div key={i} className="chunk">
                    <h3>
                      {i + 1}. {doc.heading}
                    </h3>
                    <p className="chunk-meta">Page : {doc.page}</p>
                    <p className="chunk-text">{doc.text}</p>
                  </div>
                ))}
              </div>
            )}
          </section>
        )}
      </main>

      <footer className="footer">Loksatta Media Briefing — internal tool</footer>

      {adminOpen && (
        <div className="modal-backdrop" onClick={closeAdmin}>
          <div className="modal" onClick={(e) => e.stopPropagation()}>
            <div className="modal-header">
              <h2>⚙️ प्रशासक विभाग (Admin)</h2>
              <button className="modal-close" onClick={closeAdmin} aria-label="Close">
                ✕
              </button>
            </div>

            <div className="modal-body">
              <label className="label" htmlFor="admin-password">
                पासवर्ड टाका
              </label>
              <input
                id="admin-password"
                type="password"
                className="select"
                autoFocus
                value={password}
                onChange={handlePasswordChange}
                placeholder="••••"
              />
              {password && !passwordCorrect && <p className="error">चुकीचा पासवर्ड.</p>}
            </div>
          </div>
        </div>
      )}

      {settingsOpen && (
        <div className="admin-page">
          <aside className="admin-sidebar">
            <div className="admin-sidebar-brand">
              <span>⚙️</span> Admin Panel
            </div>

            <nav className="admin-nav">
              <button
                className={`admin-nav-item${section === 'dashboard' ? ' active' : ''}`}
                onClick={() => setSection('dashboard')}
              >
                <span className="admin-nav-icon">📊</span> डॅशबोर्ड
              </button>
              <button
                className={`admin-nav-item${section === 'add' ? ' active' : ''}`}
                onClick={() => setSection('add')}
              >
                <span className="admin-nav-icon">➕</span> नवीन क्लायंट जोडा
              </button>
              <button
                className={`admin-nav-item${section === 'manage' ? ' active' : ''}`}
                onClick={() => setSection('manage')}
              >
                <span className="admin-nav-icon">📋</span> क्लायंट व्यवस्थापन
              </button>
              <button
                className={`admin-nav-item${section === 'delete' ? ' active' : ''}`}
                onClick={() => setSection('delete')}
              >
                <span className="admin-nav-icon">🗑️</span> डेटा डिलीट करा
              </button>
            </nav>

            <button className="admin-exit" onClick={closeSettings}>
              ⬅ मुख्य पानावर परत जा
            </button>
          </aside>

          <div className="admin-main">
            {section === 'dashboard' && (
              <>
                <div className="admin-main-header">
                  <h1>डॅशबोर्ड</h1>
                </div>

                <div className="admin-stats">
                  <div className="admin-stat">
                    <span className="admin-stat-value">{clients.length}</span>
                    <span className="admin-stat-label">एकूण क्लायंट</span>
                  </div>
                </div>

                <div className="admin-dashboard-grid">
                  <button className="admin-dashboard-card" onClick={() => setSection('add')}>
                    <span className="icon">➕</span>
                    <h3>नवीन क्लायंट जोडा</h3>
                    <p>नाव, शोध विषय आणि Prompt टेम्प्लेट देऊन नवीन क्लायंट तयार करा.</p>
                  </button>

                  <button className="admin-dashboard-card" onClick={() => setSection('manage')}>
                    <span className="icon">📋</span>
                    <h3>क्लायंट व्यवस्थापन</h3>
                    <p>सर्व क्लायंट पहा आणि आवश्यक असल्यास एखादा क्लायंट हटवा.</p>
                  </button>

                  <button className="admin-dashboard-card danger" onClick={() => setSection('delete')}>
                    <span className="icon">🗑️</span>
                    <h3>डेटा डिलीट करा</h3>
                    <p>Pinecone Index मधील सर्व बातम्यांचा डेटा कायमचा हटवा.</p>
                  </button>
                </div>
              </>
            )}

            {section === 'add' && (
              <>
                <div className="admin-main-header">
                  <h1>➕ नवीन क्लायंट जोडा</h1>
                  <button className="btn-secondary" onClick={() => setSection('dashboard')}>
                    ← डॅशबोर्ड
                  </button>
                </div>

                <div className="admin-panel">
                  <label className="label" htmlFor="new-name">
                    क्लायंटचे नाव
                  </label>
                  <input
                    id="new-name"
                    className="select"
                    value={newName}
                    onChange={(e) => setNewName(e.target.value)}
                    placeholder="उदा. देवेंद्र फडणवीस"
                  />

                  <label className="label" htmlFor="new-query">
                    शोध विषय (रिकामे ठेवल्यास नाव वापरले जाईल)
                  </label>
                  <input
                    id="new-query"
                    className="select"
                    value={newQuery}
                    onChange={(e) => setNewQuery(e.target.value)}
                    placeholder="उदा. देवेंद्र फडणवीस"
                  />

                  <label className="label" htmlFor="new-prompt">
                    Prompt टेम्प्लेट — यात <code>{'{query}'}</code> आणि <code>{'{context}'}</code>{' '}
                    हे दोन्ही असणे आवश्यक आहे
                  </label>
                  <textarea
                    id="new-prompt"
                    className="textarea"
                    value={newPrompt}
                    onChange={(e) => setNewPrompt(e.target.value)}
                    placeholder={PROMPT_PLACEHOLDER}
                    rows={14}
                  />

                  <button
                    className="btn-success"
                    disabled={!canAddClient || adding}
                    onClick={handleAddClient}
                  >
                    {adding ? 'जोडले जात आहे...' : '➕ क्लायंट जोडा'}
                  </button>

                  {addStatus && (
                    <p className={addStatus.ok ? 'success' : 'error'}>{addStatus.message}</p>
                  )}
                </div>
              </>
            )}

            {section === 'manage' && (
              <>
                <div className="admin-main-header">
                  <h1>📋 क्लायंट व्यवस्थापन</h1>
                  <button className="btn-secondary" onClick={() => setSection('dashboard')}>
                    ← डॅशबोर्ड
                  </button>
                </div>

                <div className="admin-panel">
                  <div className="client-list">
                    {clients.length === 0 && <p className="chunk-meta">कोणतेही क्लायंट नाहीत.</p>}
                    {clients.map((c) => (
                      <div className="client-row" key={c.id}>
                        <span>{c.name}</span>
                        <div className="client-row-actions">
                          <button
                            className="btn-edit-outline"
                            onClick={() => handleStartEdit(c.id)}
                          >
                            ✏️ एडिट
                          </button>
                          <button
                            className="btn-danger-outline"
                            disabled={deletingClientId === c.id}
                            onClick={() => handleDeleteClient(c.id, c.name)}
                          >
                            {deletingClientId === c.id ? '...' : '🗑️ हटवा'}
                          </button>
                        </div>
                      </div>
                    ))}
                  </div>

                  {clientActionStatus && (
                    <p className={clientActionStatus.ok ? 'success' : 'error'}>
                      {clientActionStatus.message}
                    </p>
                  )}
                </div>
              </>
            )}

            {section === 'edit' && (
              <>
                <div className="admin-main-header">
                  <h1>✏️ क्लायंट एडिट करा</h1>
                  <button className="btn-secondary" onClick={() => setSection('manage')}>
                    ← क्लायंट व्यवस्थापन
                  </button>
                </div>

                <div className="admin-panel">
                  {editLoading ? (
                    <p className="chunk-meta">लोड होत आहे...</p>
                  ) : (
                    <>
                      <label className="label" htmlFor="edit-name">
                        क्लायंटचे नाव
                      </label>
                      <input
                        id="edit-name"
                        className="select"
                        value={editName}
                        onChange={(e) => setEditName(e.target.value)}
                      />

                      <label className="label" htmlFor="edit-query">
                        शोध विषय (रिकामे ठेवल्यास नाव वापरले जाईल)
                      </label>
                      <input
                        id="edit-query"
                        className="select"
                        value={editQuery}
                        onChange={(e) => setEditQuery(e.target.value)}
                      />

                      <label className="label" htmlFor="edit-prompt">
                        Prompt टेम्प्लेट — यात <code>{'{query}'}</code> आणि <code>{'{context}'}</code>{' '}
                        हे दोन्ही असणे आवश्यक आहे
                      </label>
                      <textarea
                        id="edit-prompt"
                        className="textarea"
                        value={editPrompt}
                        onChange={(e) => setEditPrompt(e.target.value)}
                        rows={14}
                      />

                      <button
                        className="btn-success"
                        disabled={
                          saving ||
                          !editName.trim() ||
                          !editPrompt.includes('{query}') ||
                          !editPrompt.includes('{context}')
                        }
                        onClick={handleUpdateClient}
                      >
                        {saving ? 'जतन होत आहे...' : '💾 जतन करा'}
                      </button>
                    </>
                  )}

                  {editStatus && (
                    <p className={editStatus.ok ? 'success' : 'error'}>{editStatus.message}</p>
                  )}
                </div>
              </>
            )}

            {section === 'delete' && (
              <>
                <div className="admin-main-header">
                  <h1>🗑️ डेटा डिलीट करा</h1>
                  <button className="btn-secondary" onClick={() => setSection('dashboard')}>
                    ← डॅशबोर्ड
                  </button>
                </div>

                <div className="admin-panel danger">
                  <p className="warning">
                    ⚠️ हे बटण Pinecone Index मधील सर्व डेटा कायमचा हटवेल. ही क्रिया परत करता येणार नाही.
                  </p>

                  <label className="checkbox-label">
                    <input
                      type="checkbox"
                      checked={confirmDelete}
                      onChange={(e) => setConfirmDelete(e.target.checked)}
                    />
                    मला खात्री आहे, सर्व डेटा हटवायचा आहे.
                  </label>

                  <button
                    className="btn-danger"
                    disabled={!confirmDelete || deleting}
                    onClick={handleDeleteAllData}
                  >
                    {deleting ? 'हटवले जात आहे...' : '🗑️ सर्व डेटा हटवा (Delete All)'}
                  </button>

                  {deleteStatus && (
                    <p className={deleteStatus.ok ? 'success' : 'error'}>{deleteStatus.message}</p>
                  )}
                </div>
              </>
            )}
          </div>
        </div>
      )}
    </div>
  )
}
