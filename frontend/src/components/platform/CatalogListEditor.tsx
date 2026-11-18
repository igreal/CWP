import { Box, IconButton, TextField, Typography } from '@mui/material';
import AddIcon from '@mui/icons-material/Add';
import DeleteOutlineIcon from '@mui/icons-material/DeleteOutline';
import { CorporateButton } from '../ui';

import { typeScale } from '../../theme/designTokens';

type Props = {
  items: string[];
  onChange: (items: string[]) => void;
  placeholder?: string;
  addLabel?: string;
  emptyHint?: string;
};

export function CatalogListEditor({
  items,
  onChange,
  placeholder = 'Añadir criterio…',
  addLabel = 'Añadir fila',
  emptyHint = 'Añade al menos un criterio.',
}: Props) {
  const updateItem = (index: number, value: string) => {
    onChange(items.map((item, i) => (i === index ? value : item)));
  };

  const removeItem = (index: number) => {
    onChange(items.filter((_, i) => i !== index));
  };

  const addItem = () => {
    onChange([...items, '']);
  };

  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1 }}>
      {items.length === 0 && (
        <Typography sx={{ fontSize: typeScale.body, color: 'text.secondary' }}>{emptyHint}</Typography>
      )}
      {items.map((item, index) => (
        <Box key={index} sx={{ display: 'flex', gap: 1, alignItems: 'flex-start' }}>
          <TextField
            size="small"
            fullWidth
            value={item}
            onChange={(e) => updateItem(index, e.target.value)}
            placeholder={placeholder}
          />
          <IconButton
            size="small"
            aria-label="Eliminar fila"
            onClick={() => removeItem(index)}
            sx={{ mt: 0.25 }}
          >
            <DeleteOutlineIcon fontSize="small" />
          </IconButton>
        </Box>
      ))}
      <CorporateButton
        variant="outlined"
        size="small"
        startIcon={<AddIcon />}
        onClick={addItem}
        sx={{ alignSelf: 'flex-start' }}
      >
        {addLabel}
      </CorporateButton>
    </Box>
  );
}
