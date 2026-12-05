import { useEffect, useMemo, useRef, useState } from 'react'
import maplibregl from 'maplibre-gl'
import { samplePalette, scaleFor } from './lib.js'

const CAT_GROUPS = {
  heritage: ['unesco', 'park', 'tiger', 'ramsar', 'biosphere', 'religious'],
  power: ['power'],
  transport: ['airport', 'port'],
  defence: ['defence'],
}

// Keep India centred in the part of the canvas not covered by the inspector
// (right) or the mobile bottom sheet. The sidebar is a flex sibling, so it
// already reduces the canvas width.
function mapPadding() {
  if (typeof window === 'undefined') return { left: 0, right: 0, top: 0, bottom: 0 }
  if (window.innerWidth <= 980) {
    const share = window.innerWidth <= 720 ? 0.52 : 0.48
    return { left: 0, right: 0, top: 0, bottom: Math.round(window.innerHeight * share) }
  }
  return { left: 0, right: 414, top: 0, bottom: 0 }
}

function fillExpression(lens, cov) {
  const s = scaleFor(lens, cov)
  const field = lens.field
  const vals = [0, 0.25, 0.5, 0.75, 1]
  const stops = []
  for (const t of vals) {
    let v = s.lo + (s.hi - s.lo) * t
    if (s.sqrt) v = Math.sqrt(Math.max(0, v))
    stops.push(v, samplePalette(s.pal, t))
  }
  const value = s.sqrt
    ? ['sqrt', ['max', 0, ['to-number', ['get', field]]]]
    : ['to-number', ['get', field]]
  return [
    'case',
    ['==', ['get', field], null],
    '#39404d',
    ['interpolate', ['linear'], value, ...stops],
  ]
}

