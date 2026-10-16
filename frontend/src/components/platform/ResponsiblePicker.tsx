import { useCallback, useEffect, useMemo, useState } from 'react';
import { Autocomplete, TextField } from '@mui/material';
import { apiService } from '../../services/api';
import { corporatePickerFieldSx } from '../../theme/corporateFieldStyles';

export type UserPickerOption = {
  id: string;
  email: string;
  display_name: string;
};

type Props = {
  userId: string | null;
  onUserIdChange: (userId: string | null) => void;
  /** Etiqueta cacheada del API cuando aún no está en options. */
  displayLabel?: string | null;
  label?: string;
  helperText?: string;
  fullWidth?: boolean;
  disabled?: boolean;
  required?: boolean;
};

export function userOptionLabel(u: UserPickerOption): string {
  const name = (u.display_name || '').trim();
  return name ? `${name} (${u.email})` : u.email;
}

export function ResponsiblePicker({
  userId,
  onUserIdChange,
  displayLabel,
  label = 'Responsable',
  helperText = 'Usuario activo de Kiril (obligatorio para gobernanza)',
  fullWidth = true,
  disabled = false,
  required = false,
}: Props) {
  const [options, setOptions] = useState<UserPickerOption[]>([]);
  const [loading, setLoading] = useState(false);
  const [inputValue, setInputValue] = useState('');

  const fetchUsers = useCallback(async (q: string) => {
    setLoading(true);
    try {
      const rows = await apiService.searchUsersPicker(q.trim() || undefined);
      setOptions(rows);
    } catch {
      setOptions([]);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    const t = window.setTimeout(() => {
      void fetchUsers(inputValue);
    }, 280);
    return () => window.clearTimeout(t);
  }, [inputValue, fetchUsers]);

  useEffect(() => {
    if (!userId) return;
    let cancelled = false;
    apiService
      .getUserPickerEntry(userId)
      .then((row) => {
        if (cancelled) return;
        setOptions((prev) => (prev.some((p) => p.id === row.id) ? prev : [row, ...prev]));
      })
      .catch(() => undefined);
    return () => {
      cancelled = true;
    };
  }, [userId]);

  const selected = useMemo(() => {
    if (!userId) return null;
    return options.find((o) => o.id === userId) ?? null;
  }, [userId, options]);

  useEffect(() => {
    if (selected) setInputValue(userOptionLabel(selected));
    else if (!userId && displayLabel) setInputValue(displayLabel);
    else if (!userId) setInputValue('');
  }, [selected, userId, displayLabel]);

  return (
    <Autocomplete
      fullWidth={fullWidth}
      disabled={disabled}
      loading={loading}
      options={options}
      filterOptions={(x) => x}
      getOptionLabel={(opt) => userOptionLabel(opt)}
      isOptionEqualToValue={(a, b) => a.id === b.id}
      value={selected}
      inputValue={inputValue}
      onInputChange={(_, next, reason) => {
        if (reason === 'input') setInputValue(next);
      }}
      onChange={(_, next) => {
        onUserIdChange(next?.id ?? null);
        if (next) setInputValue(userOptionLabel(next));
      }}
      renderInput={(params) => (
        <TextField
          {...params}
          label={label}
          helperText={helperText}
          required={required}
          size="medium"
          variant="outlined"
          InputLabelProps={{ shrink: true }}
          sx={corporatePickerFieldSx}
        />
      )}
    />
  );
}
