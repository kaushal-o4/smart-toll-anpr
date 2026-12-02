// Enum values copied exactly from CONTRACT.md + plate validation regex used by forms.
export const ROLES = ['ADMIN', 'OPERATOR']
export const VEHICLE_TYPES = ['CAR', 'SUV', 'TRUCK', 'BUS', 'BIKE', 'AUTO_RICKSHAW', 'EMERGENCY']
export const TXN_STATUS = ['SUCCESS', 'PENDING', 'FAILED']
export const PAYMENT_METHODS = ['FASTAG', 'WALLET', 'CASH', 'UPI', 'PENDING']
export const VIOLATION_TYPES = ['OVERSPEED', 'DUPLICATE_PLATE', 'BLACKLISTED', 'STOLEN', 'MANUAL']
export const FINE_STATUS = ['UNPAID', 'PAID', 'WAIVED']
export const CAMERA_STATUS = ['ONLINE', 'OFFLINE', 'MAINTENANCE']
export const SEVERITY = ['LOW', 'MEDIUM', 'HIGH']
export const WALLET_TXN_TYPES = ['RECHARGE', 'DEBIT', 'REFUND']
export const REPORT_TYPES = ['DAILY', 'WEEKLY', 'MONTHLY', 'REVENUE', 'VIOLATION', 'VEHICLE']
export const REPORT_FORMATS = ['PDF', 'EXCEL', 'CSV']

export const DEFAULT_SPEED_LIMIT = 30

const STD_PLATE = /^[A-Z]{2}[0-9]{1,2}[A-Z]{0,3}[0-9]{4}$/
const BH_PLATE = /^[0-9]{2}BH[0-9]{4}[A-Z]{1,2}$/

/** Uppercase and strip spaces/hyphens, as the backend does before validating. */
export const normalizePlate = (s) => String(s ?? '').toUpperCase().replace(/[\s-]/g, '')
export const isValidPlate = (s) => {
  const p = normalizePlate(s)
  return STD_PLATE.test(p) || BH_PLATE.test(p)
}

/** Categorical chart palette (fixed order, theme-aware CSS variables defined in index.css). */
export const CHART_COLORS = Array.from({ length: 8 }, (_, i) => `var(--series-${i + 1})`)

/** Password policy shared by reset-password and user forms. Returns an error string or ''. */
export const passwordRule = (p = '') =>
  p.length < 8 ? 'At least 8 characters' : !/[A-Z]/.test(p) || !/[a-z]/.test(p) || !/\d/.test(p) ? 'Use upper & lower case letters and a number' : ''
