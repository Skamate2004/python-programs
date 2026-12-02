import { useEffect, useState } from 'react'
import { ArrowDownRight, ArrowUpRight, Boxes, CircleDollarSign, ClipboardList, Package, Plus, RefreshCw, Search, X } from 'lucide-react'
import './App.css'

const emptyForm = { name: '', description: '', price: '', quantity: '' }
const numberFormat = new Intl.NumberFormat(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })

function errorMessage(data, fallback) {
  if (typeof data?.detail === 'string') return data.detail
  if (Array.isArray(data?.detail)) return data.detail.map((error) => error.msg).join(', ')
  return fallback
}

function App() {
  const [products, setProducts] = useState([])
  const [loading, setLoading] = useState(true)
  const [loadError, setLoadError] = useState('')
  const [search, setSearch] = useState('')
  const [filter, setFilter] = useState('all')
  const [showForm, setShowForm] = useState(false)
  const [form, setForm] = useState(emptyForm)
  const [formError, setFormError] = useState('')
  const [saving, setSaving] = useState(false)

  function loadProducts(signal) {
    return fetch('/products/', { signal })
      .then((response) => {
        if (!response.ok) throw new Error('Unable to load products.')
        return response.json()
      })
      .then(setProducts)
      .catch((error) => {
        if (error.name !== 'AbortError') setLoadError('Unable to connect to the product API. Check that the server is running and try again.')
      })
      .finally(() => {
        if (!signal?.aborted) setLoading(false)
      })
  }

  function refreshProducts() {
    setLoading(true)
    setLoadError('')
    return loadProducts()
  }

  useEffect(() => {
    const controller = new AbortController()
    loadProducts(controller.signal)
    return () => controller.abort()
  }, [])

  async function handleSubmit(event) {
    event.preventDefault()
    const name = form.name.trim()
    if (name.length < 2) {
      setFormError('Product name must be at least 2 characters.')
      return
    }
    setSaving(true)
    setFormError('')
    try {
      const response = await fetch('/products/', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ name, description: form.description.trim() || null, price: Number(form.price), quantity: Number(form.quantity) }),
      })
      if (!response.ok) {
        const data = await response.json().catch(() => null)
        throw new Error(errorMessage(data, 'Unable to add product. Please try again.'))
      }
      setShowForm(false)
      setForm(emptyForm)
      await refreshProducts()
    } catch (error) {
      setFormError(error.message === 'Failed to fetch' ? 'Unable to connect to the product API.' : error.message)
    } finally {
      setSaving(false)
    }
  }

  const visibleProducts = products.filter((product) => {
    const matchesSearch = `${product.name} ${product.description || ''}`.toLowerCase().includes(search.trim().toLowerCase())
    return matchesSearch && (filter === 'all' || (filter === 'in-stock' ? product.quantity > 0 : product.quantity === 0))
  })
  const totalUnits = products.reduce((sum, product) => sum + product.quantity, 0)
  const inventoryValue = products.reduce((sum, product) => sum + product.price * product.quantity, 0)
  const outOfStock = products.filter((product) => product.quantity === 0).length

  return (
    <div className="app-shell">
      <header className="topbar">
        <div className="brand"><span className="brand-mark"><Boxes size={20} strokeWidth={2} /></span><span>stockroom<span className="brand-dot">.</span></span></div>
        <div className="topbar-right"><span className="workspace-label">WORKSPACE</span><span className="workspace-name">Product inventory</span><span className="avatar">S</span></div>
      </header>
      <main className="main-content">
        <div className="breadcrumb"><span>Workspace</span><span>/</span><strong>Products</strong></div>
        <div className="page-heading">
          <div><div className="eyebrow"><span className="eyebrow-dot" /> INVENTORY OVERVIEW</div><h1>Products</h1><p>Keep track of everything in your catalog.</p></div>
          <button className="primary-button" onClick={() => { setFormError(''); setShowForm(true) }}><Plus size={17} /> Add product</button>
        </div>
        <section className="stats" aria-label="Inventory overview">
          <div className="stat"><div className="stat-label"><span>Total products</span><span className="stat-icon mint"><Package size={17} /></span></div><div className="stat-value">{loading ? '—' : products.length.toLocaleString()}</div><div className="stat-note"><span className="note-dot green" /> Products in catalog</div></div>
          <div className="stat"><div className="stat-label"><span>Units in stock</span><span className="stat-icon blue"><Boxes size={17} /></span></div><div className="stat-value">{loading ? '—' : totalUnits.toLocaleString()}</div><div className="stat-note"><ArrowUpRight size={14} /> Across all products</div></div>
          <div className="stat"><div className="stat-label"><span>Inventory value</span><span className="stat-icon peach"><CircleDollarSign size={17} /></span></div><div className="stat-value">{loading ? '—' : numberFormat.format(inventoryValue)}</div><div className="stat-note"><ArrowDownRight size={14} /> At discounted prices</div></div>
          <div className="stat"><div className="stat-label"><span>Out of stock</span><span className="stat-icon rose"><ClipboardList size={17} /></span></div><div className="stat-value">{loading ? '—' : outOfStock.toLocaleString()}</div><div className="stat-note"><span className="note-dot orange" /> Products with no units</div></div>
        </section>
        <section className="catalog" aria-labelledby="catalog-heading">
          <div className="catalog-heading"><div><div className="section-kicker">YOUR INVENTORY</div><div className="catalog-title"><h2 id="catalog-heading">Product catalog</h2><span className="count-badge">{products.length}</span></div><p>A complete list of your products and their stock levels.</p></div><button className="icon-button" onClick={refreshProducts} disabled={loading} aria-label="Refresh products" title="Refresh products"><RefreshCw size={17} /></button></div>
          <div className="toolbar"><div className="tabs" aria-label="Filter products"><button className={filter === 'all' ? 'active' : ''} onClick={() => setFilter('all')}>All products</button><button className={filter === 'in-stock' ? 'active' : ''} onClick={() => setFilter('in-stock')}>In stock</button><button className={filter === 'out-of-stock' ? 'active' : ''} onClick={() => setFilter('out-of-stock')}>Out of stock</button></div><label className="search"><Search size={16} /><span className="sr-only">Search products</span><input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search products..." /></label></div>
          {loadError ? <div className="state-message error-message" role="alert"><strong>Could not load products</strong><span>{loadError}</span><button className="secondary-button" onClick={refreshProducts}>Try again</button></div> : loading ? <div className="state-message">Loading products...</div> : visibleProducts.length === 0 ? <div className="state-message"><span className="empty-icon"><Package size={22} /></span><strong>{products.length ? 'No matching products' : 'Your catalog is empty'}</strong><span>{products.length ? 'Try a different search or stock filter.' : 'Add your first product to get started.'}</span>{!products.length && <button className="secondary-button" onClick={() => setShowForm(true)}><Plus size={15} /> Add product</button>}</div> : <div className="table-wrap"><table><thead><tr><th>PRODUCT</th><th>PRODUCT ID</th><th>PRICE <span className="th-note">10% OFF</span></th><th>QUANTITY</th><th>STATUS</th></tr></thead><tbody>{visibleProducts.map((product) => <tr key={product.id}><td><div className="product-cell"><span className="product-icon"><Package size={18} /></span><span className="product-text"><strong>{product.name}</strong><span>{product.description || 'No description'}</span></span></div></td><td className="muted-cell">#{String(product.id).padStart(4, '0')}</td><td className="price-cell">{numberFormat.format(product.price)}</td><td className="muted-cell">{product.quantity.toLocaleString()} units</td><td><span className={`status ${product.quantity > 0 ? 'status-stock' : 'status-out'}`}><span className="note-dot" />{product.quantity > 0 ? 'In stock' : 'Out of stock'}</span></td></tr>)}</tbody></table></div>}
          {!loading && !loadError && <div className="table-footer">Showing <strong>{visibleProducts.length}</strong> of <strong>{products.length}</strong> products <span>Prices reflect a 10% discount</span></div>}
        </section>
        <footer className="footer"><span>STOCKROOM <span className="brand-dot">/</span> INVENTORY</span><span>Product management, made simple.</span></footer>
      </main>
      {showForm && <div className="modal-backdrop" onClick={(event) => { if (event.target === event.currentTarget && !saving) setShowForm(false) }}><section className="modal" role="dialog" aria-modal="true" aria-labelledby="form-heading"><div className="modal-header"><div><div className="section-kicker">YOUR INVENTORY</div><h2 id="form-heading">Add a product</h2><p>Enter the details for your new product.</p></div><button className="icon-button" onClick={() => setShowForm(false)} disabled={saving} aria-label="Close" title="Close"><X size={18} /></button></div><form onSubmit={handleSubmit}><label>Product name <span>*</span><input autoFocus required minLength={2} maxLength={100} value={form.name} onChange={(event) => setForm({ ...form, name: event.target.value })} placeholder="e.g. Studio notebook" /></label><label>Description <span className="optional">Optional</span><textarea maxLength={255} rows={3} value={form.description} onChange={(event) => setForm({ ...form, description: event.target.value })} placeholder="A few details about this product" /></label><div className="form-row"><label>Price <span>*</span><input type="number" required min="0.01" step="0.01" value={form.price} onChange={(event) => setForm({ ...form, price: event.target.value })} placeholder="0.00" /></label><label>Quantity <span>*</span><input type="number" required min="0" step="1" value={form.quantity} onChange={(event) => setForm({ ...form, quantity: event.target.value })} placeholder="0" /></label></div>{formError && <p className="form-error" role="alert">{formError}</p>}<div className="modal-actions"><button type="button" className="secondary-button" onClick={() => setShowForm(false)} disabled={saving}>Cancel</button><button className="primary-button" type="submit" disabled={saving}>{saving ? 'Adding...' : 'Add product'}</button></div></form></section></div>}
    </div>
  )
}

export default App