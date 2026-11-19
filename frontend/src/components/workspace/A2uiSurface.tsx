/**
 * Renderer A2UI v1.0 (catálogo básico) con componentes MUI. Solo pinta tipos conocidos; lo
 * desconocido se ignora. Las acciones vuelven al agente como mensaje en la conversación.
 */
import { Fragment, useMemo, useState, type ReactNode } from 'react';
import {
  Box,
  Button,
  Card,
  CardContent,
  Checkbox,
  Chip,
  Dialog,
  DialogContent,
  Divider,
  FormControlLabel,
  Slider,
  Tab,
  Tabs,
  TextField,
  Typography,
} from '@mui/material';
import { A2uiComponent, A2uiData, A2uiSurfaceSpec, asText, headingOf, isBinding, resolveValue, setPointer } from '../../utils/a2ui';

const JUSTIFY: Record<string, string> = {
  start: 'flex-start', center: 'center', end: 'flex-end', spaceBetween: 'space-between',
  spaceAround: 'space-around', spaceEvenly: 'space-evenly', stretch: 'stretch',
};
const ALIGN: Record<string, string> = { start: 'flex-start', center: 'center', end: 'flex-end', stretch: 'stretch' };

export function A2uiSurface({
  surface,
  onAction,
}: {
  surface: A2uiSurfaceSpec;
  onAction: (name: string, context: unknown, userMessage?: string) => void;
}) {
  const [data, setData] = useState<A2uiData>(surface.data ?? {});
  const byId = useMemo(() => new Map(surface.components.map((c) => [c.id, c])), [surface]);
  const [tabState, setTabState] = useState<Record<string, number>>({});
  const [openModal, setOpenModal] = useState<string | null>(null);

  const val = (v: unknown) => resolveValue(v, data);
  const bind = (c: A2uiComponent) => (next: unknown) => {
    if (isBinding(c.value)) setData((d) => setPointer(d, (c.value as { '@path': string })['@path'], next));
  };

  const render = (id: string | undefined, depth = 0): ReactNode => {
    const c = id ? byId.get(id) : undefined;
    if (!c || depth > 40) return null;
    const weight = typeof c.weight === 'number' ? { flex: c.weight } : {};
    const children = (key: string) => (Array.isArray(c[key]) ? (c[key] as string[]) : []);
    switch (c.component) {
      case 'Text': {
        const { level, text } = headingOf(asText(val(c.text)));
        const variant = level ? (`h${Math.min(level + 3, 6)}` as 'h4') : c.variant === 'caption' ? 'caption' : 'body2';
        return <Typography key={c.id} variant={variant} sx={{ ...weight, whiteSpace: 'pre-wrap' }}>{text}</Typography>;
      }
      case 'Image': {
        const url = asText(val(c.url));
        return url.startsWith('https://') ? (
          <Box key={c.id} component="img" src={url} alt={asText(val(c.description))} referrerPolicy="no-referrer"
            sx={{ maxWidth: '100%', objectFit: (c.fit as string) === 'scaleDown' ? 'scale-down' : (c.fit as 'cover') ?? 'contain', borderRadius: c.variant === 'avatar' ? '50%' : 1, ...weight }} />
        ) : null;
      }
      case 'Icon':
        return <Chip key={c.id} size="small" label={asText(val(c.name))} variant="outlined" />;
      case 'Video':
      case 'AudioPlayer': {
        const url = asText(val(c.url));
        if (!url.startsWith('https://')) return null;
        return c.component === 'Video'
          ? <Box key={c.id} component="video" controls src={url} sx={{ maxWidth: '100%' }} />
          : <Box key={c.id} component="audio" controls src={url} />;
      }
      case 'Row':
      case 'Column':
      case 'List': {
        const row = c.component === 'Row' || (c.component === 'List' && c.direction === 'horizontal');
        return (
          <Box key={c.id} sx={{ display: 'flex', flexDirection: row ? 'row' : 'column', gap: 1, flexWrap: row ? 'wrap' : 'nowrap',
            justifyContent: JUSTIFY[c.justify as string] ?? 'flex-start', alignItems: ALIGN[c.align as string] ?? (row ? 'center' : 'stretch'), ...weight }}>
            {children('children').map((ch) => <Fragment key={ch}>{render(ch, depth + 1)}</Fragment>)}
          </Box>
        );
      }
      case 'Card':
        return <Card key={c.id} variant="outlined" sx={weight}><CardContent>{render(c.child as string, depth + 1)}</CardContent></Card>;
      case 'Divider':
        return <Divider key={c.id} orientation={c.axis === 'vertical' ? 'vertical' : 'horizontal'} flexItem />;
      case 'Tabs': {
        const tabs = Array.isArray(c.tabs) ? (c.tabs as { title?: unknown; child?: string }[]) : [];
        const sel = tabState[c.id] ?? 0;
        return (
          <Box key={c.id} sx={weight}>
            <Tabs value={sel} onChange={(_, v) => setTabState((s) => ({ ...s, [c.id]: v }))}>
              {tabs.map((t, i) => <Tab key={i} value={i} label={asText(val(t.title))} />)}
            </Tabs>
            <Box sx={{ pt: 1 }}>{render(tabs[sel]?.child, depth + 1)}</Box>
          </Box>
        );
      }
      case 'Modal':
        return (
          <Fragment key={c.id}>
            <Box onClick={() => setOpenModal(c.id)} sx={{ cursor: 'pointer', display: 'inline-block' }}>{render(c.trigger as string, depth + 1)}</Box>
            <Dialog open={openModal === c.id} onClose={() => setOpenModal(null)} maxWidth="md" fullWidth>
              <DialogContent>{render(c.content as string, depth + 1)}</DialogContent>
            </Dialog>
          </Fragment>
        );
      case 'Button': {
        const action = c.action as { event?: { name: string; context?: unknown; userMessage?: unknown } } | undefined;
        return (
          <Button key={c.id} size="small" sx={weight}
            variant={c.variant === 'primary' ? 'contained' : c.variant === 'borderless' ? 'text' : 'outlined'}
            onClick={() => action?.event && onAction(action.event.name, val(action.event.context ?? {}), asText(val(action.event.userMessage)) || undefined)}>
            {render(c.child as string, depth + 1) ?? 'Aceptar'}
          </Button>
        );
      }
      case 'TextField': {
        const variant = c.variant as string;
        return (
          <TextField key={c.id} size="small" fullWidth sx={weight} label={asText(val(c.label))} placeholder={asText(val(c.placeholder))}
            value={asText(val(c.value))} multiline={variant === 'longText'} minRows={variant === 'longText' ? 3 : undefined}
            type={variant === 'number' ? 'number' : variant === 'obscured' ? 'password' : 'text'}
            onChange={(e) => bind(c)(variant === 'number' ? Number(e.target.value) : e.target.value)} />
        );
      }
      case 'CheckBox':
        return <FormControlLabel key={c.id} label={asText(val(c.label))} control={<Checkbox checked={!!val(c.value)} onChange={(e) => bind(c)(e.target.checked)} />} />;
      case 'ChoicePicker': {
        const options = Array.isArray(c.options) ? (c.options as { label?: unknown; value: string }[]) : [];
        const selected = (val(c.value) as string[] | undefined) ?? [];
        const single = c.variant === 'mutuallyExclusive';
        return (
          <Box key={c.id} sx={weight}>
            <Typography variant="caption">{asText(val(c.label))}</Typography>
            <Box sx={{ display: 'flex', flexWrap: 'wrap', gap: 0.5 }}>
              {options.map((o) => {
                const on = selected.includes(o.value);
                return <Chip key={o.value} label={asText(val(o.label))} color={on ? 'primary' : 'default'} variant={on ? 'filled' : 'outlined'}
                  onClick={() => bind(c)(single ? [o.value] : on ? selected.filter((x) => x !== o.value) : [...selected, o.value])} />;
              })}
            </Box>
          </Box>
        );
      }
      case 'Slider':
        return (
          <Box key={c.id} sx={{ px: 1, ...weight }}>
            <Typography variant="caption">{asText(val(c.label))}</Typography>
            <Slider size="small" min={Number(val(c.min) ?? 0)} max={Number(val(c.max) ?? 100)} value={Number(val(c.value) ?? 0)}
              valueLabelDisplay="auto" onChange={(_, v) => bind(c)(v)} />
          </Box>
        );
      case 'DateTimeInput': {
        const type = c.enableDate === false ? 'time' : c.enableTime ? 'datetime-local' : 'date';
        return <TextField key={c.id} size="small" type={type} label={asText(val(c.label))} value={asText(val(c.value))}
          InputLabelProps={{ shrink: true }} onChange={(e) => bind(c)(e.target.value)} sx={weight} />;
      }
      default:
        return null;
    }
  };

  return <Box sx={{ p: 1.5 }}>{render('root')}</Box>;
}
