import { useState, useEffect, useMemo } from 'react'
import axios from 'axios'
import './App.css'
import CropModal from './CropModal'
import {
  Save, Trash2, CheckCircle, Image as ImageIcon,
  Loader2, Search, Grid, CheckSquare, Square,
  AlertCircle, Wand2, X, Check, ArrowRight, ChevronLeft, ChevronRight, CheckCircle2,
  Scissors
} from 'lucide-react'

const API_BASE = `http://${window.location.hostname}:5000/api`

const safeName = (str) => {
  if (!str) return ''
  return str.replace(/[^a-zA-Z0-9 \-_]/g, '').trim()
}

function App() {
  const [activeTab, setActiveTab] = useState('catalogue')
  const [products, setProducts] = useState([])
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [extractionQueue, setExtractionQueue] = useState(() => {
    try {
      const saved = localStorage.getItem('extractionQueue')
      return saved ? JSON.parse(saved) : []
    } catch (e) { return [] }
  })
  const [isProcessingQueue, setIsProcessingQueue] = useState(false)

  // Filters & State
  const [searchTerm, setSearchTerm] = useState('')
  const [selectedProductIds, setSelectedProductIds] = useState(new Set()) // For Product deletion
  const [selectedImageKeys, setSelectedImageKeys] = useState(new Set()) // For Extraction: "productId::filename"
  const [error, setError] = useState(null)
  const [showResolved, setShowResolved] = useState(false)
  const [filterGender, setFilterGender] = useState('All')
  const [filterCategory, setFilterCategory] = useState('All')
  const [filterBrand, setFilterBrand] = useState('All')

  // Pagination
  const [currentPage, setCurrentPage] = useState(1)
  const itemsPerPage = 50

  const [croppingTarget, setCroppingTarget] = useState(null)
  const [verifyIndex, setVerifyIndex] = useState(0)  // For Verify tab navigation

  const handleCropSave = async (blob) => {
    const formData = new FormData()
    formData.append('file', blob, croppingTarget.filename)
    try {
      const res = await axios.post(`${API_BASE}/upload_temp`, formData)
      if (res.data.success) {
        const newFilename = res.data.filename
        setExtractionQueue(prev => [...prev, {
          id: Date.now() + Math.random(),
          product: croppingTarget.product,
          image: newFilename,
          status: 'pending',
          resultImage: null,
          timestamp: new Date().toLocaleTimeString(),
          isTemp: true
        }])
        alert('Cropped image added to queue')
      }
    } catch (e) {
      console.error(e)
      alert('Failed to upload crop')
    }
    setCroppingTarget(null)
  }

  useEffect(() => {
    fetchProducts()
  }, [])

  useEffect(() => {
    setCurrentPage(1)
  }, [searchTerm, showResolved, filterGender, filterCategory, activeTab])

  // Persist Queue
  useEffect(() => {
    localStorage.setItem('extractionQueue', JSON.stringify(extractionQueue))
  }, [extractionQueue])

  // Queue Processor
  useEffect(() => {
    const processQueue = async () => {
      if (isProcessingQueue) return
      const nextItem = extractionQueue.find(i => i.status === 'pending')
      if (!nextItem) return

      setIsProcessingQueue(true)
      setExtractionQueue(q => q.map(i => i.id === nextItem.id ? { ...i, status: 'processing' } : i))

      try {
        const res = await axios.post(`${API_BASE}/extract_image`, {
          product_id: nextItem.product.id,
          filename: nextItem.image,
          category: nextItem.product.Category || ''  // Send product category
        })

        if (res.data.success) {
          setExtractionQueue(q => q.map(i => i.id === nextItem.id ? {
            ...i,
            status: 'done',
            resultImage: res.data.extracted_filename,
            isTemp: true
          } : i))
        } else {
          throw new Error('Extraction failed')
        }
      } catch (err) {
        setExtractionQueue(q => q.map(i => i.id === nextItem.id ? {
          ...i, status: 'error', error: err.response?.data?.error || err.message
        } : i))
      } finally {
        setIsProcessingQueue(false)
      }
    }
    processQueue()
  }, [extractionQueue, isProcessingQueue])

  // Keyboard navigation for Verify tab
  useEffect(() => {
    const handleKeyDown = (e) => {
      if (activeTab !== 'verify') return

      const vtonProducts = products.filter(p => p['Vton Ready Image Filename'])
      if (vtonProducts.length === 0) return

      if (e.key === 'ArrowRight') {
        e.preventDefault()
        setVerifyIndex(prev => Math.min(vtonProducts.length - 1, prev + 1))
      } else if (e.key === 'ArrowLeft') {
        e.preventDefault()
        setVerifyIndex(prev => Math.max(0, prev - 1))
      }
    }

    window.addEventListener('keydown', handleKeyDown)
    return () => window.removeEventListener('keydown', handleKeyDown)
  }, [activeTab, products, verifyIndex])


  const fetchProducts = async () => {
    setLoading(true)
    try {
      const res = await axios.get(`${API_BASE}/products`)
      setProducts(res.data)
      setError(null)
    } catch (err) {
      setError("Failed to load products.")
    } finally {
      setLoading(false)
    }
  }

  // --- Actions ---

  const handleAddToExtraction = (product, filename, e) => {
    if (e) e.stopPropagation()
    if (!filename) return

    if (extractionQueue.some(i => i.product.id === product.id && i.image === filename)) {
      alert('This image is already in queue.')
      return
    }

    setExtractionQueue(prev => [...prev, {
      id: Date.now() + Math.random(),
      product: product,
      image: filename,
      status: 'pending',
      resultImage: null,
      timestamp: new Date().toLocaleTimeString()
    }])
  }

  const handleBulkExtract = () => {
    if (selectedImageKeys.size === 0) return
    if (!confirm(`Queue ${selectedImageKeys.size} images for extraction?`)) return

    const newItems = []

    selectedImageKeys.forEach(key => {
      const [pId, fname] = key.split('::')
      const product = products.find(p => String(p.id) === pId)

      if (product && fname) {
        newItems.push({
          id: Date.now() + Math.random(),
          product: product,
          image: fname,
          status: 'pending',
          resultImage: null,
          timestamp: new Date().toLocaleTimeString()
        })
      }
    })

    setExtractionQueue(prev => [...prev, ...newItems])
    setActiveTab('extraction')
    setSelectedImageKeys(new Set())
  }

  const handleApproveExtraction = async (item) => {
    try {
      const res = await axios.post(`${API_BASE}/approve_extraction`, {
        product_id: item.product.id,
        temp_filename: item.resultImage,
        source_csv: item.product._source_csv
      })

      if (res.data.success) {
        const finalFilename = res.data.final_filename
        setProducts(prevProducts => prevProducts.map(p => {
          // Safe comparison
          if (String(p.id) === String(item.product.id)) {
            return { ...p, 'Vton Ready Image Filename': finalFilename }
          }
          return p
        }))
        setExtractionQueue(prev => prev.filter(i => i.id !== item.id))
      } else {
        alert('Failed to approve image')
      }
    } catch (err) {
      console.error(err)
      alert('Error approving image')
    }
  }

  const handleRemoveFromQueue = (id) => {
    setExtractionQueue(prev => prev.filter(i => i.id !== id))
  }

  const handleSave = async () => {
    setSaving(true)
    try {
      await axios.post(`${API_BASE}/save_catalogue`, { products })
      await fetchProducts()
      setSelectedImageKeys(new Set())
      alert('CSV Updated Successfully')
    } catch (err) {
      alert('Error updating CSV')
    } finally {
      setSaving(false)
    }
  }

  const handleDeleteProduct = async (productId, sourceCsv) => {
    if (!confirm('Are you sure you want to delete this product? This action cannot be undone.')) return

    try {
      const res = await axios.post(`${API_BASE}/delete_product`, {
        product_ids: [productId],
        source_csv: sourceCsv
      })

      if (res.data.success) {
        setProducts(prev => prev.filter(p => String(p.id) !== String(productId)))
        // Update verify index if needed to prevent out of bounds
        setVerifyIndex(prev => Math.max(0, prev - 1))
      } else {
        alert('Failed to delete product')
      }
    } catch (err) {
      console.error(err)
      alert('Error deleting product')
    }
  }

  const handleDeleteFile = async (product, filename, e) => {
    e.stopPropagation()
    if (!confirm('Permanently delete this extracted file?')) return

    try {
      const res = await axios.post(`${API_BASE}/delete_file`, {
        product_id: product.id,
        filename: filename,
        source_csv: product._source_csv
      })
      if (res.data.success) {
        setProducts(prev => prev.map(p => {
          if (String(p.id) === String(product.id)) {
            if (p['Vton Ready Image Filename'] === filename) {
              return { ...p, 'Vton Ready Image Filename': '' }
            }
          }
          return p
        }))
      }
    } catch (err) {
      alert('Failed to delete file')
    }
  }

  const handleDelete = async (product, e) => {
    if (e) e.stopPropagation()
    if (confirm('Permanently delete product and files?')) {
      try {
        await axios.post(`${API_BASE}/delete_product`, {
          product_id: product.id,
          source_csv: product._source_csv
        })
        setProducts(products.filter(p => p.id !== product.id))

        // Remove from selection if present
        if (selectedProductIds.has(product.id)) {
          const next = new Set(selectedProductIds)
          next.delete(product.id)
          setSelectedProductIds(next)
        }
      } catch (err) {
        console.error(err)
        alert('Failed to delete product')
      }
    }
  }

  const handleBulkDelete = async () => {
    if (confirm(`Permanently delete ${selectedProductIds.size} products?`)) {
      setLoading(true)
      try {
        const toDelete = products.filter(p => selectedProductIds.has(p.id))
        for (const p of toDelete) {
          await axios.post(`${API_BASE}/delete_product`, {
            product_id: p.id,
            source_csv: p._source_csv
          })
        }
        setProducts(products.filter(p => !selectedProductIds.has(p.id)))
        setSelectedProductIds(new Set())
      } catch (err) {
        alert('Error during bulk delete')
      } finally {
        setLoading(false)
      }
    }
  }

  const toggleProductSelection = (id) => {
    const next = new Set(selectedProductIds)
    if (next.has(id)) next.delete(id)
    else next.add(id)
    setSelectedProductIds(next)
  }

  const handleVtonSelect = (productId, filename) => {
    setProducts(prev => prev.map(p => {
      if (String(p.id) === String(productId)) {
        const current = p['Vton Ready Image Filename']
        // Toggle: if clicking same image, deselect it. Otherwise select new.
        const newValue = (current === filename) ? '' : filename
        return { ...p, 'Vton Ready Image Filename': newValue, _pendingSave: true }
      }
      return p
    }))
  }

  const toggleImageSelection = (productId, filename) => {
    const key = `${productId}::${filename}`
    const next = new Set(selectedImageKeys)
    if (next.has(key)) next.delete(key)
    else next.add(key)
    setSelectedImageKeys(next)
  }

  const handleSelectPage = (currentPageProducts) => {
    if (selectedProductIds.size === currentPageProducts.length && currentPageProducts.length > 0) {
      setSelectedProductIds(new Set())
    } else {
      setSelectedProductIds(new Set(currentPageProducts.map(p => p.id)))
    }
  }

  // --- Filtering & Pagination ---

  const uniqueGenders = useMemo(() => {
    const genders = products.map(p => p.Gender).filter(Boolean)
    return ['All', ...new Set(genders)].sort()
  }, [products])

  const uniqueBrands = useMemo(() => {
    const brands = products.map(p => p.Brand).filter(Boolean)
    return ['All', ...new Set(brands)].sort()
  }, [products])

  const categoryStats = useMemo(() => {
    const stats = {}
    products.forEach(p => {
      // Filter by Gender
      if (filterGender !== 'All' && p.Gender !== filterGender) return
      // Filter by Brand
      if (filterBrand !== 'All' && p.Brand !== filterBrand) return

      const cat = p.Category || 'Other'
      if (!stats[cat]) stats[cat] = { total: 0, vton: 0 }
      stats[cat].total++
      if (p['Vton Ready Image Filename']) stats[cat].vton++
    })
    return stats
  }, [products, filterGender, filterBrand])

  const sortedCategories = useMemo(() => {
    return Object.keys(categoryStats).sort()
  }, [categoryStats])

  const filteredProducts = useMemo(() => {
    return products.filter(p => {
      const matchesSearch =
        p.Name?.toLowerCase().includes(searchTerm.toLowerCase()) ||
        p.id?.toString().includes(searchTerm) ||
        p.Brand?.toLowerCase().includes(searchTerm.toLowerCase())

      const hasVton = Boolean(p['Vton Ready Image Filename'])
      const isPendingSave = Boolean(p._pendingSave)
      const isResolved = hasVton && !isPendingSave

      const matchesResolved = (activeTab === 'extracted') ? true : (showResolved ? true : !isResolved)
      const matchesGender = filterGender === 'All' || p.Gender === filterGender
      const matchesCategory = filterCategory === 'All' || p.Category === filterCategory
      const matchesBrand = filterBrand === 'All' || p.Brand === filterBrand

      // Extracted Tab Filter
      if (activeTab === 'extracted') {
        const vton = p['Vton Ready Image Filename']
        if (!vton || !vton.includes('extracted')) return false
      }

      return matchesSearch && matchesResolved && matchesGender && matchesCategory && matchesBrand
    })
  }, [products, searchTerm, showResolved, filterGender, filterCategory, filterBrand, activeTab])

  const paginatedProducts = useMemo(() => {
    const start = (currentPage - 1) * itemsPerPage
    return filteredProducts.slice(start, start + itemsPerPage)
  }, [filteredProducts, currentPage])

  const totalPages = Math.ceil(filteredProducts.length / itemsPerPage)

  const vtonCount = products.filter(p => p['Vton Ready Image Filename']).length
  const totalCount = products.length

  const getImageUrl = (product, filename, isTemp = false, useThumbnail = false) => {
    if (!filename) return ''
    if (isTemp || filename.startsWith('crop_')) return `${API_BASE}/temp/${filename}`
    if (filename.startsWith('extracted') && !product._rel_path) return `${API_BASE}/temp/${filename}` // Fallback if not fully processed

    let url = ''
    if (product._rel_path) {
      const safeRelPath = product._rel_path.replace(/\\/g, '/')
      url = `${API_BASE}/images/${safeRelPath}/garment/${product.id}/${filename}`
    } else {
      const brand = safeName(product.Brand)
      const gender = product.Gender || 'Unisex'
      const category = product.Category || 'Clothing'
      const id = product.id
      url = `${API_BASE}/images/${brand}/${gender}/${category}/${id}/${filename}`
    }

    if (useThumbnail) {
      return `${url}?thumbnail=true`
    }
    return url
  }

  if (loading) return (
    <div style={{ display: 'flex', justifyContent: 'center', alignItems: 'center', height: '100vh', color: '#64748b' }}>
      <Loader2 className="animate-spin" size={40} />
    </div>
  )

  return (
    <div>
      {/* Header */}
      <header className="app-header">
        <div className="header-brand">
          <div style={{ background: '#2563eb', padding: 8, borderRadius: 10, display: 'flex' }}>
            <Grid size={20} color="white" />
          </div>
          <div>
            <h1>Catalogue Manager</h1>
            <div style={{ display: 'flex', gap: 12, fontSize: 13, fontWeight: 600, color: '#64748b' }}>
              <span>Total: {totalCount}</span>
              <span style={{ color: '#16a34a' }}>VTON Ready: {vtonCount}</span>
              <span style={{ color: '#d97706' }}>Pending: {totalCount - vtonCount}</span>
            </div>
          </div>
        </div>

        {activeTab === 'catalogue' && (
          <div className="header-controls">
            <select value={filterGender} onChange={e => setFilterGender(e.target.value)} className="filter-select">
              <option value="All">All Genders</option>
              {uniqueGenders.filter(g => g !== 'All').map(g => <option key={g} value={g}>{g}</option>)}
            </select>
            <select value={filterBrand} onChange={e => setFilterBrand(e.target.value)} className="filter-select" style={{ minWidth: 140 }}>
              <option value="All">All Brands</option>
              {uniqueBrands.filter(b => b !== 'All').map(b => <option key={b} value={b}>{b}</option>)}
            </select>
            <select value={filterCategory} onChange={e => setFilterCategory(e.target.value)} className="filter-select" style={{ minWidth: 200 }}>
              <option value="All">All Categories</option>
              {sortedCategories.map(c => (
                <option key={c} value={c}>
                  {c} ({categoryStats[c].vton}/{categoryStats[c].total})
                </option>
              ))}
            </select>
            <div className="search-container">
              <Search style={{ position: 'absolute', left: 16, top: 12, color: '#94a3b8' }} size={18} />
              <input
                type="text" placeholder="Search products..." value={searchTerm} onChange={e => setSearchTerm(e.target.value)}
                style={{ width: '100%', padding: '12px 16px 12px 48px', borderRadius: '12px', border: 'none', background: '#f1f5f9', outline: 'none' }}
              />
            </div>
          </div>
        )}
      </header>

      <div className="app-container">
        {/* Tabs */}
        <div className="tabs-container">
          <div className="tabs">
            <div className={`tab-btn ${activeTab === 'catalogue' ? 'active' : ''}`} onClick={() => setActiveTab('catalogue')}>
              Catalogue
            </div>
            <div className={`tab-btn ${activeTab === 'extracted' ? 'active' : ''}`} onClick={() => setActiveTab('extracted')}>
              Extracted Results
            </div>
            <div className={`tab-btn ${activeTab === 'extraction' ? 'active' : ''}`} onClick={() => setActiveTab('extraction')}>
              Extractions
              {extractionQueue.length > 0 && <span className="badge">{extractionQueue.length}</span>}
            </div>
            <div className={`tab-btn ${activeTab === 'verify' ? 'active' : ''}`} onClick={() => setActiveTab('verify')}>
              Verify
              <span className="badge">{vtonCount}</span>
            </div>
          </div>
        </div>

        {(activeTab === 'catalogue' || activeTab === 'extracted' || activeTab === 'verify') ? (
          <>
            {activeTab !== 'verify' && (
              <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 24, paddingLeft: 4 }}>
                <button onClick={() => handleSelectPage(paginatedProducts)} style={{
                  background: 'none', border: 'none', color: selectedProductIds.size > 0 && paginatedProducts.length > 0 ? '#2563eb' : '#64748b', fontWeight: 600, cursor: 'pointer',
                  display: 'flex', alignItems: 'center', gap: 10, fontSize: 14
                }}>
                  {selectedProductIds.size === paginatedProducts.length && paginatedProducts.length > 0 ? <CheckSquare size={20} color="#2563eb" /> : <Square size={20} />}
                  Select Page ({paginatedProducts.length})
                </button>

                <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                  {selectedProductIds.size > 0 && (
                    <button onClick={handleBulkDelete} style={{
                      background: '#fee2e2', color: '#dc2626', border: 'none',
                      padding: '8px 16px', borderRadius: 8, cursor: 'pointer', fontWeight: 700, fontSize: 13
                    }}>
                      Delete Products ({selectedProductIds.size})
                    </button>
                  )}
                  <label style={{ display: 'flex', alignItems: 'center', gap: 8, cursor: 'pointer', fontSize: 13, fontWeight: 600, color: '#475569', marginLeft: 16 }}>
                    <input type="checkbox" checked={showResolved} onChange={e => setShowResolved(e.target.checked)} />
                    Show Completed
                  </label>
                </div>
              </div>
            )}

            {activeTab !== 'verify' && (
              <div className="product-grid">
                {paginatedProducts.map(product => {
                  const currentVton = product['Vton Ready Image Filename']
                  const isSelected = selectedProductIds.has(product.id)
                  const thumb = product['Thumbnail Image Filename']
                  const others = product['Other images filename'] ? product['Other images filename'].split(';') : []
                  let rawImages = [thumb, ...others.map(s => s.trim())].filter(Boolean)

                  // Only add currentVton if it's missing from the list (e.g. it's a new extracted image)
                  if (currentVton && !rawImages.includes(currentVton)) {
                    rawImages.unshift(currentVton)
                  }

                  const allImages = [...new Set(rawImages)]

                  return (
                    <div key={product.id} className={`card ${isSelected ? 'selected' : ''}`}>
                      <div className="card-header">
                        <div onClick={() => toggleProductSelection(product.id)} style={{ cursor: 'pointer' }}>
                          {isSelected
                            ? <div style={{ background: '#2563eb', width: 24, height: 24, borderRadius: 8, display: 'flex', alignItems: 'center', justifyContent: 'center' }}><CheckCircle size={14} color="white" /></div>
                            : <div style={{ width: 24, height: 24, border: '2px solid #cbd5e1', borderRadius: 8 }} />}
                        </div>
                        <button onClick={(e) => handleDelete(product, e)} style={{ background: 'none', border: 'none', cursor: 'pointer', color: '#cbd5e1' }}><Trash2 size={18} /></button>
                      </div>

                      <div className="card-content">
                        <span className="brand-badge">{product.Brand}</span>
                        <h3 className="product-title" title={product.Name}>{product.Name}</h3>
                        <div className="product-meta">
                          <strong>₹{product.MRP}</strong><span>#{product.id}</span>
                        </div>
                      </div>

                      <div className="image-grid">
                        {allImages.slice(0, 8).map((filename, idx) => {
                          const isVton = filename === currentVton
                          // Use thumbnail for grid view
                          const thumbUrl = getImageUrl(product, filename, false, true)
                          const fullUrl = getImageUrl(product, filename, false, false)

                          return (
                            <div
                              key={idx}
                              className={`image-thumb`}
                              onClick={() => {
                                handleVtonSelect(product.id, filename)
                                // Toggle extraction selection
                                const key = `${product.id}::${filename}`
                                const next = new Set(selectedImageKeys)
                                if (next.has(key)) next.delete(key)
                                else next.add(key)
                                setSelectedImageKeys(next)
                              }}
                              style={{
                                cursor: 'pointer',
                                ring: isVton ? '4px solid #22c55e' : '1px solid #e2e8f0',
                                transform: isVton ? 'scale(0.98)' : 'scale(1)',
                                opacity: (currentVton && !isVton) ? 0.6 : 1,
                                transition: 'all 0.2s',
                                position: 'relative'
                              }}
                            >
                              <img src={thumbUrl} loading="lazy" onError={(e) => e.target.style.display = 'none'} />

                              {isVton && (
                                <div style={{ position: 'absolute', top: 6, right: 6, background: '#22c55e', borderRadius: '50%', padding: 4, boxShadow: '0 2px 4px rgba(0,0,0,0.1)' }}>
                                  <Check size={14} color="white" strokeWidth={3} />
                                </div>
                              )}

                              <div
                                onClick={(e) => {
                                  e.stopPropagation()
                                  setCroppingTarget({ product, filename, url: fullUrl })
                                }}
                                title="Crop This Image"
                                style={{
                                  position: 'absolute', bottom: 4, left: 4,
                                  background: 'rgba(255, 255, 255, 0.9)', borderRadius: 6, padding: 4,
                                  cursor: 'pointer', display: 'flex', boxShadow: '0 2px 4px rgba(0,0,0,0.1)'
                                }}
                              >
                                <Scissors size={12} color="#333" />
                              </div>

                              {/* Extracted File Badge & Delete */}
                              {filename.includes('extracted') && (
                                <>
                                  <div style={{ position: 'absolute', bottom: 4, right: 4, background: '#a855f7', color: 'white', fontSize: 10, padding: '2px 6px', borderRadius: 4, fontWeight: 700, pointerEvents: 'none' }}>
                                    EXT
                                  </div>
                                  <div
                                    onClick={(e) => handleDeleteFile(product, filename, e)}
                                    title="Delete Extracted File"
                                    style={{
                                      position: 'absolute', top: 4, left: 4,
                                      background: 'rgba(239, 68, 68, 0.9)', borderRadius: 6, padding: 4,
                                      cursor: 'pointer', display: 'flex', boxShadow: '0 2px 4px rgba(0,0,0,0.2)'
                                    }}
                                  >
                                    <Trash2 size={12} color="white" />
                                  </div>
                                </>
                              )}
                            </div>
                          )
                        })}
                      </div>
                    </div>
                  )
                })}
              </div>
            )}

            {activeTab !== 'verify' && totalPages > 1 && (
              /* Pagination Controls */
              <div className="pagination-controls">
                <button className="page-btn" disabled={currentPage === 1} onClick={() => setCurrentPage(p => p - 1)} style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                  <ChevronLeft size={16} /> Previous
                </button>
                <div className="page-info">
                  Page {currentPage} of {totalPages}
                </div>
                <button className="page-btn" disabled={currentPage === totalPages} onClick={() => setCurrentPage(p => p + 1)} style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                  Next <ChevronRight size={16} />
                </button>
              </div>
            )}
          </>
        ) : (
          /* Extraction View */
          <div className="extraction-list">
            {extractionQueue.length === 0 && ( /* Empty State */
              <div style={{ textAlign: 'center', padding: 60, color: '#94a3b8' }}>
                <Wand2 size={48} style={{ marginBottom: 16, opacity: 0.5 }} />
                <h3>Queue is Empty</h3>
                <p>Select images from the catalogue to extract.</p>
              </div>
            )}
            {extractionQueue.map(item => (
              <div key={item.id} className="extraction-card" style={{ display: 'flex', flexDirection: 'column', padding: 24, gap: 20 }}>

                {/* Header info */}
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                  <div>
                    <h4 style={{ margin: '0 0 4px', fontSize: 18 }}>{item.product.Name}</h4>
                    <div style={{ display: 'flex', gap: 12, alignItems: 'center' }}>
                      <span className={`extraction-status status-${item.status}`}>{item.status}</span>
                      <span style={{ fontSize: 13, color: '#64748b' }}>#{item.product.id} • {item.timestamp}</span>
                    </div>
                  </div>
                  {item.error && <div style={{ color: '#dc2626', fontWeight: 600 }}>{item.error}</div>}
                </div>

                {/* Images Row */}
                <div style={{ display: 'flex', alignItems: 'center', gap: 32, justifyContent: 'center', background: '#f8fafc', padding: 20, borderRadius: 12 }}>
                  {/* Original */}
                  <div style={{ width: 300, height: 400, borderRadius: 12, overflow: 'hidden', flexShrink: 0, position: 'relative', boxShadow: '0 4px 6px -1px rgba(0,0,0,0.1)' }}>
                    <img src={getImageUrl(item.product, item.image)} loading="lazy" style={{ width: '100%', height: '100%', objectFit: 'cover' }} />
                    <div style={{ position: 'absolute', bottom: 0, left: 0, right: 0, background: 'rgba(0,0,0,0.7)', color: 'white', fontSize: 13, padding: 8, textAlign: 'center', fontWeight: 600 }}>Original</div>
                  </div>

                  {/* Arrow */}
                  <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
                    {item.status === 'processing' ? (
                      <Loader2 className="animate-spin" size={40} color="#2563eb" />
                    ) : (
                      <ArrowRight size={40} color="#cbd5e1" />
                    )}
                  </div>

                  {/* Result */}
                  <div style={{ width: 300, height: 400, borderRadius: 12, overflow: 'hidden', flexShrink: 0, position: 'relative', border: item.resultImage ? '4px solid #22c55e' : '2px dashed #e2e8f0', background: 'white', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
                    {item.resultImage ? (
                      <>
                        <img src={getImageUrl(item.product, item.resultImage, true)} style={{ width: '100%', height: '100%', objectFit: 'cover' }} />
                        <div style={{ position: 'absolute', bottom: 0, left: 0, right: 0, background: '#22c55e', color: 'white', fontSize: 13, padding: 8, textAlign: 'center', fontWeight: 600 }}>Extracted Result</div>
                      </>
                    ) : (
                      <div style={{ color: '#94a3b8', textAlign: 'center' }}>
                        {item.status === 'error' ? <AlertCircle size={40} color="#ef4444" /> : 'Waiting...'}
                      </div>
                    )}
                  </div>
                </div>

                {/* Actions */}
                <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 16 }}>
                  {item.status === 'done' && (
                    <button
                      onClick={() => handleApproveExtraction(item)}
                      style={{ background: '#22c55e', color: 'white', border: 'none', padding: '12px 32px', borderRadius: 8, cursor: 'pointer', fontWeight: 700, fontSize: 16, display: 'flex', gap: 8, alignItems: 'center', boxShadow: '0 4px 6px -1px rgba(34, 197, 94, 0.4)' }}>
                      <Check size={20} /> Approve & Save
                    </button>
                  )}
                  <button
                    onClick={() => handleRemoveFromQueue(item.id)}
                    style={{ background: '#f1f5f9', color: '#64748b', border: 'none', padding: '12px 24px', borderRadius: 8, cursor: 'pointer', fontWeight: 600, fontSize: 15, display: 'flex', gap: 8, alignItems: 'center' }}>
                    <X size={20} /> {item.status === 'done' ? 'Discard' : 'Remove'}
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}

        {/* Verify Tab - Side by Side Comparison */}
        {activeTab === 'verify' && (() => {
          const vtonProducts = products.filter(p => p['Vton Ready Image Filename'])

          // Reset index if out of bounds
          if (verifyIndex >= vtonProducts.length && vtonProducts.length > 0) {
            setVerifyIndex(0)
          }

          if (vtonProducts.length === 0) {
            return (
              <div style={{ textAlign: 'center', padding: 80, color: '#94a3b8' }}>
                <CheckCircle2 size={64} style={{ margin: '0 auto 16px', opacity: 0.3 }} />
                <h3 style={{ fontSize: 20, fontWeight: 600, marginBottom: 8 }}>No VTON Images Yet</h3>
                <p>Extract and approve images to verify them here</p>
              </div>
            )
          }

          const product = vtonProducts[verifyIndex]
          const thumbnailUrl = getImageUrl(product, product['Thumbnail Image Filename'])
          const vtonUrl = getImageUrl(product, product['Vton Ready Image Filename'])

          return (
            <div>
              {/* Navigation Header */}
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 24, padding: '0 24px' }}>
                <div>
                  <h2 style={{ fontSize: 24, fontWeight: 700, marginBottom: 4 }}>{product.Name}</h2>
                  <div style={{ display: 'flex', gap: 16, fontSize: 14, color: '#64748b' }}>
                    <span><strong>Brand:</strong> {product.Brand}</span>
                    <span><strong>Category:</strong> {product.Category}</span>
                    <span><strong>ID:</strong> {product.id}</span>
                  </div>
                </div>
                <div style={{ display: 'flex', alignItems: 'center', gap: 16 }}>
                  <span style={{ fontSize: 14, fontWeight: 600, color: '#64748b' }}>
                    {verifyIndex + 1} / {vtonProducts.length}
                  </span>

                  <button
                    onClick={() => handleDeleteProduct(product.id, product._source_csv)}
                    title="Delete Product"
                    style={{
                      background: '#fee2e2',
                      color: '#dc2626',
                      border: 'none',
                      padding: 12,
                      borderRadius: 8,
                      cursor: 'pointer',
                      display: 'flex',
                      alignItems: 'center',
                      marginRight: 8
                    }}
                  >
                    <Trash2 size={20} />
                  </button>
                  <button
                    onClick={() => setVerifyIndex(Math.max(0, verifyIndex - 1))}
                    disabled={verifyIndex === 0}
                    style={{
                      background: verifyIndex === 0 ? '#f1f5f9' : '#2563eb',
                      color: verifyIndex === 0 ? '#cbd5e1' : 'white',
                      border: 'none',
                      padding: 12,
                      borderRadius: 8,
                      cursor: verifyIndex === 0 ? 'not-allowed' : 'pointer',
                      display: 'flex',
                      alignItems: 'center'
                    }}
                  >
                    <ChevronLeft size={20} />
                  </button>
                  <button
                    onClick={() => setVerifyIndex(Math.min(vtonProducts.length - 1, verifyIndex + 1))}
                    disabled={verifyIndex === vtonProducts.length - 1}
                    style={{
                      background: verifyIndex === vtonProducts.length - 1 ? '#f1f5f9' : '#2563eb',
                      color: verifyIndex === vtonProducts.length - 1 ? '#cbd5e1' : 'white',
                      border: 'none',
                      padding: 12,
                      borderRadius: 8,
                      cursor: verifyIndex === vtonProducts.length - 1 ? 'not-allowed' : 'pointer',
                      display: 'flex',
                      alignItems: 'center'
                    }}
                  >
                    <ChevronRight size={20} />
                  </button>
                </div>
              </div>

              {/* Side by Side Comparison */}
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 32, padding: '0 24px' }}>
                {/* Original Thumbnail */}
                <div style={{ background: 'white', borderRadius: 16, padding: 24, boxShadow: '0 1px 3px rgba(0,0,0,0.1)' }}>
                  <h3 style={{ fontSize: 16, fontWeight: 700, marginBottom: 16, color: '#64748b', textAlign: 'center' }}>Original</h3>
                  <div style={{
                    width: '100%',
                    height: '55vh', // Fixed height to fit screen
                    background: '#f8fafc',
                    borderRadius: 12,
                    overflow: 'hidden',
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'center'
                  }}>
                    <img
                      src={thumbnailUrl}
                      alt="Original"
                      style={{
                        maxWidth: '100%',
                        maxHeight: '100%',
                        objectFit: 'contain'
                      }}
                    />
                  </div>
                </div>

                {/* VTON Image */}
                <div style={{ background: 'white', borderRadius: 16, padding: 24, boxShadow: '0 1px 3px rgba(0,0,0,0.1)' }}>
                  <h3 style={{ fontSize: 16, fontWeight: 700, marginBottom: 16, color: '#2563eb', textAlign: 'center' }}>VTON Result</h3>
                  <div style={{
                    width: '100%',
                    height: '55vh', // Fixed height to fit screen
                    background: '#f8fafc',
                    borderRadius: 12,
                    overflow: 'hidden',
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'center'
                  }}>
                    <img
                      src={vtonUrl}
                      alt="VTON"
                      style={{
                        maxWidth: '100%',
                        maxHeight: '100%',
                        objectFit: 'contain'
                      }}
                    />
                  </div>
                </div>
              </div>
            </div>
          )
        })()}
      </div>

      <div className="fab-container" style={{ display: 'flex', flexDirection: 'column', gap: 12, alignItems: 'end' }}>
        {selectedImageKeys.size > 0 && (
          <button
            onClick={handleBulkExtract}
            className="btn-save"
            style={{ background: '#dbeafe', color: '#2563eb', border: '1px solid #bfdbfe' }}
          >
            <Wand2 size={20} /> Extract {selectedImageKeys.size} Images
          </button>
        )}
        <button
          className="btn-save" onClick={handleSave} disabled={saving}
          style={(!(products.some(p => p._pendingSave) || selectedProductIds.size > 0)) ? { opacity: 0.8, background: 'white', color: '#64748b', border: '1px solid #cbd5e1' } : {}}
        >
          {saving ? <Loader2 className="animate-spin" /> : <Save />}
          Update CSV
        </button>
      </div>
      {croppingTarget && (
        <CropModal
          imageUrl={croppingTarget.url}
          onClose={() => setCroppingTarget(null)}
          onSave={handleCropSave}
        />
      )}
    </div>
  )
}

export default App
