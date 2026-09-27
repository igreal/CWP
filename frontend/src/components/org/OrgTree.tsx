/**
 * Organigrama jerárquico por puestos (dependencia «reporta a»), con personas,
 * digital workers asociados y avance de IA en cada nodo.
 */
import React, { useMemo } from 'react';
import { Box, Stack, Tooltip, Typography } from '@mui/material';
import { colors } from '../../theme/designTokens';
import type { OrgPositionOut, OrgUnitOut } from '../../types/org';
import { AgentDot, MonoLabel, SegmentBar, Tag } from './orgUi';

const LINE = `1px solid ${colors.border.strong}`;
const GAP_Y = '20px';
const CARD_W = 190;

type Props = {
  positions: OrgPositionOut[];
  units: OrgUnitOut[];
  highlightUnitIds?: Set<string> | null;
  selectedId?: string | null;
  onSelect: (p: OrgPositionOut) => void;
};

export function OrgTree({ positions, units, highlightUnitIds, selectedId, onSelect }: Props) {
  const { roots, children } = useMemo(() => {
    const ids = new Set(positions.map((p) => p.id));
    const byBoss = new Map<string, OrgPositionOut[]>();
    const rootList: OrgPositionOut[] = [];
    for (const p of positions) {
      if (p.reports_to_id && ids.has(p.reports_to_id) && p.reports_to_id !== p.id) {
        const arr = byBoss.get(p.reports_to_id) ?? [];
        arr.push(p);
        byBoss.set(p.reports_to_id, arr);
      } else {
        rootList.push(p);
      }
    }
    return { roots: rootList, children: byBoss };
  }, [positions]);

  const unitName = useMemo(() => new Map(units.map((u) => [u.id, u.name])), [units]);

  const renderNode = (p: OrgPositionOut, trail: Set<string>): React.ReactNode => {
    const kids = trail.has(p.id) ? [] : children.get(p.id) ?? [];
    const nextTrail = new Set(trail).add(p.id);
    return (
      <Box sx={{ display: 'flex', flexDirection: 'column', alignItems: 'center', flexShrink: 0, width: 'max-content' }}>
        <PositionCard
          p={p}
          unitName={p.unit_id ? unitName.get(p.unit_id) : undefined}
          dim={Boolean(highlightUnitIds && !(p.unit_id && highlightUnitIds.has(p.unit_id)))}
          selected={selectedId === p.id}
          onClick={() => onSelect(p)}
        />
        {kids.length > 0 && (
          <>
            <Box sx={{ width: '1px', height: GAP_Y, borderLeft: LINE }} />
            <Box sx={{ display: 'flex', alignItems: 'flex-start', width: 'max-content' }}>
              {kids.map((k) => (
                <Box
                  key={k.id}
                  sx={{
                    position: 'relative',
                    flexShrink: 0,
                    pt: GAP_Y,
                    px: 1.5,
                    display: 'flex',
                    flexDirection: 'column',
                    alignItems: 'center',
                    '&::before, &::after': {
                      content: '""',
                      position: 'absolute',
                      top: 0,
                      width: '50%',
                      height: GAP_Y,
                      borderTop: LINE,
                    },
                    '&::before': { left: 0 },
                    '&::after': { right: 0, borderLeft: LINE },
                    '&:first-of-type::before': { borderTop: 'none' },
                    '&:last-of-type::after': { borderTop: 'none' },
                  }}
                >
                  {renderNode(k, nextTrail)}
                </Box>
              ))}
            </Box>
          </>
        )}
      </Box>
    );
  };

  if (!positions.length) {
    return (
      <Typography variant="body2" color="text.secondary" sx={{ py: 8, textAlign: 'center' }}>
        Aún no hay puestos. Crea el primero para empezar el organigrama.
      </Typography>
    );
  }

  return (
    <Box sx={{ overflowX: 'auto', pb: 4 }}>
      <Stack direction="row" spacing={8} sx={{ width: 'max-content', minWidth: '100%', justifyContent: 'center', pt: 2 }}>
        {roots.map((r) => (
          <Box key={r.id} sx={{ flexShrink: 0 }}>{renderNode(r, new Set())}</Box>
        ))}
      </Stack>
    </Box>
  );
}

