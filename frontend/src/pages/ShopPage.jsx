import { useMemo, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { useStore } from '../context/store'
import ProductCard from '../components/ProductCard'
import { Alert, Loading, PageIntro } from '../components/Primitives'
import Icon from '../components/Icons'

export default function ShopPage() {
  const { products, categories, catalogLoading, catalogError, reloadCatalog } = useStore()
  const [searchParams, setSearchParams] = useSearchParams()
  const [search, setSearch] = useState(searchParams.get('search') || '')
  const [sort, setSort] = useState('newest')
  const [maxPrice, setMaxPrice] = useState('')
  const [notice, setNotice] = useState('')
  const [noticeKind, setNoticeKind] = useState('success')
  const selectedCategory = searchParams.get('category') || 'all'
  const reportCartAction = (message, kind = 'success') => {
    setNotice(message)
    setNoticeKind(kind)
  }

  const visibleProducts = useMemo(() => {
    let result = products.filter((product) => selectedCategory === 'all' || product.category_slug === selectedCategory)
    if (search.trim()) {
      const term = search.trim().toLowerCase()
      result = result.filter((product) => `${product.name} ${product.description} ${product.category_name}`.toLowerCase().includes(term))
    }
    if (maxPrice) result = result.filter((product) => Number(product.price) <= Number(maxPrice))
    return [...result].sort((a, b) => {
      if (sort === 'price-low') return Number(a.price) - Number(b.price)
      if (sort === 'price-high') return Number(b.price) - Number(a.price)
      if (sort === 'name') return a.name.localeCompare(b.name)
      return new Date(b.created_at) - new Date(a.created_at)
    })
  }, [products, selectedCategory, search, maxPrice, sort])

  function chooseCategory(value) {
    const next = new URLSearchParams(searchParams)
    if (value === 'all') next.delete('category')
    else next.set('category', value)
    setSearchParams(next)
  }

  return (
    <>
      <section className="shop-heading">
        <PageIntro eyebrow="The collection" title="Find the one." copy="Everyday favourites, little luxuries, and a few pieces you didn’t know you needed." />
      </section>
      <section className="shop-page section-wrap">
        <div className="shop-toolbar">
          <div className="shop-filters">
            <button type="button" className={`filter-chip ${selectedCategory === 'all' ? 'active' : ''}`} onClick={() => chooseCategory('all')}>All pieces</button>
            {categories.map((category) => <button type="button" key={category.id} className={`filter-chip ${selectedCategory === category.slug ? 'active' : ''}`} onClick={() => chooseCategory(category.slug)}>{category.name}</button>)}
          </div>
          <div className="shop-controls">
            <label className="search-field"><Icon name="search" size={18} /><input type="search" placeholder="Find your favourite…" value={search} onChange={(event) => setSearch(event.target.value)} aria-label="Search products" /></label>
            <label className="select-control"><span className="visually-hidden">Sort products</span><select value={sort} onChange={(event) => setSort(event.target.value)}><option value="newest">Newest</option><option value="price-low">Price: low to high</option><option value="price-high">Price: high to low</option><option value="name">Name</option></select></label>
            <label className="price-filter"><span>Up to KES</span><input type="number" min="0" placeholder="Any price" value={maxPrice} onChange={(event) => setMaxPrice(event.target.value)} aria-label="Maximum price" /></label>
          </div>
        </div>
        {notice && <Alert kind={noticeKind}>{notice}</Alert>}
        {catalogError && <Alert>{catalogError} <button type="button" className="inline-retry" onClick={reloadCatalog}>Try again</button></Alert>}
        {catalogLoading ? <Loading label="Finding your next favourite…" />
          : visibleProducts.length ? <><div className="results-caption">{visibleProducts.length} {visibleProducts.length === 1 ? 'piece' : 'pieces'} to fall for</div><div className="product-grid">{visibleProducts.map((product) => <ProductCard key={product.id} product={product} onAdded={reportCartAction} />)}</div></>
            : !catalogError && <div className="empty-state"><Icon name="search" size={28} /><h2>No pieces found just yet.</h2><p>Try a different search or clear your filters.</p><button className="button button-outline" onClick={() => { setSearch(''); setMaxPrice(''); chooseCategory('all') }}>Clear filters</button></div>}
      </section>
    </>
  )
}
