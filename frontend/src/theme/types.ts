/**
 * TypeScript Types para el sistema de diseño
 */

// Extender el tema de Material UI con nuestros tokens personalizados
declare module '@mui/material/styles' {
  interface BadgeColorSet {
    main: string;
    light: string;
    dark: string;
    contrastText: string;
    vibrant?: string;
    subtle?: string;
  }

  interface Theme {
    custom: {
      colors: {
        logo: {
          main: string;
          light: string;
          dark: string;
          contrastText: string;
          onPrimary?: string;
          onAccent?: string;
        };
        accent: {
          main: string;
          light: string;
          dark: string;
          contrastText: string;
        };
        accentSecondary: {
          main: string;
          light: string;
          dark: string;
          contrastText: string;
        };
        text: {
          primary: string;
          secondary: string;
          disabled: string;
          hint: string;
          helper: string;
        };
        background: {
          default: string;
          paper: string;
          secondary: string;
          elevated: string;
          dark: string;
          button: string;
        };
        neutral: {
          main: string;
          light: string;
          dark: string;
        };
        success: {
          main: string;
          light: string;
          dark: string;
          contrastText: string;
        };
        badge: {
          success: BadgeColorSet;
          error: BadgeColorSet;
          warning: BadgeColorSet;
          info: BadgeColorSet;
          accent: BadgeColorSet;
          accentSecondary: BadgeColorSet;
          neutral: BadgeColorSet;
        };
        icon: {
          default: string;
          highlighted: string;
          disabled: string;
        };
        tab: {
          default: string;
          selected: string;
          disabled: string;
        };
        link: {
          main: string;
          hover: string;
          active: string;
        };
        border?: {
          subtle: string;
          strong: string;
        };
      };
      gradients: {
        primary: string;
        primaryReverse: string;
        accent: string;
        accentSecondary: string;
        logo: string;
        logoToPrimary: string;
        overlay: string;
        overlayLight: string;
        hero: string;
      };
      logoPaths: {
        horizontal?: string;
        horizontalOnPrimary?: string;
        mobile?: string;
        mobileOnPrimary?: string;
        vertical?: string;
        favicon?: string;
        light: string;
        dark: string;
        lightPng: string;
        darkPng: string;
      };
      shape: {
        borderRadius: {
          none: number;
          small: number;
          medium: number;
          large: number;
          xlarge: number;
          round: string;
        };
        borderWidth: {
          thin: number;
          medium: number;
          thick: number;
        };
      };
      typography: {
        fontFamily: string;
        fontFamilyDisplay: string;
        fontWeight: {
          regular: number;
          medium: number;
          semibold: number;
          bold: number;
          black?: number;
        };
        lineHeight?: {
          display?: number;
          heading?: number;
          page?: number;
          subheading?: number;
          section?: number;
          body?: number;
          small?: number;
          tight?: number;
          micro?: number;
        };
        fontSize?: {
          display?: string;
          h1?: string;
          h2?: string;
          h3?: string;
          h4?: string;
          h5?: string;
          body?: string;
          link?: string;
          small?: string;
          caption?: string;
          eyebrow?: string;
          micro?: string;
          subtitle?: string;
          title?: string;
          page?: string;
          heading?: string;
        };
      };
      mode: 'light' | 'dark';
    };
  }

  interface ThemeOptions {
    custom?: {
      colors?: {
        logo?: {
          main?: string;
          light?: string;
          dark?: string;
          contrastText?: string;
          onPrimary?: string;
          onAccent?: string;
        };
        accent?: {
          main?: string;
          light?: string;
          dark?: string;
          contrastText?: string;
        };
        accentSecondary?: {
          main?: string;
          light?: string;
          dark?: string;
          contrastText?: string;
        };
        neutral?: {
          main?: string;
          light?: string;
          dark?: string;
        };
        success?: {
          main?: string;
          light?: string;
          dark?: string;
          contrastText?: string;
        };
        badge?: {
          success?: BadgeColorSet;
          error?: BadgeColorSet;
          warning?: BadgeColorSet;
          info?: BadgeColorSet;
          accent?: BadgeColorSet;
          accentSecondary?: BadgeColorSet;
          neutral?: BadgeColorSet;
        };
        icon?: {
          default?: string;
          highlighted?: string;
          disabled?: string;
        };
        tab?: {
          default?: string;
          selected?: string;
          disabled?: string;
        };
        link?: {
          main?: string;
          hover?: string;
          active?: string;
        };
      };
      gradients?: {
        primary?: string;
        primaryReverse?: string;
        accent?: string;
        accentSecondary?: string;
        logo?: string;
        logoToPrimary?: string;
        overlay?: string;
        overlayLight?: string;
        hero?: string;
      };
      logoPaths?: {
        horizontal?: string;
        horizontalOnPrimary?: string;
        mobile?: string;
        mobileOnPrimary?: string;
        vertical?: string;
        favicon?: string;
        light?: string;
        dark?: string;
        lightPng?: string;
        darkPng?: string;
      };
      shape?: {
        borderRadius?: {
          none?: number;
          small?: number;
          medium?: number;
          large?: number;
          xlarge?: number;
          round?: string;
        };
        borderWidth?: {
          thin?: number;
          medium?: number;
          thick?: number;
        };
      };
      typography?: {
        fontFamily?: string;
        fontFamilyDisplay?: string;
        fontWeight?: {
          regular?: number;
          medium?: number;
          semibold?: number;
          bold?: number;
        };
        fontSize?: {
          display?: string;
          h1?: string;
          h2?: string;
          h3?: string;
          h4?: string;
          h5?: string;
          body?: string;
          link?: string;
          small?: string;
          caption?: string;
          eyebrow?: string;
          micro?: string;
          subtitle?: string;
          title?: string;
          page?: string;
          heading?: string;
        };
      };
      mode?: 'light' | 'dark';
    };
  }
}

// Tipos para usar en componentes
export type ColorVariant = 'primary' | 'accent' | 'accentSecondary' | 'success' | 'warning' | 'error' | 'info';
export type TypographyVariant = 'display' | 'body' | 'ui';