function PositionCard({
  p,
  unitName,
  dim,
  selected,
  onClick,
}: {
  p: OrgPositionOut;
  unitName?: string;
  dim: boolean;
  selected: boolean;
  onClick: () => void;
}) {
  const agents = new Map<string, { name: string; relation: string }>();
  for (const person of p.people) {
    for (const a of person.agents) {
      const prev = agents.get(a.id);
      if (!prev || a.relation === 'responsable') agents.set(a.id, { name: a.name, relation: a.relation });
    }
  }
  const agentList = [...agents.values()].sort((a, b) => (a.relation === b.relation ? a.name.localeCompare(b.name) : a.relation === 'responsable' ? -1 : 1));
  const m = p.metrics;
  return (
    <Box
      role="button"
      tabIndex={0}
      onClick={onClick}
      onKeyDown={(e) => {
        if (e.key === 'Enter' || e.key === ' ') {
          e.preventDefault();
          onClick();
        }
      }}
      sx={{
        width: CARD_W,
        flexShrink: 0,
        textAlign: 'left',
        bgcolor: colors.background.paper,
        border: `1px solid ${selected ? colors.text.primary : colors.border.strong}`,
        borderRadius: '12px',
        p: 3,
        cursor: 'pointer',
        opacity: dim ? 0.35 : 1,
        transition: 'border-color 120ms, opacity 120ms',
        '&:hover, &:focus-visible': { borderColor: colors.text.secondary, outline: 'none' },
      }}
    >
      <Stack direction="row" justifyContent="space-between" alignItems="baseline" spacing={1}>
        <MonoLabel sx={{ color: colors.text.primary, whiteSpace: 'nowrap', flexShrink: 0 }}>{p.code}</MonoLabel>
        {unitName ? (
          <MonoLabel sx={{ fontSize: '10px', textAlign: 'right', whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis', minWidth: 0 }}>
            {unitName}
          </MonoLabel>
        ) : null}
      </Stack>
      <Typography sx={{ fontSize: '15px', lineHeight: 1.3, mt: 1, color: colors.text.primary, fontWeight: 500 }}>
        {p.title}
      </Typography>

      <Box sx={{ mt: 2, minHeight: 20 }}>
        {p.vacante ? (
          <Tag tone="alert">Vacante</Tag>
        ) : (
          <Typography sx={{ fontSize: '13px', color: colors.text.secondary, lineHeight: 1.4 }}>
            {p.people.map((x) => x.full_name).join(' · ')}
          </Typography>
        )}
      </Box>

      {agentList.length > 0 && (
        <Stack spacing={0.75} sx={{ mt: 2, pt: 2, borderTop: `1px solid ${colors.border.subtle}` }}>
          {agentList.slice(0, 3).map((a) => (
            <AgentDot key={a.name} name={a.name} relation={a.relation} dim={a.relation === 'usa'} />
          ))}
          {agentList.length > 3 && <MonoLabel>+{agentList.length - 3} más</MonoLabel>}
        </Stack>
      )}

      <Box sx={{ mt: 2.5 }}>
        <SegmentBar value={m.avance_pct} segments={16} height={4} />
        <Stack direction="row" justifyContent="space-between" sx={{ mt: 1 }}>
          <MonoLabel sx={{ fontSize: '10px', whiteSpace: 'nowrap' }}>IA {m.avance_pct == null ? '—' : `${m.avance_pct} %`}</MonoLabel>
          {m.dw_por_construir > 0 ? (
            <Stack direction="row" spacing={0.75} alignItems="center">
              <Box sx={{ width: 5, height: 5, borderRadius: '50%', bgcolor: colors.accent.main }} />
              <Tooltip title={`${m.dw_por_construir} digital worker(s) por construir`} arrow>
                <MonoLabel sx={{ fontSize: '10px', color: colors.accent.light, whiteSpace: 'nowrap' }}>
                  Falta{m.dw_por_construir > 1 ? 'n' : ''} {m.dw_por_construir} DW
                </MonoLabel>
              </Tooltip>
            </Stack>
          ) : (
            <MonoLabel sx={{ fontSize: '10px' }}>{m.con_gap} con gap</MonoLabel>
          )}
        </Stack>
      </Box>
    </Box>
  );
}

