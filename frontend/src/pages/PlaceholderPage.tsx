import { Typography } from '@mui/material';
import { PageHeader, PageShell, PageContentSection } from '../components/ui';

interface Props {
  title: string;
  description: string;
}

export function PlaceholderPage({ title, description }: Props) {
  return (
    <PageShell>
      <PageHeader title={title} subtitle={description} />
      <PageContentSection title="En construcción">
        <Typography variant="body2" color="text.secondary" sx={{ lineHeight: 1.55 }}>
          Esta pantalla formará parte de la plataforma oficial. Está prevista en una fase posterior del roadmap.
        </Typography>
      </PageContentSection>
    </PageShell>
  );
}
