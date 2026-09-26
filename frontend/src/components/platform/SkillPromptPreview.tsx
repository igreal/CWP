import { SkillDoneWhen } from '../../types/platform';
import { formatSkillPromptPreview } from './skillCatalogUtils';
import { CatalogPromptPreview } from './CatalogPromptPreview';

type Props = {
  name: string;
  summary?: string | null;
  description?: string | null;
  flujo: string[];
  reglas: string[];
  guardrails: string[];
  doneWhen?: SkillDoneWhen | null;
};

export function SkillPromptPreview(props: Props) {
  const text = formatSkillPromptPreview({
    name: props.name,
    summary: props.summary,
    description: props.description,
    flujo: props.flujo,
    reglas: props.reglas,
    guardrails: props.guardrails,
    doneWhen: props.doneWhen,
  });

  return <CatalogPromptPreview text={text} />;
}
