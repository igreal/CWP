/**
 * Campo de texto / select corporativo.
 * Wrapper sobre MUI TextField (variant outlined) con estilos del tema unificado.
 *
 * Select con muchas opciones usa Autocomplete con filtro integrado (prop `searchable`).
 */

import React, { useMemo } from 'react';
import { useTranslation } from '../../i18n/useTranslation';
import { Autocomplete, TextField, TextFieldProps, MenuItem } from '@mui/material';
import { corporateTextFieldRootSx, estimateMinWidthPxFromTexts } from '../../theme/corporateFieldStyles';
import {
  corporateSelectAutoWidthSx,
  getCorporateOutlinedNotchLegendSx,
  outlinedFieldNoLabelSx,
  toolbarOutlinedFieldSx,
} from '../../theme/interactiveControls';

export type CorporateTextFieldProps = TextFieldProps & {
  /** Buscador en el desplegable (solo con `select`). Por defecto: auto si hay ≥ searchableMinOptions. */
  searchable?: boolean;
  /** Umbral de opciones para activar búsqueda automática. Por defecto 5. */
  searchableMinOptions?: number;
};

type SelectOption = {
  value: string;
  label: string;
  disabled?: boolean;
};

function getNodeText(node: React.ReactNode): string {
  if (node == null || typeof node === 'boolean') return '';
  if (typeof node === 'string' || typeof node === 'number') return String(node);
  if (Array.isArray(node)) return node.map(getNodeText).join(' ');
  if (React.isValidElement<{ children?: React.ReactNode }>(node)) {
    return getNodeText(node.props.children);
  }
  return '';
}

function isMenuItemElement(
  child: React.ReactNode
): child is React.ReactElement<{ value?: unknown; children?: React.ReactNode; disabled?: boolean }> {
  if (!React.isValidElement(child)) return false;
  return child.type === MenuItem;
}

function collectMenuItems(children: React.ReactNode): React.ReactElement[] {
  const items: React.ReactElement[] = [];
  React.Children.forEach(children, (child) => {
    if (isMenuItemElement(child)) items.push(child);
  });
  return items;
}

function menuItemsToOptions(items: React.ReactElement[]): SelectOption[] {
  return items.map((item) => {
    const raw = item.props.value;
    return {
      value: raw === undefined || raw === null ? '' : String(raw),
      label: getNodeText(item.props.children),
      disabled: Boolean(item.props.disabled),
    };
  });
}

function getSelectDisplayText(
  value: unknown,
  options: SelectOption[],
  selectProps?: TextFieldProps['SelectProps']
): string {
  const str = value === undefined || value === null ? '' : String(value);
  if (selectProps?.renderValue) {
    const rendered = selectProps.renderValue(str as string);
    return getNodeText(rendered as React.ReactNode);
  }
  if (str === '') return '';
  const opt = options.find((o) => o.value === str);
  return opt?.label ?? str;
}

function collectSelectMinWidthTexts(
  label: React.ReactNode,
  options: SelectOption[],
  value: unknown,
  selectProps?: TextFieldProps['SelectProps']
): string[] {
  const texts = [getNodeText(label), ...options.map((o) => o.label)];
  if (selectProps?.displayEmpty && selectProps.renderValue) {
    texts.push(getSelectDisplayText('', options, selectProps));
  }
  texts.push(getSelectDisplayText(value, options, selectProps));
  return texts;
}

