import { CorporateTableChip } from './ui/CorporateTableChip';
import { platformStatusIntent, platformStatusLabel } from '../utils/platformStatusUtils';

export function StatusChip({ status }: { status: string }) {
  return (
    <CorporateTableChip
      label={platformStatusLabel(status)}
      intent={platformStatusIntent(status)}
    />
  );
}

export function TypeChip({ type }: { type: string }) {
  const label = type === 'own' ? 'Propio' : type === 'external' ? 'Externo' : type;
  return <CorporateTableChip label={label} intent="info" />;
}
