/**
 * Estilos raíz compartidos de CorporateTextField (text, select, multiline, autocomplete).
 */

import { SxProps, Theme } from '@mui/material/styles';
import {
  getCorporateOutlinedNotchLegendSx,
  outlinedFieldNoLabelSx,
  toolbarOutlinedFieldSx,
} from './interactiveControls';

/** Layout base sin forzar ancho (toolbar/filtros usan sx propio; fullWidth lo aplica CorporateTextField). */
export const corporateTextFieldRootSx: SxProps<Theme> = {
  display: 'inline-flex',
  flexDirection: 'column',
  verticalAlign: 'top',
  maxWidth: '100%',
};

/**
 * Autocomplete/TextField de selectores (responsable, acceso agente).
 * Cast: MUI no acepta un array que mezcle `SxProps` con objetos `as const`.
 */
export const corporatePickerFieldSx = [
  corporateTextFieldRootSx,
  toolbarOutlinedFieldSx,
  outlinedFieldNoLabelSx,
  getCorporateOutlinedNotchLegendSx(),
] as SxProps<Theme>;

/** Ancho aproximado por carácter (Montserrat 12px) para calcular minWidth de selects. */
export const SELECT_CHAR_WIDTH_PX = 7.5;

/** Icono desplegable + padding horizontal del área de valor (OutlinedInput sizeSmall). */
export const SELECT_CHROME_EXTRA_PX = 56;

/**
 * Ancho mínimo del campo: al menos el texto más largo (label, valor, opciones).
 * Garantiza que el borde outlined no corte la etiqueta flotante.
 */
export function estimateMinWidthPxFromTexts(texts: (string | null | undefined)[]): number {
  const longest = texts.reduce((max, raw) => {
    const t = (raw ?? '').trim();
    return Math.max(max, [...t].length);
  }, 0);
  const chars = Math.max(longest, 1);
  return Math.ceil(chars * SELECT_CHAR_WIDTH_PX + SELECT_CHROME_EXTRA_PX);
}