export const CorporateTextField: React.FC<CorporateTextFieldProps> = ({
  variant = 'outlined',
  select,
  searchable,
  searchableMinOptions = 5,
  label,
  InputLabelProps,
  SelectProps: _selectProps,
  children,
  sx,
  value,
  onChange,
  name,
  disabled,
  error,
  helperText,
  fullWidth,
  size,
  id,
  multiline,
  InputProps: inputPropsProp,
  ...rest
}) => {
  const { t } = useTranslation();

  const menuItems = useMemo(
    () => (select && children ? collectMenuItems(children) : []),
    [select, children]
  );

  const options = useMemo(() => menuItemsToOptions(menuItems), [menuItems]);

  const enableSearch =
    Boolean(select) &&
    options.length > 0 &&
    (searchable ?? options.length >= searchableMinOptions);

  const fieldSize = size ?? 'small';

  const hasFloatingLabel = label != null && label !== '';
  const isPlaceholderOnly = !hasFloatingLabel && rest.placeholder != null && rest.placeholder !== '';

  const labelProps =
    hasFloatingLabel
      ? { shrink: true as const, ...InputLabelProps }
      : InputLabelProps;

  const mergedInputProps = hasFloatingLabel
    ? { notched: true as const, ...inputPropsProp }
    : isPlaceholderOnly
      ? { notched: false as const, ...inputPropsProp }
      : inputPropsProp;

  const isOutlinedSmall = variant === 'outlined' && fieldSize === 'small';
  const isMultiline = Boolean(multiline);

  const isCompactSelect = Boolean(select) && !fullWidth;

  const selectMinWidthSx = useMemo(() => {
    if (!isCompactSelect) return {};
    const floor = estimateMinWidthPxFromTexts(
      collectSelectMinWidthTexts(label, options, value, _selectProps)
    );
    return { minWidth: floor, width: 'auto', flex: '0 0 auto', flexShrink: 0 };
  }, [isCompactSelect, label, options, value, _selectProps]);

  const mergedSx = [
    corporateTextFieldRootSx,
    fullWidth ? { width: '100%' } : { width: 'auto' },
    isOutlinedSmall && !isPlaceholderOnly && !isMultiline ? toolbarOutlinedFieldSx : {},
    isOutlinedSmall && (isPlaceholderOnly || !hasFloatingLabel) ? outlinedFieldNoLabelSx : {},
    hasFloatingLabel ? { overflow: 'visible', ...getCorporateOutlinedNotchLegendSx() } : {},
    ...(Array.isArray(sx) ? sx : sx ? [sx] : []),
    ...(isCompactSelect ? [corporateSelectAutoWidthSx, selectMinWidthSx] : []),
  ];

  if (enableSearch) {
    const currentValue = value === undefined || value === null ? '' : String(value);
    const selectedOption = options.find((o) => o.value === currentValue) ?? null;

    return (
      <Autocomplete
        id={id}
        fullWidth={fullWidth}
        disabled={disabled}
        sx={isCompactSelect ? [corporateSelectAutoWidthSx, selectMinWidthSx] : undefined}
        size={fieldSize === 'medium' ? 'medium' : 'small'}
        options={options}
        value={selectedOption}
        getOptionLabel={(opt) => opt.label}
        isOptionEqualToValue={(a, b) => a.value === b.value}
        getOptionDisabled={(opt) => Boolean(opt.disabled)}
        noOptionsText={t('common.selectNoResults')}
        onChange={(_, newOption) => {
          onChange?.({
            target: { value: newOption?.value ?? '', name: name ?? '' },
          } as React.ChangeEvent<HTMLInputElement>);
        }}
        renderInput={(params) => (
          <TextField
            {...params}
            {...rest}
            variant={variant}
            size={fieldSize}
            label={label}
            error={error}
            helperText={helperText}
            name={name}
            InputLabelProps={labelProps}
            InputProps={{
              ...params.InputProps,
              ...mergedInputProps,
            }}
            sx={mergedSx}
          />
        )}
      />
    );
  }

  return (
    <TextField
      variant={variant}
      select={select}
      label={label}
      InputLabelProps={labelProps}
      InputProps={mergedInputProps}
      sx={mergedSx}
      value={value}
      onChange={onChange}
      name={name}
      disabled={disabled}
      error={error}
      helperText={helperText}
      fullWidth={fullWidth}
      size={fieldSize}
      id={id}
      multiline={multiline}
      SelectProps={{
        ..._selectProps,
        ...(hasFloatingLabel ? { notched: true as const } : {}),
      }}
      {...rest}
    >
      {children}
    </TextField>
  );
};