export default function MapView({
  hexes, cities, points, meta, lens, selectedId, onSelectHex,
  onSelectCity, overlays, focus,
}) {
  const box = useRef(null)
  const map = useRef(null)
  const [hoverId, setHoverId] = useState(null)
  const [ready, setReady] = useState(false)
  const popup = useRef(null)

  // initialise once
  useEffect(() => {
    if (!box.current) return
    const m = new maplibregl.Map({
      container: box.current,
      style: 'https://basemaps.cartocdn.com/gl/dark-matter-gl-style/style.json',
      center: [79.2, 22.5],
      zoom: 3.6,
      minZoom: 3,
      maxZoom: 9.5,
      attributionControl: true,
      dragRotate: false,
      pitchWithRotate: false,
    })
    m.addControl(new maplibregl.NavigationControl({ showCompass: false }), 'bottom-right')
    m.addControl(new maplibregl.ScaleControl({ unit: 'metric', maxWidth: 120 }), 'bottom-left')
    m.touchZoomRotate.disableRotation()
    m.setPadding(mapPadding())
    const onResize = () => m.setPadding(mapPadding())
    window.addEventListener('resize', onResize)
    m.on('load', () => setReady(true))
    map.current = m
    return () => {
      window.removeEventListener('resize', onResize)
      m.remove()
      map.current = null
    }
  }, [])

  // data sources + layers
  useEffect(() => {
    const m = map.current
    if (!m || !ready || !hexes) return
    if (!m.getSource('hexes')) {
      m.addSource('hexes', { type: 'geojson', data: hexes, promoteId: 'id' })
      m.addLayer({
        id: 'hex-fill', type: 'fill', source: 'hexes',
        paint: { 'fill-color': '#39404d', 'fill-opacity': 0.9 },
      })
      m.addLayer({
        id: 'hex-line', type: 'line', source: 'hexes',
        paint: { 'line-color': 'rgba(255,255,255,0.10)', 'line-width': 0.4 },
      })
      m.addLayer({
        id: 'hex-hover', type: 'line', source: 'hexes',
        filter: ['==', ['get', 'id'], '__none__'],
        paint: { 'line-color': '#ffd166', 'line-width': 2.2, 'line-opacity': 0.95 },
      })
      m.addLayer({
        id: 'hex-selected', type: 'line', source: 'hexes',
        filter: ['==', ['get', 'id'], '__none__'],
        paint: { 'line-color': '#ffffff', 'line-width': 2.8, 'line-opacity': 1 },
      })
    } else {
      m.getSource('hexes').setData(hexes)
    }
  }, [ready, hexes])

  // cities source
  useEffect(() => {
    const m = map.current
    if (!m || !ready || !cities?.length) return
    const fc = {
      type: 'FeatureCollection',
      features: cities.map((c) => ({
        type: 'Feature',
        geometry: { type: 'Point', coordinates: [c.lon, c.lat] },
        properties: {
          name: c.name, pop: c.pop, rank: c.rank, hex: c.hex,
          state: c.state, district: c.district,
          tags: (c.tags || []).join(' · '),
        },
      })),
    }
    if (!m.getSource('cities')) {
      m.addSource('cities', { type: 'geojson', data: fc })
      m.addLayer({
        id: 'city-dots', type: 'circle', source: 'cities',
        filter: ['<=', ['get', 'rank'], 260],
        paint: {
          'circle-radius': ['interpolate', ['linear'], ['get', 'pop'],
            20000, 1.8, 500000, 3.4, 5000000, 6.2, 15000000, 8.5],
          'circle-color': '#ffd166',
          'circle-opacity': 0.9,
          'circle-stroke-color': '#101827',
          'circle-stroke-width': 0.8,
        },
      })
      m.addLayer({
        id: 'city-labels', type: 'symbol', source: 'cities',
        filter: ['<=', ['get', 'rank'], 55],
        layout: {
          'text-field': ['get', 'name'],
          'text-font': ['Open Sans Regular', 'Arial Unicode MS Regular'],
          'text-size': 11,
          'text-offset': [0, 0.9],
          'text-anchor': 'top',
          'text-allow-overlap': false,
          'text-ignore-placement': false,
          'text-padding': 2,
        },
        paint: {
          'text-color': '#f3f4f6',
          'text-halo-color': '#0b1220',
          'text-halo-width': 1.4,
        },
      })
    } else {
      m.getSource('cities').setData(fc)
    }
  }, [ready, cities])

  // point features
  useEffect(() => {
    const m = map.current
    if (!m || !ready || !points?.length) return
    const fc = {
      type: 'FeatureCollection',
      features: points.map((p) => ({
        type: 'Feature',
        geometry: { type: 'Point', coordinates: [p.lon, p.lat] },
        properties: {
          name: p.name, cat: p.cat, hex: p.hex, source: p.source,
          metric: p.metric == null ? '' : String(p.metric),
        },
      })),
    }
    if (!m.getSource('points')) {
      m.addSource('points', { type: 'geojson', data: fc })
      m.addLayer({
        id: 'point-dots', type: 'circle', source: 'points',
        paint: {
          'circle-radius': ['match', ['get', 'cat'],
            'unesco', 4.4, 'park', 3.6, 'tiger', 4, 'ramsar', 3.2,
            'biosphere', 3.2, 'religious', 3.2, 'power', 3.2,
            'airport', 3.4, 'port', 4, 'defence', 3.2, 3],
          'circle-color': ['match', ['get', 'cat'],
            'unesco', '#c084fc', 'park', '#74d680', 'tiger', '#fbbf24',
            'ramsar', '#67e8f9', 'biosphere', '#4fd1c5', 'religious', '#f472b6',
            'power', '#fb923c', 'airport', '#93c5fd', 'port', '#5eead4',
            'defence', '#a8a29e', '#9ca3af'],
          'circle-opacity': 0.92,
          'circle-stroke-color': '#0b1220',
          'circle-stroke-width': 0.7,
        },
      })
    } else {
      m.getSource('points').setData(fc)
    }
  }, [ready, points])

  // lens paint
  useEffect(() => {
    const m = map.current
    if (!m || !ready || !meta) return
    const lensMeta = meta.lenses.find((l) => l.id === lens)
    if (!lensMeta) return
    m.setPaintProperty('hex-fill', 'fill-color', fillExpression(lensMeta, meta.coverage[lens]))
  }, [ready, lens, meta])

  // selected / hover line filters
  useEffect(() => {
    const m = map.current
    if (!m || !ready) return
    m.setFilter('hex-selected', ['==', ['get', 'id'], selectedId || '__none__'])
  }, [ready, selectedId])

  useEffect(() => {
    const m = map.current
    if (!m || !ready) return
    m.setFilter('hex-hover', ['==', ['get', 'id'], hoverId || '__none__'])
  }, [ready, hoverId])

  // point category filter
  useEffect(() => {
    const m = map.current
    if (!m || !ready || !m.getLayer('point-dots')) return
    const cats = Object.entries(CAT_GROUPS)
      .filter(([k]) => overlays[k])
      .flatMap(([, v]) => v)
    m.setFilter('point-dots', ['in', ['get', 'cat'], ['literal', cats]])
  }, [ready, overlays])

  // city visibility
  useEffect(() => {
    const m = map.current
    if (!m || !ready) return
    const vis = overlays.cities ? 'visible' : 'none'
    if (m.getLayer('city-dots')) m.setLayoutProperty('city-dots', 'visibility', vis)
    if (m.getLayer('city-labels')) m.setLayoutProperty('city-labels', 'visibility', vis)
  }, [ready, overlays.cities])

  // interactions
  useEffect(() => {
    const m = map.current
    if (!m || !ready) return
    const onMove = (e) => {
      if (!e.features?.length) return
      setHoverId(e.features[0].properties.id)
      m.getCanvas().style.cursor = 'pointer'
    }
    const onLeave = () => {
      setHoverId(null)
      m.getCanvas().style.cursor = ''
    }
    const onClick = (e) => {
      const city = m.queryRenderedFeatures(e.point, { layers: m.getLayer('city-dots') ? ['city-dots'] : [] })
      if (city.length) {
        onSelectCity(city[0].properties.hex, city[0].properties.name)
        return
      }
      const pt = m.queryRenderedFeatures(e.point, { layers: m.getLayer('point-dots') ? ['point-dots'] : [] })
      if (pt.length) {
        const p = pt[0].properties
        if (popup.current) popup.current.remove()
        popup.current = new maplibregl.Popup({ closeButton: true, maxWidth: '280px' })
          .setLngLat(e.lngLat)
          .setHTML(`<div class="map-pop"><div class="map-pop-cat">${p.cat}</div><div class="map-pop-name">${p.name}</div>${p.metric ? `<div class="map-pop-metric">${p.metric}</div>` : ''}<div class="map-pop-src">${p.source}</div></div>`)
          .addTo(m)
        return
      }
      const f = m.queryRenderedFeatures(e.point, { layers: m.getLayer('hex-fill') ? ['hex-fill'] : [] })
      if (f.length) onSelectHex(f[0].properties.id)
    }
    m.on('mousemove', 'hex-fill', onMove)
    m.on('mouseleave', 'hex-fill', onLeave)
    m.on('click', onClick)
    return () => {
      m.off('mousemove', 'hex-fill', onMove)
      m.off('mouseleave', 'hex-fill', onLeave)
      m.off('click', onClick)
    }
  }, [ready, onSelectHex, onSelectCity])

  // focus / fly-to
  useEffect(() => {
    const m = map.current
    if (!m || !ready || !focus) return
    m.flyTo({ center: [focus.lon, focus.lat], zoom: focus.zoom || 6, duration: 1200, essential: true })
  }, [focus, ready])

  return <div className="map-wrap"><div ref={box} className="map" /></div>
}
