import { Box, Checkbox, FormControlLabel, FormGroup, Typography } from '@mui/material';
import { SkillBrief } from '../../types/platform';
import { StatusChip } from '../StatusChip';
import { groupSkillsByArea } from './skillCatalogUtils';

import { typeScale } from '../../theme/designTokens';

type Props = {
  options: SkillBrief[];
  selected: string[];
  onChange: (slugs: string[]) => void;
};

export function CatalogSkillsMultiSelect({ options, selected, onChange }: Props) {
  const toggle = (slug: string) => {
    onChange(selected.includes(slug) ? selected.filter((s) => s !== slug) : [...selected, slug]);
  };

  if (options.length === 0) {
    return (
      <Typography sx={{ fontSize: typeScale.body, color: 'text.secondary' }}>
        No hay capacidades en el catálogo.
      </Typography>
    );
  }

  const groups = groupSkillsByArea(options);

  return (
    <Box>
      {groups.map((group) => (
        <Box key={group.path} sx={{ mb: 1.5 }}>
          <Typography sx={{ fontSize: typeScale.caption, fontWeight: 700, color: 'text.secondary', mb: 0.5 }}>
            {group.name}
            <Typography component="span" sx={{ fontSize: typeScale.caption, fontWeight: 400, ml: 0.75 }}>
              {group.path}
            </Typography>
          </Typography>
          <FormGroup>
            {group.skills.map((skill) => (
              <FormControlLabel
                key={skill.slug}
                control={
                  <Checkbox
                    checked={selected.includes(skill.slug)}
                    onChange={() => toggle(skill.slug)}
                  />
                }
                label={
                  <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, flexWrap: 'wrap' }}>
                    <Typography sx={{ fontSize: typeScale.body, fontWeight: 500 }}>{skill.name}</Typography>
                    <StatusChip status={skill.status} />
                    {skill.summary && (
                      <Typography sx={{ fontSize: typeScale.caption, color: 'text.secondary', width: '100%' }}>
                        {skill.summary}
                      </Typography>
                    )}
                  </Box>
                }
                sx={{ alignItems: 'flex-start', mb: 0.5 }}
              />
            ))}
          </FormGroup>
        </Box>
      ))}
    </Box>
  );
}
