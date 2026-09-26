import type { ReactNode } from 'react';
import type { SxProps, Theme } from '@mui/material/styles';
import type { CorporateTableColumn, CorporateTableColumnFilter } from './CorporateTableHeader';
import type { SortOrder } from '../../hooks/useTableSort';

/** Anchos estándar por tipo de columna (px o fracción en colgroup). */
export const TABLE_COLUMN_WIDTH = {
  checkbox: '48px',
  actions: '132px',
  actionsWide: '168px',
  dateTime: '152px',
  date: '112px',
  chip: '108px',
  number: '92px',
  code: '116px',
  email: '200px',
  tag: '120px',
  tipo: '100px',
  count: '88px',
  boolean: '80px',
  /** Texto largo: sin width fijo — el layout auto reparte espacio */
  text: undefined,
} as const;

export function tableSortDirection<K extends string>(
  orderBy: K,
  order: SortOrder,
  key: K
): 'asc' | 'desc' {
  return orderBy === key ? order : 'asc';
}

function labelLength(label: ReactNode): number {
  if (typeof label === 'string' || typeof label === 'number') {
    return String(label).length;
  }
  return 8;
}

/** Infiere ancho mínimo según id, alineación y etiqueta. */
export function inferColumnWidth(column: Pick<CorporateTableColumn, 'id' | 'align' | 'label' | 'width'>): string | undefined {
  if (column.width != null) {
    return typeof column.width === 'number' ? `${column.width}px` : String(column.width);
  }

  const id = column.id.toLowerCase();

  if (id === 'select' || id === 'checkbox') return TABLE_COLUMN_WIDTH.checkbox;
  if (id === 'acciones' || id === 'actions') {
    return labelLength(column.label) > 10 ? TABLE_COLUMN_WIDTH.actionsWide : TABLE_COLUMN_WIDTH.actions;
  }
  if (id === 'fecha') return TABLE_COLUMN_WIDTH.date;
  if (
    id.includes('timestamp') ||
    id.includes('fecha') ||
    id.includes('created_at') ||
    id.includes('ultima') ||
    id.includes('changedat') ||
    id.includes('inicio') ||
    id.includes('fin')
  ) {
    return TABLE_COLUMN_WIDTH.dateTime;
  }
  if (id === 'email') return TABLE_COLUMN_WIDTH.email;
  if (id.includes('tag')) return TABLE_COLUMN_WIDTH.tag;
  if (id === 'type' || id === 'tipo' || id.includes('motivo') || id.includes('fuente')) {
    return id.includes('motivo') || id.includes('fuente') ? TABLE_COLUMN_WIDTH.tag : TABLE_COLUMN_WIDTH.tipo;
  }
  if (id.includes('evento') || id.includes('ocupacion')) return TABLE_COLUMN_WIDTH.count;
  if (
    id.includes('contador') ||
    id.includes('ocurrencias') ||
    id === 'x' ||
    id === 'y' ||
    id.includes('valor') ||
    id.includes('umbral') ||
    id.includes('factor') ||
    id.includes('precision') ||
    id.includes('promedio') ||
    id.includes('maximo') ||
    id.includes('minimo') ||
    column.align === 'right'
  ) {
    return TABLE_COLUMN_WIDTH.number;
  }
  if (
    id.includes('estado') ||
    id.includes('nivel') ||
    id.includes('severidad') ||
    id.includes('calidad') ||
    id.includes('activo') ||
    id.includes('verificado') ||
    id.includes('revisada') ||
    (column.align === 'center' && (id.includes('si') || id.includes('yes')))
  ) {
    return TABLE_COLUMN_WIDTH.chip;
  }
  if (id.includes('serial') || id.includes('codigo') || id === 'placa' || id === 'letra') {
    return TABLE_COLUMN_WIDTH.code;
  }

  return undefined;
}

/** Aplica anchos inferidos a columnas que no los definen. */
export function applyTableColumnWidths(columns: CorporateTableColumn[]): CorporateTableColumn[] {
  return columns.map((col) => {
    const width = inferColumnWidth(col);
    return width != null ? { ...col, width } : col;
  });
}

