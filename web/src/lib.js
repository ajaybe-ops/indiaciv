// Shared formatting, colour and grouping helpers.

export const LENS_GROUPS = [
  { id: 'people', label: 'People', ids: ['population', 'literacy', 'urban', 'faith'] },
  { id: 'economy', label: 'Economy', ids: ['economy', 'industry', 'power', 'science', 'poverty'] },
  { id: 'land', label: 'Land', ids: ['agriculture', 'water', 'forest', 'biodiversity', 'disaster'] },
  { id: 'society', label: 'Society', ids: ['health', 'sanitation', 'heritage', 'tourism', 'connectivity'] },
]

export const PALETTES = {
  blue: ['#0a1833', '#123a6b', '#1d6fb8', '#5bb8e8', '#d9f4ff'],
  teal: ['#04252a', '#075e63', '#0f9f9a', '#4fd1c5', '#d9fff8'],
  violet: ['#1a1233', '#3f2a78', '#7c4dcc', '#c084fc', '#f6e8ff'],
  green: ['#071f12', '#14532d', '#2f9e44', '#74d680', '#e6ffe9'],
  lime: ['#14210a', '#3f6212', '#84cc16', '#d9f99d', '#f7ffe0'],
  gold: ['#2b1b05', '#6b3f07', '#c07a10', '#f3b73f', '#fff4cf'],
  amber: ['#2a1704', '#7c3f00', '#d97706', '#fbbf24', '#fff8dd'],
  orange: ['#2a1207', '#7c2d12', '#ea580c', '#fb923c', '#ffeadb'],
  cyan: ['#041f2b', '#0e5a73', '#0891b2', '#67e8f9', '#e0fdff'],
  mint: ['#06251c', '#0f5f4a', '#14b8a6', '#6ee7b7', '#e3fff4'],
  rose: ['#2b0717', '#7f1d3a', '#e11d48', '#fb7185', '#ffe4e8'],
  red: ['#2b0606', '#7f1d1d', '#dc2626', '#f87171', '#ffe4e4'],
  pink: ['#2b0a1f', '#831843', '#db2777', '#f472b6', '#ffe4f2'],
  aqua: ['#042226', '#0e6b6b', '#14b8a6', '#5eead4', '#dcfffb'],
  grey: ['#252a33', '#4b5563', '#9ca3af', '#d1d5db'],
}

const LENS_PALETTE = {
  population: 'blue',
  literacy: 'teal',
  urban: 'violet',
  economy: 'gold',
  agriculture: 'green',
  industry: 'orange',
  power: 'amber',
  science: 'cyan',
  health: 'mint',
  sanitation: 'teal',
  water: 'rose',
  forest: 'lime',
  biodiversity: 'green',
  heritage: 'violet',
  tourism: 'pink',
  connectivity: 'blue',
  faith: 'aqua',
  poverty: 'rose',
  disaster: 'red',
}

export function paletteFor(lens) {
  return PALETTES[LENS_PALETTE[lens.id] || 'grey']
}

function hexToRgb(h) {
  return [parseInt(h.slice(1, 3), 16), parseInt(h.slice(3, 5), 16), parseInt(h.slice(5, 7), 16)]
}

export function mix(a, b, t) {
  const A = hexToRgb(a)
  const B = hexToRgb(b)
  return `rgb(${Math.round(A[0] + (B[0] - A[0]) * t)},${Math.round(A[1] + (B[1] - A[1]) * t)},${Math.round(A[2] + (B[2] - A[2]) * t)})`
}

export function samplePalette(pal, t) {
  const x = Math.max(0, Math.min(1, t)) * (pal.length - 1)
  const i = Math.floor(x)
  if (i >= pal.length - 1) return pal[pal.length - 1]
  return mix(pal[i], pal[i + 1], x - i)
}

export function scaleFor(lens, cov) {
  const c = cov || {}
  let lo = c.p02 ?? c.min ?? 0
  let hi = c.p98 ?? c.max ?? 1
  if (lens.id === 'power' || lens.id === 'biodiversity' || lens.id === 'heritage' ||
      lens.id === 'tourism' || lens.id === 'connectivity') {
    lo = c.min ?? 0
  }
  if (hi <= lo) hi = lo + 1
  return { lo, hi, pal: paletteFor(lens), sqrt: lens.scale === 'sqrt', reverse: !!lens.reverse }
}

export function colorFor(value, lens, cov) {
  if (value === null || value === undefined || Number.isNaN(value)) return '#39404d'
  const s = scaleFor(lens, cov)
  let v = Number(value)
  if (s.sqrt) {
    v = Math.sqrt(Math.max(0, v))
    const l = Math.sqrt(Math.max(0, s.lo))
    const h = Math.sqrt(Math.max(s.lo + 0.0001, s.hi))
    return samplePalette(s.pal, (v - l) / (h - l))
  }
  return samplePalette(s.pal, (v - s.lo) / (s.hi - s.lo))
}

export function fmt(value, digits = 1) {
  if (value === null || value === undefined || Number.isNaN(value)) return 'No data'
  const n = Number(value)
  if (!Number.isFinite(n)) return 'No data'
  if (Math.abs(n) >= 1_000_000) return n.toLocaleString('en-IN', { maximumFractionDigits: 0 })
  if (Math.abs(n) >= 1000) return n.toLocaleString('en-IN', { maximumFractionDigits: digits })
  return n.toLocaleString('en-IN', { maximumFractionDigits: digits })
}

