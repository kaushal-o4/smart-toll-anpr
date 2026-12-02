// Table state hook: page, page_size, debounced search, sort and filters -> ready-to-send query params.
// Changing search/filter/sort resets to page 1.
import { useEffect, useMemo, useState } from 'react'

export function useDebounce(value, delay = 350) {
  const [v, setV] = useState(value)
  useEffect(() => {
    const t = setTimeout(() => setV(value), delay)
    return () => clearTimeout(t)
  }, [value, delay])
  return v
}

export function useTableState({ pageSize = 10, sortBy = 'created_at', sortOrder = 'desc', filters: initialFilters = {}, search: initialSearch = '' } = {}) {
  const [page, setPage] = useState(1)
  const [size, setSize] = useState(pageSize)
  const [search, setSearchRaw] = useState(initialSearch)
  const [sort, setSort] = useState({ by: sortBy, order: sortOrder })
  const [filters, setFilters] = useState(initialFilters)
  const debounced = useDebounce(search)

  useEffect(() => setPage(1), [debounced])

  const params = useMemo(
    () => ({ page, page_size: size, search: debounced, sort_by: sort.by, sort_order: sort.order, ...filters }),
    [page, size, debounced, sort, filters],
  )

  return {
    params,
    page,
    setPage,
    pageSize: size,
    setPageSize: (s) => {
      setSize(s)
      setPage(1)
    },
    search,
    setSearch: setSearchRaw,
    sort,
    toggleSort: (key) => {
      setSort((s) => ({ by: key, order: s.by === key && s.order === 'desc' ? 'asc' : 'desc' }))
      setPage(1)
    },
    filters,
    setFilter: (key, value) => {
      setFilters((f) => ({ ...f, [key]: value === 'ALL' ? '' : value }))
      setPage(1)
    },
    resetFilters: () => {
      setFilters(initialFilters)
      setSearchRaw('')
      setPage(1)
    },
  }
}