/** Reparto de ancho por pantalla (%, px o mixto en `colgroup`). */
export const TABLE_LAYOUT_WIDTHS = {
  /** Listado de equipos (dispositivos / instalaciones por sección). */
  dispositivosListado: {
    serial_number: '11%',
    alias: '8%',
    sustituye_a: '10%',
    tipologia_nombre: '14%',
    ubicacion_nombre: '13%',
    estado: '8%',
    ultimo_dato_timestamp: '15%',
    tiempo_lectura: '9%',
    acciones: TABLE_COLUMN_WIDTH.actions,
  },
  unidadesMain: {
    _expand: TABLE_COLUMN_WIDTH.checkbox,
    nombre: '20%',
    descripcion: '62%',
    acciones: TABLE_COLUMN_WIDTH.actions,
  },
  unidadesEmbedded: {
    nombre: '22%',
    simbolo: '9%',
    factor_conversion: '13%',
    descripcion: '46%',
    acciones: TABLE_COLUMN_WIDTH.actions,
  },
  tipologiasMain: {
    _expand: TABLE_COLUMN_WIDTH.checkbox,
    nombre: '15%',
    codigo: '8%',
    descripcion: '22%',
    familia: '13%',
    fabricante: '13%',
    modelo: '9%',
    acciones: TABLE_COLUMN_WIDTH.actions,
  },
  tipologiasEmbedded: {
    variable: '30%',
    unidad: '12%',
    rango: '20%',
    precision: '8%',
    acciones: TABLE_COLUMN_WIDTH.actions,
  },
  estudioMapeo: {
    variable: '200px',
    unidad: '196px',
    senales: 'minmax(280px, 1fr)',
    ultimoValor: '108px',
    acciones: TABLE_COLUMN_WIDTH.actionsWide,
  },
  /** FV → Strings CC: resumen del periodo (9 columnas). */
  fvStringsPeriodo: {
    string: '56px',
    energia: '100px',
    media: '104px',
    pico: '84px',
    tension: '96px',
    ratio: '96px',
    dias: '108px',
    tendencia: '108px',
    estado: '96px',
  },
  /** FV → Inversores: tabla comparativa (2 filas, embebida en md=7). */
  fvInversores: {
    nombre: '26%',
    kwp: '6%',
    strings: '5%',
    energia: '11%',
    pico: '7%',
    rend: '15%',
    reparto: '8%',
    disp: '14%',
    dias0: '5%',
  },
  /** FV → Red: tensiones por fase. */
  fvRedFases: {
    fase: '56px',
    tension: '96px',
    corriente: '88px',
  },
  /** Tarifas comerciales (Facturación): P1–P6 + vigencias a ancho de página. */
  tarifasComerciales: {
    nombre: '17%',
    tarifa_acceso: '8%',
    energia_p1: '7%',
    energia_p2: '7%',
    energia_p3: '7%',
    energia_p4: '7%',
    energia_p5: '7%',
    energia_p6: '7%',
    vigencia_desde: '11%',
    vigencia_hasta: '11%',
    acciones: TABLE_COLUMN_WIDTH.actions,
  },
  /** Facturación → simulaciones guardadas. */
  facturacionSimulaciones: {
    nombre: '30%',
    periodo: '38%',
    total: '20%',
    acciones: TABLE_COLUMN_WIDTH.actions,
  },
} as const satisfies Record<string, Record<string, string>>;

/** Ancho simbólico para columnas compactas con `table-layout: auto` (encoge al contenido). */
export const TABLE_COLUMN_SHRINK_WIDTH = '1%';

/** Ancho simbólico para la columna elástica que absorbe el espacio sobrante. */
export const TABLE_COLUMN_GROW_WIDTH = '100%';

/** KPI actividad/día: reparto en % para ocupar todo el ancho de página. */
export const TABLE_LAYOUT_WIDTHS_ACTIVIDAD_KPI_PAGE: Record<string, string> = {
  fecha: '13%',
  espacio: '54%',
  eventos: '16%',
  ocupacion: '17%',
};

/** Configuración → Códigos portal de reservas. */
export const TABLE_LAYOUT_WIDTHS_PORTAL_CODIGOS: Record<string, string> = {
  organizacion: '12%',
  contacto: '15%',
  estado: '130px',
  vigencia: '148px',
  solicitudes: '100px',
  notas: '22%',
  acciones: TABLE_COLUMN_WIDTH.actions,
};