export function fmtUnit(value, unit = '', digits = 1) {
  if (value === null || value === undefined || Number.isNaN(value)) return 'No data'
  const n = Number(value)
  if (!Number.isFinite(n)) return 'No data'
  if (unit === '₹bn') return `₹${fmt(n, digits)} bn`
  if (unit.includes('₹')) {
    if (Math.abs(n) >= 1e7) return `₹${(n / 1e7).toFixed(2)} crore`
    if (Math.abs(n) >= 1e5) return `₹${(n / 1e5).toFixed(1)} lakh`
    return `₹${fmt(n, digits)}`
  }
  if (unit === 'people/km²' || unit === 'MW') return `${fmt(n, digits)} ${unit}`
  if (unit === '%' || unit.includes('%')) return `${fmt(n, digits)}%`
  if (unit === '0–100') return `${fmt(n, digits)} / 100`
  if (unit.startsWith('/')) return `${fmt(n, digits)}${unit}`
  return `${fmt(n, digits)}${unit ? ' ' + unit : ''}`
}

export function compactPeople(n) {
  if (!n) return '0'
  if (n >= 1e7) return `${(n / 1e7).toFixed(2)} crore`
  if (n >= 1e5) return `${(n / 1e5).toFixed(1)} lakh`
  return n.toLocaleString('en-IN', { maximumFractionDigits: 0 })
}

export function slug(s) {
  return String(s).toLowerCase().replace(/[^a-z0-9]+/g, '-')
}

export const SOURCE_SHORT = {
  census2011: 'Census 2011',
  mospi_gsdp: 'MoSPI',
  niti_mpi: 'NITI',
  asi: 'ASI',
  wri_power: 'WRI',
  worldclim: 'WorldClim',
  worldcover: 'WorldCover',
  ghsl: 'GHSL',
  copdem: 'Copernicus',
  opentopodata: 'OpenTopo',
  nfhs5: 'NFHS-5',
}

// fields shown in the hex inspector, with labels and source ids
export const HEX_GROUPS = [
  {
    label: 'People', sources: ['census2011'], fields: [
      ['pop', 'Population'],
      ['pop_density', 'Density', 'people/km²'],
      ['literacy', 'Literacy', '%'],
      ['urban_share', 'Urban households', '%'],
      ['sex_ratio', 'Sex ratio', 'women/1,000 men'],
      ['sc_share', 'Scheduled Castes', '%'],
      ['st_share', 'Scheduled Tribes', '%'],
      ['workers_share', 'Workers', '% of population'],
    ],
  },
  {
    label: 'Economy', sources: ['mospi_gsdp', 'niti_mpi', 'asi', 'wri_power'], fields: [
      ['gsdp_pc', 'GSDP per person', '₹'],
      ['gsdp_bn', 'Allocated GSDP', '₹bn'],
      ['mpi', 'Multidimensional poverty', '%'],
      ['industry', 'Industrial intensity', 'index'],
      ['power_mw', 'Installed power', 'MW'],
    ],
  },
  {
    label: 'Land & climate', sources: ['worldclim', 'worldcover', 'ghsl', 'copdem'], fields: [
      ['elev_m', 'Elevation', 'm'],
      ['rain_mm', 'Annual rainfall', 'mm'],
      ['temp_c', 'Mean temperature', '°C'],
      ['forest', 'Tree & shrub cover', '%'],
      ['cropland', 'Cropland', '%'],
      ['built', 'Built-up surface', '%'],
    ],
  },
  {
    label: 'Society', sources: ['nfhs5', 'census2011'], fields: [
      ['electricity', 'Households with electricity', '%'],
      ['internet', 'Households with internet', '%'],
      ['lpg', 'Households with LPG/PNG', '%'],
      ['tapwater', 'Tapwater as main source', '%'],
      ['latrine', 'Latrine within premises', '%'],
      ['higher_ed', 'Higher education', '%'],
      ['faith_diversity', 'Religious diversity', '0–100'],
      ['happiness', 'Happiness composite', '0–100'],
    ],
  },
]

export const CITY_FIELDS = [
  ['pop', 'City population', 'people'],
  ['y_gold', 'Gold yield', '/10'],
  ['y_prod', 'Production yield', '/10'],
  ['y_sci', 'Science yield', '/10'],
  ['y_culture', 'Culture yield', '/10'],
  ['y_faith', 'Faith yield', '/10'],
  ['happiness', 'Happiness', '0–100'],
]

export const EXPLORER_METRICS = [
  ['pop', 'Population'],
  ['density', 'Density'],
  ['literacy', 'Literacy'],
  ['urban_share', 'Urban share'],
  ['gsdp_pc', 'GSDP per person'],
  ['mpi', 'Poverty (MPI)'],
  ['food', 'Food yield'],
  ['production', 'Production'],
  ['gold', 'Gold'],
  ['science', 'Science'],
  ['culture', 'Culture'],
  ['faith_yield', 'Faith'],
  ['happiness', 'Happiness'],
  ['power_mw', 'Power MW'],
  ['health', 'Health'],
  ['sanitation', 'Sanitation'],
]

export const STATE_METRICS = [
  ['pop', 'Population'],
  ['gsdp_pc', 'GSDP per person'],
  ['mpi', 'Poverty (MPI)'],
  ['literacy', 'Literacy'],
  ['urban_share', 'Urban share'],
  ['food', 'Food'],
  ['production', 'Production'],
  ['gold', 'Gold'],
  ['science', 'Science'],
  ['culture', 'Culture'],
  ['faith_yield', 'Faith'],
  ['happiness', 'Happiness'],
]
