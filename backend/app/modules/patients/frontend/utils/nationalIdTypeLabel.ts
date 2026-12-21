/**
 * Printed name of a patient's national ID type: the abbreviation as is
 * (DNI, NIE, CCCD, CMND), "passport" in the UI language.
 */
export function nationalIdTypeLabel(type: string | null | undefined, passportLabel: string): string {
  if (!type) return ''
  return type === 'passport' ? passportLabel : type.toUpperCase()
}