/** Actividad → Solicitudes de reserva (portal externo). */
export const TABLE_LAYOUT_WIDTHS_SOLICITUDES_RESERVA: Record<string, string> = {
  titulo: '16%',
  organizacion: '13%',
  espacio: '13%',
  inicio: '17%',
  afluencia: '7%',
  observaciones: '56px',
  estado: '9%',
  acciones: TABLE_COLUMN_WIDTH.actionsWide,
};

/** Fija anchos por id de columna (prioridad sobre inferencia). */
export function mergeTableColumnWidths(
  columns: CorporateTableColumn[],
  widthsById: Record<string, string>
): CorporateTableColumn[] {
  return columns.map((col) => {
    const width = widthsById[col.id] ?? col.width ?? inferColumnWidth(col);
    return width != null ? { ...col, width } : col;
  });
}

export type TableColumnShrinkCellOptions = {
  minWidth?: number | string;
  maxWidth?: number | string;
  align?: 'left' | 'center' | 'right';
  extra?: SxProps<Theme>;
};

/** Celda compacta: se ajusta al contenido (patrón width 1% + nowrap en tablas auto). */
export function getTableColumnShrinkCellSx(
  options?: TableColumnShrinkCellOptions,
): SxProps<Theme> {
  return [
    {
      width: TABLE_COLUMN_SHRINK_WIDTH,
      whiteSpace: 'nowrap',
      verticalAlign: 'middle',
      ...(options?.minWidth != null ? { minWidth: options.minWidth } : null),
      ...(options?.maxWidth != null ? { maxWidth: options.maxWidth } : null),
      ...(options?.align ? { textAlign: options.align } : null),
    },
    options?.extra,
  ].filter(Boolean) as SxProps<Theme>;
}

/** Celda elástica: ocupa el espacio horizontal restante. */
export function getTableColumnGrowCellSx(extra?: SxProps<Theme>): SxProps<Theme> {
  return [
    {
      width: TABLE_COLUMN_GROW_WIDTH,
      minWidth: 0,
    },
    extra,
  ].filter(Boolean) as SxProps<Theme>;
}

/** Estilos de celda/cabecera según ancho de columna. */
export function getTableColumnCellSx(width?: string | number): SxProps<Theme> | undefined {
  if (width == null) {
    return { minWidth: 96, width: 'auto' };
  }
  const w = typeof width === 'number' ? `${width}px` : String(width);
  if (w.endsWith('%')) {
    return {
      width: w,
      minWidth: 0,
      maxWidth: 'none',
      overflow: 'hidden',
      textOverflow: 'ellipsis',
      whiteSpace: 'nowrap',
      boxSizing: 'border-box',
    };
  }
  return {
    width: w,
    minWidth: w,
    maxWidth: w,
    boxSizing: 'border-box',
    overflow: 'hidden',
    textOverflow: 'ellipsis',
    whiteSpace: 'nowrap',
  };
}

/** Columna con ordenación cliente (patrón estándar de listados). */
export function buildSortColumn(
  id: string,
  label: ReactNode,
  orderBy: string,
  order: SortOrder,
  onSort: (key: string) => void,
  options?: Partial<CorporateTableColumn>
): CorporateTableColumn {
  const base: CorporateTableColumn = {
    id,
    label,
    align: options?.align,
    width: options?.width,
    header: options?.header,
    filter: options?.filter,
    sort: {
      active: orderBy === id,
      direction: tableSortDirection(orderBy, order, id),
      onSort: () => onSort(id),
    },
  };
  const width = inferColumnWidth(base);
  return width != null ? { ...base, width } : base;
}

/** Columna con filtro en cabecera (menú con búsqueda vía `CorporateTableColumnFilterMenu`). */
export function buildFilterColumn(
  id: string,
  label: ReactNode,
  filter: CorporateTableColumnFilter,
  options?: Partial<CorporateTableColumn>
): CorporateTableColumn {
  const base: CorporateTableColumn = {
    id,
    label,
    align: options?.align,
    width: options?.width,
    header: options?.header,
    filter,
    sort: options?.sort,
  };
  const width = inferColumnWidth(base);
  return width != null ? { ...base, width } : base;
}
