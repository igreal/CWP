import { IconButton, ListItemIcon, ListItemText, Menu, MenuItem, Tooltip } from '@mui/material';
import DarkModeOutlinedIcon from '@mui/icons-material/DarkModeOutlined';
import LightModeOutlinedIcon from '@mui/icons-material/LightModeOutlined';
import SettingsBrightnessOutlinedIcon from '@mui/icons-material/SettingsBrightnessOutlined';
import CheckIcon from '@mui/icons-material/Check';
import { useState } from 'react';
import {
  ACTIVE_THEME_MODE,
  ThemePreference,
  getThemePreference,
  setThemePreference,
} from '../theme/themeMode';

const OPTIONS: { value: ThemePreference; label: string; Icon: typeof DarkModeOutlinedIcon }[] = [
  { value: 'system', label: 'Como el sistema', Icon: SettingsBrightnessOutlinedIcon },
  { value: 'light', label: 'Claro', Icon: LightModeOutlinedIcon },
  { value: 'dark', label: 'Oscuro', Icon: DarkModeOutlinedIcon },
];

/** Selector de tema (sistema · claro · oscuro) para la cabecera y las páginas públicas. */
export function ThemeMenuButton({ size = 'small' }: { size?: 'small' | 'medium' }) {
  const [anchor, setAnchor] = useState<null | HTMLElement>(null);
  const pref = getThemePreference();
  const CurrentIcon = ACTIVE_THEME_MODE === 'light' ? LightModeOutlinedIcon : DarkModeOutlinedIcon;

  return (
    <>
      <Tooltip title="Tema">
        <IconButton size={size} onClick={(e) => setAnchor(e.currentTarget)} aria-label="Cambiar tema">
          <CurrentIcon fontSize="small" />
        </IconButton>
      </Tooltip>
      <Menu anchorEl={anchor} open={Boolean(anchor)} onClose={() => setAnchor(null)}>
        {OPTIONS.map(({ value, label, Icon }) => (
          <MenuItem
            key={value}
            selected={pref === value}
            onClick={() => {
              setAnchor(null);
              setThemePreference(value);
            }}
          >
            <ListItemIcon>
              <Icon fontSize="small" />
            </ListItemIcon>
            <ListItemText>{label}</ListItemText>
            {pref === value && <CheckIcon fontSize="small" sx={{ ml: 2 }} />}
          </MenuItem>
        ))}
      </Menu>
    </>
  );
}
