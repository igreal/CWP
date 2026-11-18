/**
 * Tema claro / oscuro.
 *
 * La preferencia (sistema, claro u oscuro) vive en el navegador. El modo se resuelve UNA vez,
 * al cargar la página y antes de construir los tokens: todo el sistema de diseño (colores,
 * estilos derivados, tema de MUI) se calcula ya con la paleta correcta. Cambiar de tema recarga
 * la consola (es instantáneo y la sesión se conserva).
 */
export type ThemeMode = 'light' | 'dark';
export type ThemePreference = 'system' | 'light' | 'dark';

const STORAGE_KEY = 'cwp_theme';

function systemMode(): ThemeMode {
  try {
    if (typeof window !== 'undefined' && window.matchMedia?.('(prefers-color-scheme: light)').matches) {
      return 'light';
    }
  } catch {
    // sin matchMedia: oscuro
  }
  return 'dark';
}

export function getThemePreference(): ThemePreference {
  try {
    const v = window.localStorage.getItem(STORAGE_KEY);
    if (v === 'light' || v === 'dark' || v === 'system') return v;
  } catch {
    // almacenamiento no disponible
  }
  return 'system';
}

function resolve(pref: ThemePreference): ThemeMode {
  return pref === 'system' ? systemMode() : pref;
}

/** Modo con el que se ha construido esta carga de la consola. */
export const ACTIVE_THEME_MODE: ThemeMode = typeof window === 'undefined' ? 'dark' : resolve(getThemePreference());

export function setThemePreference(pref: ThemePreference): void {
  try {
    window.localStorage.setItem(STORAGE_KEY, pref);
  } catch {
    // sin almacenamiento: solo esta carga
  }
  if (resolve(pref) !== ACTIVE_THEME_MODE) window.location.reload();
}

/** Marca el documento y, en modo «sistema», sigue los cambios de macOS/Windows. */
export function installThemeMode(): void {
  if (typeof document === 'undefined') return;
  const root = document.documentElement;
  root.dataset.theme = ACTIVE_THEME_MODE;
  root.style.colorScheme = ACTIVE_THEME_MODE;
  const meta = document.querySelector('meta[name="theme-color"]');
  meta?.setAttribute('content', ACTIVE_THEME_MODE === 'light' ? '#F4F4F2' : '#000000');
  try {
    window.matchMedia('(prefers-color-scheme: light)').addEventListener('change', () => {
      if (getThemePreference() === 'system' && systemMode() !== ACTIVE_THEME_MODE) window.location.reload();
    });
  } catch {
    // navegadores antiguos: sin seguimiento en vivo
  }
}
