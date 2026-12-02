/** 库存数量最多 3 位小数，去掉多余的 0 */
export function num(v) {
  return v == null ? '' : String(Number(Number(v).toFixed(3)))
}

export const WARN_COLOR = { negative: 'red', empty: 'red', low: 'tint', normal: 'green' }
export const LOG_COLOR = { in: 'green', out: 'tint', check: 'blue', ship: '' }
