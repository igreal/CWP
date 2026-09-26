type TOptions = Record<string, unknown>;

const LABELS: Record<string, string> = {
  'common.cancel': 'Cancelar',
  'common.confirm': 'Confirmar',
  'common.perPage': 'Filas por página:',
  'common.selectNoResults': 'Sin resultados',
  'common.confirmDialog.unsavedTitle': 'Cambios sin guardar',
  'common.confirmDialog.unsavedHint': 'Los cambios no guardados se perderán.',
  'common.confirmDialog.discardChanges': 'Descartar cambios',
  'common.confirmDialog.unsavedMessage': '¿Quieres salir sin guardar los cambios?',
  'filters.clearColumn': 'Limpiar filtro',
};

export function useTranslation() {
  const t = (key: string, options?: TOptions | string) => {
    if (typeof options === 'string') {
      return options;
    }
    if (key === 'common.tablePaginationRange' && options) {
      const from = options.from ?? '';
      const to = options.to ?? '';
      const count = options.count ?? '';
      return `${from}-${to} de ${count}`;
    }
    return LABELS[key] ?? key;
  };

  return { t };
}
